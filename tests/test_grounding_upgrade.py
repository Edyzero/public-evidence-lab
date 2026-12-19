from pathlib import Path

import pytest

from public_evidence_lab.answers import dated_assertion_conflict, validate_answer
from public_evidence_lab.corpus import Corpus, chunks, normalize
from public_evidence_lab.methodology import analyst_documents
from public_evidence_lab.schemas import Answer, Claim, Document, LabError, Request
from public_evidence_lab.service import Lab

ROOT = Path(__file__).resolve().parents[1]


def test_existing_index_migrates_when_chunk_layout_changes(tmp_path, monkeypatch):
    import public_evidence_lab.corpus as corpus_module

    docs = [Document(id="migration", title="Migration", text="A sentence. " * 100)]
    original = corpus_module.chunks
    monkeypatch.setattr(corpus_module, "chunks", lambda doc: original(doc, size=300))
    corpus = Corpus(tmp_path / "corpus.sqlite")
    before = corpus.rebuild(docs)["revision"]
    old = corpus.all_chunks(before)[0]
    monkeypatch.setattr(corpus_module, "chunks", original)
    assert corpus.rebuild(docs)["changed"]
    assert corpus.revision != before
    with pytest.raises(LabError, match="STALE_CITATION"):
        corpus.read(old.chunk_id, before)
    assert not corpus.rebuild(docs)["changed"]


@pytest.mark.parametrize("mode", ["fixture", "population", "local-model"])
@pytest.mark.parametrize(
    "question,status",
    [
        ("What was Indonesia population in 2015?", "OK"),
        ("Calculate Japan population density in 2016.", "ABSTAIN"),
        ("How many people lived in Dayton Ohio in 2017?", "ABSTAIN"),
        ("What was Canada population in 2019?", "ABSTAIN"),
        ("India population 2040", "ABSTAIN"),
    ],
)
def test_numeric_boundary_across_modes(tmp_path, mode, question, status):
    lab = Lab(tmp_path)
    lab.corpus.rebuild(analyst_documents(ROOT))
    result = lab.ask(Request(query=question, generation=mode))
    assert result["status"] == status
    assert result["generation"] == "population"
    assert result["requested_generation"] == mode


def test_explanatory_request_with_year_stays_explanatory():
    from public_evidence_lab.population_query import numerical_request

    assert not numerical_request("Explain the definition of population density for Japan in 2024.")
    assert not numerical_request("How does the density metadata treat refugees?")


@pytest.mark.parametrize(
    "year,unit,expected",
    [("2025", "days", True), ("2024", "days", False), ("2025", "hours", False)],
)
def test_conflict_scope_date_and_units(tmp_path, year, unit, expected):
    corpus = Corpus(tmp_path / "corpus.sqlite")
    texts = [
        "Version 2, effective 2025-04-01. The inspection interval is 12 days. "
        "Neither policy supersedes the other.",
        f"Version 2, effective {year}-04-01. The inspection interval is 24 {unit}. "
        "Neither policy supersedes the other.",
    ]
    corpus.rebuild(
        [Document(id=f"policy-{i}", title="Policy", text=t) for i, t in enumerate(texts)]
    )
    evidence = corpus.all_chunks(corpus.revision)
    result = dated_assertion_conflict("What is the inspection interval?", evidence)
    assert bool(result) == expected
    if result:
        assert result.status == "CONFLICT" and len(result.citations) == 2
        validate_answer(result, evidence, corpus, corpus.revision)


def test_chunk_sentence_boundaries_preserve_offsets():
    text = "First sentence has evidence. " * 35
    doc = Document(id="sentences", title="Sentences", text=text)
    parts = chunks(doc)
    assert len(parts) > 1
    for part in parts:
        assert part["text"] == normalize(text)[part["start"] : part["end"]]
        assert part["text"].endswith(".")


def test_claim_cannot_reference_uncited_evidence(lab):
    answer = Answer(
        text="Invented",
        status="ABSTAIN",
        citations=[],
        kind="local-model",
        support="HUMAN_REVIEW_REQUIRED",
        claims=[Claim(text="Invented", citation_ids=["unknown"])],
    )
    with pytest.raises(LabError):
        validate_answer(answer, [], lab.corpus, lab.corpus.revision)
