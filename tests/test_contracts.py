import json
import re
import sqlite3
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from public_evidence_lab.agent import Agent, review_digest
from public_evidence_lab.answers import validate_answer
from public_evidence_lab.corpus import Corpus, chunks, digest, fixture_documents, normalize
from public_evidence_lab.retrieval import Retriever
from public_evidence_lab.schemas import Answer, Document, Evidence, LabError, Request, Review
from public_evidence_lab.service import Lab
from public_evidence_lab.web import create_app

ROOT = Path(__file__).resolve().parents[1]
CASES = [
    c
    for c in json.loads((ROOT / "evaluation/gold.json").read_text())
    if c["split"] == "development"
]


@pytest.mark.parametrize("mode", ["bm25", "dense", "hybrid"])
@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_original_development_cases(lab, case, mode):
    request = dict(case.get("request", {"query": case.get("query")}))
    request.setdefault("retrieval", mode)
    _, result = lab.agent.run(request)
    status = "ABSTAIN" if result["status"] == "EMPTY_EVIDENCE" else result["status"]
    assert status == case["status"]
    assert result["steps"] <= 12 and result["tools"] <= 4
    if case["answer"]:
        assert sorted(result["answer"]["text"].splitlines()) == sorted(case["answer"].splitlines())
        assert {c["document_id"] for c in result["answer"]["citations"]} == set(case["documents"])


def ask(lab):
    return lab.ask(Request(query="What is beacon batch limit?"))


@pytest.mark.parametrize(
    "field,value",
    [
        ("chunk_id", "0" * 24),
        ("revision", "old"),
        ("start", 0),
        ("end", 1),
        ("quote", "invented"),
        ("section", "fake"),
        ("document_id", "fake"),
    ],
)
def test_citation_forgery(lab, field, value):
    result = ask(lab)
    raw = result["answer"]
    raw["citations"][0][field] = value
    with pytest.raises(LabError):
        validate_answer(
            Answer.model_validate(raw),
            [Evidence.model_validate(e) for e in result["evidence"]],
            lab.corpus,
            result["revision"],
        )


def test_valid_id_outside_request_evidence_is_denied(lab):
    result = ask(lab)
    with pytest.raises(LabError):
        validate_answer(Answer.model_validate(result["answer"]), [], lab.corpus, result["revision"])


def test_update_delete_idempotence_and_staleness(lab):
    docs = fixture_documents()
    old = ask(lab)
    assert not lab.corpus.rebuild(docs)["changed"]
    changed = [d.model_copy(update={"text": d.text.replace("24 items", "25 items")}) for d in docs]
    assert lab.corpus.rebuild(changed)["changed"]
    assert ask(lab)["answer"]["text"] == "Beacon batch limit: 25 items."
    with pytest.raises(LabError, match="STALE_CITATION"):
        lab.corpus.read(old["evidence"][0]["chunk_id"], old["revision"])
    lab.corpus.rebuild([d for d in changed if d.id != "beacon"])
    assert ask(lab)["status"] == "ABSTAIN"


def test_failed_rebuild_rolls_back_after_delete(lab):
    previous = lab.corpus.revision
    with lab.corpus.connect() as db:
        db.execute(
            "CREATE TRIGGER fail_insert BEFORE INSERT ON chunks "
            "BEGIN SELECT RAISE(ABORT, 'test'); END"
        )
    with pytest.raises(sqlite3.IntegrityError):
        lab.corpus.rebuild([Document(id="new", title="new", text="# New\nNew value: one.")])
    assert lab.corpus.revision == previous
    assert ask(lab)["status"] == "OK"


def test_database_connections_close_after_context(lab):
    with lab.corpus.connect() as connection:
        assert connection.execute("SELECT 1").fetchone() == (1,)
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        connection.execute("SELECT 1")


def test_duplicate_documents_and_duplicate_ids(lab):
    doc = fixture_documents()[0]
    result = lab.corpus.rebuild([doc, doc.model_copy(update={"id": "zzalias"})])
    assert result["aliases"] == {"zzalias": doc.id}
    with pytest.raises(ValueError, match="identifier"):
        lab.corpus.rebuild([doc, doc])


def test_normalization_offsets_and_chunk_bounds():
    doc = Document(id="unicode", title="Test", text="# Cafe\u0301\r\n" + "word " * 600 + "\r\n")
    text = normalize(doc.text)
    assert "Café" in text and "\r" not in text
    parts = chunks(doc)
    assert len(parts) > 3
    for part in parts:
        assert len(part["text"]) <= 650
        assert text[part["start"] : part["end"]] == part["text"]
    assert parts == chunks(doc)


def test_empty_corpus_and_query(lab):
    lab.corpus.rebuild([])
    assert ask(lab)["status"] == "EMPTY_EVIDENCE"
    assert lab.agent.run({"query": ""})[1]["status"] == "INVALID_REQUEST"


def test_checkpoints_resume_review_and_serialization(lab):
    result = ask(lab)
    config = {"configurable": {"thread_id": result["request_id"]}}
    snapshot = lab.agent.graph.get_state(config)
    assert snapshot.next == ("review",)
    assert len(list(lab.agent.graph.get_state_history(config))) > 5
    assert json.loads(json.dumps(snapshot.values))["answer"] == result["answer"]
    approved = lab.approve(
        result["request_id"], Review(digest=result["review_digest"], approve=True)
    )
    assert approved["review_state"] == "APPROVED"
    assert lab.agent.graph.get_state(config).next == ()
    assert 0 < approved["trace"][-1]["steps"] <= 12
    exported = lab.export(result["request_id"])
    assert json.loads(exported["json"])["reviewed"] is True
    assert "Beacon batch limit: 24 items." in exported["markdown"]
    second = lab.export(result["request_id"])
    assert second["report_id"] != exported["report_id"]


def test_unreviewed_and_self_approval_denied(lab):
    result = ask(lab)
    with pytest.raises(LabError, match="REJECTED"):
        lab.export(result["request_id"])
    with pytest.raises(LabError, match="REJECTED"):
        lab.approve(result["request_id"], Review(digest="0" * 64, approve=True))


def test_answer_tampering_requires_new_review(lab):
    result = ask(lab)
    state = lab.sessions[result["request_id"]]
    state["answer"]["text"] += " tampered"
    with pytest.raises(LabError, match="REJECTED"):
        lab.approve(result["request_id"], Review(digest=result["review_digest"], approve=True))


@pytest.mark.parametrize("after_review", [False, True])
def test_rebuild_invalidates_pending_and_approved_exports(lab, after_review):
    result = ask(lab)
    review = Review(digest=result["review_digest"], approve=True)
    if after_review:
        lab.approve(result["request_id"], review)
    lab.corpus.rebuild([])
    with pytest.raises(LabError, match="STALE_CITATION"):
        if after_review:
            lab.export(result["request_id"])
        else:
            lab.approve(result["request_id"], review)


def test_reject_and_repeat_resume(lab):
    result = ask(lab)
    with pytest.raises(LabError, match="REJECTED"):
        lab.approve(result["request_id"], Review(digest=result["review_digest"], approve=False))
    with pytest.raises(LabError):
        lab.agent.resume(result["request_id"], {"digest": result["review_digest"], "approve": True})


def test_cross_request_isolation(lab):
    first = ask(lab)
    second = lab.ask(Request(query="What is quartz safe command?"))
    assert first["request_id"] != second["request_id"]
    assert all(e["document_id"] != "beacon" for e in second["evidence"])
    assert first["answer"]["citations"][0]["document_id"] == "beacon"


class ScriptedModel:
    """Test double, never represented as a real LLM integration result."""

    def __init__(self, replies):
        self.replies = iter(replies)
        self.calls = 0

    def request(self, *args):
        self.calls += 1
        result = next(self.replies)
        if isinstance(result, Exception):
            raise result
        return result


@pytest.mark.parametrize(
    "reply",
    [
        {"action": "tool", "call": {"name": "shell", "arguments": {}}},
        {"action": "tool", "call": {"name": "export", "arguments": {}}},
        {"action": "tool", "call": {"name": "search_corpus", "arguments": {"query": "x"}}},
        {
            "action": "tool",
            "call": {"name": "search_corpus", "arguments": {"query": "abc", "limit": 99}},
        },
        {
            "action": "tool",
            "call": {"name": "read_chunk", "arguments": {"chunk_id": "../../secret"}},
        },
        {"action": "tool", "call": {"name": "read_chunk", "arguments": {"chunk_id": "0" * 24}}},
        {"action": "tool", "call": None},
    ],
)
def test_denied_tools_and_arguments(lab, reply):
    agent = Agent(lab.retriever, ScriptedModel([reply]))
    _, state = agent.run(Request(query="What is beacon batch limit?", generation="local-model"))
    assert state["status"] == "INVALID_TOOL"
    assert state["tools"] == 0


def test_retry_once_and_exhaustion(lab):
    model = ScriptedModel([ConnectionError("secret text"), ConnectionError("secret text")])
    _, state = Agent(lab.retriever, model).run(
        Request(query="What is beacon batch limit?", generation="local-model")
    )
    assert state["status"] == "RETRY_EXHAUSTED" and model.calls == 2
    assert state["retries"] == {"model_request": 1}
    assert "secret text" not in json.dumps(state)


def test_retry_recovers(lab):
    model = ScriptedModel([ConnectionError(), {"action": "answer", "call": None}])
    _, state = Agent(lab.retriever, model).run(
        Request(query="What is beacon batch limit?", generation="local-model")
    )
    assert state["status"] == "EMPTY_EVIDENCE" and model.calls == 2


def test_schema_generation_retry_exhaustion(lab):
    search = {
        "action": "tool",
        "call": {"name": "search_corpus", "arguments": {"query": "What is beacon batch limit?"}},
    }
    model = ScriptedModel([search, {"action": "answer", "call": None}, {}, {}])
    _, state = Agent(lab.retriever, model).run(
        Request(query="What is beacon batch limit?", generation="local-model")
    )
    assert state["status"] == "RETRY_EXHAUSTED"
    assert state["retries"] == {"answer_generation": 1}


def test_loop_and_reformulation_bounds(lab):
    search = {
        "action": "tool",
        "call": {"name": "search_corpus", "arguments": {"query": "What is beacon batch limit?"}},
    }
    model = ScriptedModel([search] * 10)
    _, state = Agent(lab.retriever, model).run(
        Request(query="What is beacon batch limit?", generation="local-model")
    )
    assert state["status"] == "CIRCUIT_BREAKER"
    assert state["searches"] == 2 and state["reformulations"] == 1
    assert state["tools"] <= 4 and state["steps"] <= 12


@pytest.mark.parametrize("budget", [0, 1])
def test_tool_budget(lab, budget):
    _, state = Agent(lab.retriever, max_tools=budget).run(
        Request(query="What is beacon batch limit?")
    )
    assert state["status"] == "CIRCUIT_BREAKER" and state["tools"] == budget


def test_step_budget(lab):
    _, state = Agent(lab.retriever, max_steps=3).run(Request(query="What is beacon batch limit?"))
    assert state["status"] == "CIRCUIT_BREAKER" and state["steps"] == 3


def test_total_timeout(lab):
    ticks = iter(range(1000))
    _, state = Agent(lab.retriever, clock=lambda: float(next(ticks))).run(
        Request(query="What is beacon batch limit?", timeout_seconds=0.5)
    )
    assert state["status"] == "TIMEOUT"


def test_runtime_timeout(lab):
    model = ScriptedModel([TimeoutError()])
    _, state = Agent(lab.retriever, model).run(
        Request(query="What is beacon batch limit?", generation="local-model")
    )
    assert state["status"] == "TIMEOUT"


def test_missing_model_is_explicit(lab):
    result = lab.ask(Request(query="What is beacon batch limit?", generation="local-model"))
    assert result["status"] == "MODEL_NOT_AVAILABLE" and result["answer"] is None


def test_vectors_bound_to_revision_and_safe_npz(lab):
    old = lab.corpus.revision
    lab.retriever.search("beacon batch limit", "dense", old)
    paths = list(lab.retriever.cache.glob("*.npz"))
    assert len(paths) == 1
    with np.load(paths[0], allow_pickle=False) as saved:
        assert saved["revision"].item() == old
        assert saved["vectors"].dtype == np.float32
    lab.corpus.rebuild(fixture_documents()[:-1])
    lab.retriever.search("beacon batch limit", "dense", lab.corpus.revision)
    assert len(list(lab.retriever.cache.glob("*.npz"))) == 2


def test_corrupt_vector_cache_fails_closed(lab):
    lab.retriever.search("beacon batch limit", "dense", lab.corpus.revision)
    path = next(lab.retriever.cache.glob("*.npz"))
    path.write_bytes(b"not a pickle or vector archive")
    with pytest.raises(LabError, match="ERROR"):
        lab.retriever.search("beacon batch limit", "dense", lab.corpus.revision)


@pytest.mark.parametrize("mode", ["bm25", "dense", "hybrid"])
def test_retrieval_determinism_deduplication_bounds(lab, mode):
    first = lab.retriever.search("beacon batch limit", mode, lab.corpus.revision)
    second = lab.retriever.search("beacon batch limit", mode, lab.corpus.revision)
    assert first == second
    assert len({e.chunk_id for e in first}) == len(first) <= 5
    assert sum(len(e.text) for e in first) <= 3250


def test_fts_user_syntax_cannot_be_executed(lab):
    evidence = lab.retriever.search(
        '" OR * NEAR(beacon) ; DROP TABLE docs;', "bm25", lab.corpus.revision
    )
    assert isinstance(evidence, list)
    assert ask(lab)["status"] == "OK"


def test_http_end_to_end_review_export_and_csrf(lab):
    with TestClient(create_app(lab)) as client:
        html = client.get("/")
        assert html.status_code == 200
        token = re.search(r'name="lab-token" content="([^"]+)"', html.text).group(1)
        assert "frame-ancestors 'none'" in html.headers["content-security-policy"]
        assert (
            client.post("/api/ask", json={"query": "What is beacon batch limit?"}).status_code
            == 403
        )
        headers = {"x-lab-token": token}
        result = client.post(
            "/api/ask", headers=headers, json={"query": "What is beacon batch limit?"}
        ).json()
        rid = result["request_id"]
        assert client.post("/api/export/" + rid, headers=headers).status_code == 409
        reviewed = client.post(
            "/api/review/" + rid,
            headers=headers,
            json={"digest": result["review_digest"], "approve": True},
        )
        assert reviewed.status_code == 200
        exported = client.post("/api/export/" + rid, headers=headers)
        assert exported.status_code == 200 and "markdown" in exported.json()
        assert client.get("/api/documents/beacon").json()["synthetic"]
        assert client.get("/", headers={"host": "evil.example"}).status_code == 400
        assert client.post("/api/ask", headers=headers, json={"query": ""}).status_code == 422


def test_no_gold_loaded_by_application(lab, monkeypatch):
    original = Path.read_text

    def protected(path, *args, **kwargs):
        assert "gold" not in path.name and "evaluation" not in path.parts
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", protected)
    assert ask(lab)["status"] == "OK"


def test_trace_does_not_log_query_or_documents(lab):
    result = ask(lab)
    trace = json.dumps(result["trace"])
    assert "What is" not in trace and "24 items" not in trace
    assert {x["tool"] for x in result["trace"] if "tool" in x} == {"search_corpus", "read_chunk"}


def test_frozen_gold_integrity_and_source_groups():
    frozen = json.loads((ROOT / "evaluation/frozen.json").read_text())
    assert frozen["count"] >= 40
    assert digest((ROOT / "evaluation/gold.json").read_bytes()) == frozen["gold_sha256"]
    assert not (set(frozen["development_documents"]) & set(frozen["heldout_documents"]))


def test_public_manifest_and_no_opt_in(tmp_path):
    from public_evidence_lab.acquisition import acquire_python, load_python, manifest

    profile = manifest()
    assert profile["verification_status"] == "VERIFIED"
    for entry in profile["artifacts"]:
        source = ROOT / "third_party/python-3.12.8" / entry["path"].replace("/", "_")
        assert digest(source.read_bytes()) == entry["sha256"]
        target = tmp_path / "downloads/python-3.12.8" / source.name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
    docs = load_python(tmp_path)
    corpus = Corpus(tmp_path / "public.sqlite")
    corpus.rebuild(docs)
    found = Retriever(corpus, tmp_path / "vectors").search(
        "range function arithmetic", "bm25", corpus.revision
    )
    assert found and any(e.document_id == "python-controlflow-3128" for e in found)
    with pytest.raises(LabError, match="LICENSE_UNVERIFIED"):
        acquire_python(tmp_path, False)


def test_review_digest_binds_evidence_and_modes(lab):
    result = ask(lab)
    state = lab.sessions[result["request_id"]]
    previous = review_digest(state)
    state["retrieval"] = "hybrid"
    assert review_digest(state) != previous


def test_fresh_service_cannot_reuse_process_approval(lab):
    result = ask(lab)
    fresh = Lab(lab.state)
    with pytest.raises(LabError):
        fresh.export(result["request_id"])
