import pytest

from public_evidence_lab.local_model import (
    AnswerDraft,
    DraftReview,
    EvidenceAssessment,
    finalize_draft,
)


def sample(lab):
    evidence = [
        e.model_dump()
        for e in lab.retriever.search("beacon batch limit", "bm25", lab.corpus.revision)
    ]
    assessment = EvidenceAssessment(
        status="OK",
        summary="Available",
        facts=[{"fact": "The batch limit", "evidence_ids": ["E1"], "missing_information": ""}],
    )
    draft = AnswerDraft(
        insufficient_evidence=False,
        claims=[
            {
                "text": evidence[0]["text"],
                "evidence_id": "E1",
                "fact_ids": ["F1"],
            }
        ],
    )
    review = DraftReview(
        claims=[{"claim_id": "C1", "supported": True}], facts=[{"fact_id": "F1", "answered": True}]
    )
    return draft, assessment, review, evidence


def test_review_rejects_supported_but_incomplete_answer(lab):
    draft, assessment, review, evidence = sample(lab)
    review.facts[0].answered = False
    assert finalize_draft(draft, assessment, review, evidence)["status"] == "ABSTAIN"


def test_review_rejects_unsupported_paraphrase(lab):
    draft, assessment, review, evidence = sample(lab)
    review.claims[0].supported = False
    assert finalize_draft(draft, assessment, review, evidence)["status"] == "ABSTAIN"


def test_review_cannot_omit_claim_or_invent_source(lab):
    draft, assessment, review, evidence = sample(lab)
    draft.claims[0].evidence_id = "E999"
    with pytest.raises(ValueError, match="invalid claim evidence"):
        finalize_draft(draft, assessment, review, evidence)
    review.claims = []
    with pytest.raises(ValueError, match="review coverage"):
        finalize_draft(draft, assessment, review, evidence)


def test_review_preserves_exact_source_offsets(lab):
    result = finalize_draft(*sample(lab))
    assert result["status"] == "OK"
    assert result["claims"][0]["support"] == "EXACT_QUOTE"
    assert result["citations"][0]["start"] >= 0


def test_hybrid_preserves_lexical_anchor(lab, monkeypatch):
    evidence = lab.corpus.all_chunks(lab.corpus.revision)[:4]
    monkeypatch.setattr(lab.corpus, "bm25", lambda *args: evidence[:1])
    monkeypatch.setattr(lab.retriever, "dense", lambda *args: evidence[1:])
    assert lab.retriever.search("test", "hybrid", lab.corpus.revision, 2)[0] == evidence[
        0
    ].model_copy(update={"score": 1 / 61})
