"""Growth answers must render typographic characters, not double-encoded bytes."""

from pathlib import Path

import pytest

from public_evidence_lab.methodology import analyst_documents
from public_evidence_lab.schemas import Request
from public_evidence_lab.service import Lab

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("query", ["Japan population growth 2010 2020"])
def test_growth_answer_has_no_mojibake(tmp_path, query):
    lab = Lab(tmp_path)
    lab.corpus.rebuild(analyst_documents(ROOT))
    text = lab.ask(Request(query=query))["answer"]["text"]
    assert "2010\u20132020" in text
    assert "\u00d7 100" in text
    assert "\u00e2" not in text and "\u00c3" not in text
