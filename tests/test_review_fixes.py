"""Development regressions for review findings; separate from frozen public evaluation."""

from pathlib import Path

import pytest

from public_evidence_lab.answers import extract
from public_evidence_lab.population import population_documents
from public_evidence_lab.schemas import Evidence, Request, Review
from public_evidence_lab.service import Lab


class SearchReadAnswerModel:
    def __init__(self):
        self.calls = 0

    def request(self, query, evidence, purpose, timeout):
        if purpose == "decision":
            self.calls += 1
            if self.calls == 1:
                return {
                    "action": "tool",
                    "call": {"name": "search_corpus", "arguments": {"query": query, "limit": 5}},
                }
            if self.calls == 2:
                return {
                    "action": "tool",
                    "call": {
                        "name": "read_chunk",
                        "arguments": {"chunk_id": evidence[0]["chunk_id"]},
                    },
                }
            return {"action": "answer", "call": None}
        answer = extract(query, [Evidence.model_validate(e) for e in evidence]).model_dump()
        return {**answer, "kind": "local-model", "support": "HUMAN_REVIEW_REQUIRED"}


def test_model_search_read_answer_review_export_fits_budget(tmp_path):
    lab = Lab(tmp_path, model=SearchReadAnswerModel())
    r = lab.ask(Request(query="What is beacon batch limit?", generation="local-model"))
    assert r["status"] == "OK"
    approved = lab.approve(r["request_id"], Review(digest=r["review_digest"], approve=True))
    assert approved["trace"][-1]["steps"] <= 12
    assert lab.export(r["request_id"])["report_id"]


@pytest.mark.parametrize(
    "query,expected",
    [
        ("How many people lived in India in 2024?", "1,450,935,791"),
        ("Population of the USA in 2024", "340,003,797"),
        ("Compare China and India in 2024", "-41,960,791"),
        ("Japan population growth 2010 2020", "Derived:"),
    ],
)
def test_population_development_paraphrases(tmp_path, query, expected):
    lab = Lab(tmp_path)
    source = Path(__file__).resolve().parents[1] / "third_party/worldbank-population"
    lab.corpus.rebuild(population_documents(source))
    r = lab.ask(Request(query=query, generation="population"))
    assert r["status"] == "OK" and expected in r["answer"]["text"]
    assert r["retrieval"] == "structured"


@pytest.mark.parametrize("selected", ["E1", "E999"])
def test_model_citation_ids_resolve_only_retrieved_evidence(lab, monkeypatch, selected):
    import httpx

    from public_evidence_lab.local_model import LocalModel

    evidence = lab.retriever.search("beacon batch limit", "bm25", lab.corpus.revision)
    model = LocalModel.__new__(LocalModel)
    model.url, model.model = "http://127.0.0.1:11434", "test-model"
    model.rights = {"sha256": "a" * 64}

    def respond(request):
        import json

        if request.url.path == "/api/tags":
            return httpx.Response(
                200, json={"models": [{"name": "test-model", "digest": "a" * 64}]}
            )
        payload = json.loads(request.content)
        if "summary" in payload["format"].get("properties", {}):
            return httpx.Response(
                200,
                json={
                    "message": {
                        "content": json.dumps(
                            {
                                "status": "OK",
                                "summary": "The requested fact is present.",
                                "facts": [
                                    {
                                        "fact": "Test fact",
                                        "evidence_ids": ["E1"],
                                        "missing_information": "",
                                    }
                                ],
                            }
                        )
                    }
                },
            )
        if (
            "claims" in payload["format"]["properties"]
            and "facts" in payload["format"]["properties"]
        ):
            answer = {"claims": {"C1": True}, "facts": {"F1": True}}
        else:
            answer = {
                "insufficient_evidence": False,
                "claims": {"F1": {"text": "Test response", "evidence_id": selected}},
            }
        return httpx.Response(200, json={"message": {"content": json.dumps(answer)}})

    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: original(transport=httpx.MockTransport(respond), **kwargs),
    )
    if selected == "E999":
        with pytest.raises(ValueError, match="invalid claim evidence"):
            model.request("test", [e.model_dump() for e in evidence], "answer", 10)
    else:
        result = model.request("test", [e.model_dump() for e in evidence], "answer", 10)
        assert result["citations"][0]["quote"] == evidence[0].text
        assert result["citations"][0]["start"] == evidence[0].start
