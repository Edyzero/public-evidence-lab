import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


def module(name):
    path = Path(__file__).resolve().parents[1] / "tools" / (name + ".py")
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def test_alternative_passages_cover_each_required_fact():
    covers = module("review_relevance").covers
    assert covers([["a", "b"], ["c"]], ["b", "c"])
    assert not covers([["a", "b"], ["c"]], ["a", "b"])
    with pytest.raises(ValueError):
        covers([[]], ["a"])


def test_review_cannot_claim_support_from_uncited_passage():
    grade = module("grade_claims").grade
    blob = json.dumps(
        {
            "records": [
                {
                    "id": "q",
                    "repeat": 1,
                    "category": "test",
                    "answer": {"text": "A fact.", "citations": []},
                }
            ]
        }
    ).encode()
    review = {
        "run_sha256": hashlib.sha256(blob).hexdigest(),
        "records": [
            {
                "id": "q",
                "repeat": 1,
                "completeness": "complete",
                "claims": [
                    {
                        "text": "A fact.",
                        "citation_ids": ["invented"],
                        "support": "supported",
                        "rationale": "assertion",
                    }
                ],
            }
        ],
    }
    with pytest.raises(ValueError, match="uncited"):
        grade(blob, review)
    with pytest.raises(ValueError, match="retained run"):
        grade(blob + b" ", review)
