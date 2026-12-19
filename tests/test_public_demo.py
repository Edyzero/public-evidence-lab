"""Public evidence search stays bounded and cannot approve a generated report."""

import pytest

from public_evidence_lab.schemas import LabError, Request


def test_search_is_bounded_revisioned_and_not_an_answer(lab):
    result = lab.search(Request(query="beacon batch limit"))
    assert result["status"] == "EVIDENCE_ONLY"
    assert 0 < len(result["evidence"]) <= 5
    assert result["answer"] is None
    assert result["review_state"] == "UNAVAILABLE"
    assert not lab.sessions
    for evidence in result["evidence"]:
        assert evidence["revision"] == result["revision"]
    with pytest.raises(LabError, match="REJECTED"):
        lab.export("evidence-search")


def test_empty_public_search_is_explicit(lab):
    result = lab.search(Request(query="zzzzabsenttokenzzzz"))
    assert result["status"] == "EMPTY_EVIDENCE"
    assert result["evidence"] == []
