"""Contracts for independent validation, grading, and release evaluation."""

import hashlib
import json
from pathlib import Path

import pytest


@pytest.fixture
def scripts(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "tools"))
    import evaluate_rag
    import freeze_validation
    import grade_claims
    import prepare_human_review
    import setup_embeddings

    return evaluate_rag, freeze_validation, grade_claims, prepare_human_review, setup_embeddings


def test_freeze_roundtrip_and_tamper_detection(tmp_path, scripts):
    freeze = scripts[1]
    case = {
        "id": "test",
        "query": "Synthetic validation sentinel for unit test",
        "category": "test",
        "expected_status": "OK",
        "reference_claims": ["test"],
        "required_documents": ["test"],
    }
    data = {"author_id": "test", "author_type": "human", "cases": [case]}
    blob = json.dumps(data).encode()
    checksum = hashlib.sha256(blob).hexdigest()
    artifact = {"sha256": checksum, "source_bytes_hex": blob.hex(), "questions": data}
    path = tmp_path / "validation.json"
    path.write_text(json.dumps(artifact))
    assert freeze.load_frozen(path) == (checksum, [dict(case, split="external")])
    with pytest.raises(ValueError, match="previously inspected"):
        freeze.validate(data, [case["query"].lower()])
    case["required_documents"] = []
    with pytest.raises(ValueError, match="document"):
        freeze.validate(data, [])
    path.write_text(json.dumps(artifact))
    with pytest.raises(ValueError, match="differ"):
        freeze.load_frozen(path)
    artifact["sha256"] = "0" * 64
    path.write_text(json.dumps(artifact))
    with pytest.raises(ValueError, match="hash mismatch"):
        freeze.load_frozen(path)


@pytest.mark.parametrize("failure", ["swap", "omit", "edit", "unassigned"])
def test_review_is_bound_to_each_claim_and_attempt(scripts, failure):
    grade, packet = scripts[2].grade, scripts[3].packet
    answer = {
        "text": "Alpha. Beta.",
        "citations": [{"chunk_id": c} for c in "AB"],
        "claims": [
            {"text": "Alpha.", "citation_ids": ["A"]},
            {"text": "Beta.", "citation_ids": ["B"]},
        ],
    }
    row = {
        "id": "x",
        "repeat": 1,
        "query": "test",
        "category": "test",
        "answer": answer,
        "evidence": [],
        "status": "OK",
    }
    blob = json.dumps({"complete": True, "records": [row]}).encode()
    with pytest.raises(ValueError, match="completed"):
        packet(b'{"complete":false}')
    reviews = packet(blob)
    reviews.update(reviewer_id="test", reviewer_type="human")
    review = reviews["records"][0]
    review.update(
        review_date="2025-01-01",
        completeness="complete",
        appropriate_status=True,
        rationale="fixture",
    )
    for c in review["claims"]:
        c.update(support="supported", rationale="fixture")
    assert grade(blob, reviews)["supported_claims"] == 2
    if failure == "swap":
        review["claims"][0]["citation_ids"] = ["B"]
    elif failure == "omit":
        review["claims"].pop()
    elif failure == "edit":
        review["answer"]["text"] = "Changed."
    else:
        reviews["reviewer_id"] = ""
    with pytest.raises(ValueError):
        grade(blob, reviews)


def test_one_execution_route_per_attempt(scripts):
    route = scripts[0].execution_path
    assert route({"generation": "population"}) == "structured"
    result = {"generation": "local-model", "answer": {"kind": "extractive"}, "status": "CONFLICT"}
    assert route(result) == "rule_conflict"
    assert route(dict(result, answer=None, status="TIMEOUT")) == "model_pipeline"
    assert route(dict(result, answer={"kind": "local-model"})) == "model_pipeline"


def test_embedding_check_rejects_modified_bytes(scripts):
    check = scripts[-1].check_artifact
    record = {"path": "model", "bytes": 2, "sha256": hashlib.sha256(b"ab").hexdigest()}
    check(record, "model", b"ab")
    with pytest.raises(ValueError, match="ledger"):
        check(record, "model", b"cd")
