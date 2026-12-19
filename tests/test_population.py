"""Real public snapshot checks, separate from synthetic fixture benchmark scores."""

import json
from pathlib import Path

import pytest

from public_evidence_lab.answers import validate_answer
from public_evidence_lab.population import population_documents
from public_evidence_lab.schemas import Answer, Evidence, LabError, Request, Review
from public_evidence_lab.service import Lab

SOURCE = Path(__file__).resolve().parents[1] / "third_party/worldbank-population"


@pytest.fixture
def population_lab(tmp_path):
    lab = Lab(tmp_path)
    lab.corpus.rebuild(population_documents(SOURCE))
    return lab


@pytest.mark.parametrize(
    "query,expected",
    [
        ("What is India population 2024?", "1,450,935,791"),
        ("World population 2024", "8,140,897,523"),
        ("India China population difference 2024", "+41,960,791"),
        ("Nigeria population growth 2000 2024", "Derived:"),
        ("Japan population growth 2000 2024", "Derived:"),
    ],
)
def test_real_numeric_answers(population_lab, query, expected):
    response = population_lab.ask(Request(query=query, generation="population"))
    assert response["status"] == "OK"
    assert expected in response["answer"]["text"]
    validate_answer(
        Answer.model_validate(response["answer"]),
        [Evidence.model_validate(e) for e in response["evidence"]],
        population_lab.corpus,
        response["revision"],
    )
    assert response["review_state"] == "PENDING"


@pytest.mark.parametrize("query", ["India population 2050", "India population causes 2024"])
def test_unsupported_population_questions(population_lab, query):
    response = population_lab.ask(Request(query=query, generation="population"))
    assert response["status"] == "ABSTAIN"


def test_population_review_gate(population_lab):
    response = population_lab.ask(Request(query="India population 2024", generation="population"))
    with pytest.raises(LabError, match="REJECTED"):
        population_lab.export(response["request_id"])
    population_lab.approve(
        response["request_id"], Review(digest=response["review_digest"], approve=True)
    )
    assert population_lab.export(response["request_id"])["report_id"]


def test_tampered_population_source_rejected(tmp_path):
    (tmp_path / "manifest.json").write_bytes((SOURCE / "manifest.json").read_bytes())
    (tmp_path / "population.json").write_text("[]")
    with pytest.raises(LabError, match="LICENSE_UNVERIFIED"):
        population_documents(tmp_path)


def test_growth_matches_raw_values():
    rows = json.loads((SOURCE / "population.json").read_bytes())[1]
    raw = {(r["countryiso3code"], int(r["date"])): r["value"] for r in rows}
    docs = population_documents(SOURCE)
    assert len(docs) == 227
    for doc in docs:
        if doc.id.startswith("population-methodology"):
            continue
        _, code, year = doc.id.split("-")
        assert f"{raw[code.upper(), int(year)]:,} people" in doc.text
