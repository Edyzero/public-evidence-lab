"""Corpus trust boundaries, startup readiness, and honest evaluation accounting."""

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from public_evidence_lab.methodology import analyst_documents, methodology_documents
from public_evidence_lab.schemas import LabError, Request, Review
from public_evidence_lab.service import Lab
from public_evidence_lab.web import create_app

ROOT = Path(__file__).resolve().parents[1]


def test_official_metadata_and_numeric_operands_coexist(tmp_path):
    lab = Lab(tmp_path)
    docs = analyst_documents(ROOT)
    assert len(docs) == 230
    lab.corpus.rebuild(docs)
    evidence = lab.search(Request(query="population density land area"))["evidence"]
    assert any(e["document_id"] == "population-metadata-en-pop-dnst" for e in evidence)
    assert any("midyear population divided by land area" in e["text"] for e in evidence)
    result = lab.ask(Request(query="Japan population growth 2010 2020", generation="population"))
    assert result["status"] == "OK"
    assert len(result["answer"]["citations"]) == 2
    assert result["timing"]["total_ms"] >= result["timing"]["queue_ms"] >= 0


def test_modified_metadata_is_rejected(tmp_path):
    folder = tmp_path / "metadata"
    shutil.copytree(ROOT / "third_party/worldbank-methodology", folder)
    path = folder / "sp-pop-totl.json"
    path.write_text(path.read_text() + " ")
    with pytest.raises(LabError, match="LICENSE_UNVERIFIED"):
        methodology_documents(folder)


def test_metadata_path_escape_is_rejected(tmp_path):
    folder = tmp_path / "metadata"
    shutil.copytree(ROOT / "third_party/worldbank-methodology", folder)
    path = folder / "manifest.json"
    manifest = json.loads(path.read_text())
    manifest["documents"][0]["file"] = "../outside.json"
    path.write_text(json.dumps(manifest))
    with pytest.raises(LabError, match="LICENSE_UNVERIFIED"):
        methodology_documents(folder)


def test_restart_invalidates_pending_approval_but_keeps_exports(tmp_path):
    original = Lab(tmp_path)
    result = original.ask(Request(query="What is beacon batch limit?"))
    review = Review(digest=result["review_digest"], approve=True)
    original.approve(result["request_id"], review)
    export = original.export(result["request_id"])
    restarted = Lab(tmp_path)
    with pytest.raises(LabError, match="REJECTED"):
        restarted.approve(result["request_id"], review)
    assert (tmp_path / "exports" / export["report_id"] / "report.json").exists()


def test_health_does_not_claim_model_connectivity(lab):
    response = TestClient(create_app(lab)).get("/health")
    assert response.status_code == 200
    assert response.json()["model_connectivity"] == "not_probed"


def test_frozen_benchmark_split_and_adversarial_cases():
    import hashlib

    blob = (ROOT / "evaluation/rag-gold.json").read_bytes()
    frozen = json.loads((ROOT / "evaluation/rag-frozen.json").read_text())
    assert hashlib.sha256(blob).hexdigest() == frozen["sha256"]
    cases = json.loads(blob)["cases"]
    assert len({c["query"] for c in cases}) == len(cases) == 60
    assert sum(c["split"] == "development" for c in cases) == 20
    assert {"document_injection", "conflict", "unsupported", "multi_source"}.issubset(
        {c["category"] for c in cases}
    )


def test_evidence_assessment_abstains_without_answer_generation(monkeypatch):
    from public_evidence_lab.local_model import LocalModel

    model = LocalModel.__new__(LocalModel)
    calls = []

    async def response(query, evidence, purpose, timeout, assessed_status=None):
        calls.append(purpose)
        return {"status": "ABSTAIN", "summary": "The requested year is not in the evidence."}

    monkeypatch.setattr(model, "_request", response)
    result = model.request("A future year?", [], "answer", 10)
    assert calls == ["assessment"]
    assert result["status"] == "ABSTAIN" and result["citations"] == []


def test_null_model_output_is_a_controlled_error(monkeypatch):
    import httpx

    from public_evidence_lab.local_model import LocalModel

    model = LocalModel.__new__(LocalModel)
    model.url, model.model = "http://127.0.0.1:11434", "test-model"
    model.rights = {"sha256": "a" * 64}

    def response(request):
        if request.url.path == "/api/tags":
            return httpx.Response(
                200, json={"models": [{"name": "test-model", "digest": "a" * 64}]}
            )
        return httpx.Response(200, json={"message": {"content": "null"}})

    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: original(transport=httpx.MockTransport(response), **kwargs),
    )
    with pytest.raises(ValueError, match="must be an object"):
        model.request("test question", [], "answer", 10)
