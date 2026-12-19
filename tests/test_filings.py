import json
import re
from copy import deepcopy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from public_evidence_lab.filings import filing_documents
from public_evidence_lab.library import Note, filing_lab, publish, versions
from public_evidence_lab.schemas import LabError, Request
from public_evidence_lab.web import create_app

ROOT = Path(__file__).resolve().parents[1]


def test_source_and_revision_guards(tmp_path):
    docs = filing_documents()
    assert len(docs) == 9 and len({d.source_url for d in docs}) == 3
    assert all(
        d.source_url.startswith("https://www.sec.gov/Archives/") and not d.synthetic for d in docs
    )
    lab = filing_lab(tmp_path)
    rev = lab.corpus.revision
    ids = {e.chunk_id for e in lab.corpus.all_chunks(rev)}
    note = Note(title="Memo", text="firstnote differences in fiscal periods", base_version=0)
    result = publish(lab, "note-sample", note)
    assert result["changed"] and result["version"] == 1
    with pytest.raises(LabError, match="STALE_CITATION"):
        publish(lab, "note-sample", note)
    with pytest.raises(LabError, match="STALE_CITATION"):
        lab.corpus.all_chunks(rev)
    note.base_version = 1
    assert not publish(lab, "note-sample", note)["changed"]
    assert lab.search(Request(query="firstnote"))["evidence"][0]["document_id"] == "note-sample"
    note.text = "secondnote updated differences"
    publish(lab, "note-sample", note)
    restarted = filing_lab(tmp_path)
    assert not restarted.search(Request(query="firstnote"))["evidence"]
    assert restarted.search(Request(query="secondnote"))["evidence"]
    assert [r["version"] for r in versions(restarted.corpus, "note-sample")] == [2, 1]
    assert ids.issubset(e.chunk_id for e in restarted.corpus.all_chunks(restarted.corpus.revision))
    with pytest.raises(LabError, match="INVALID_REQUEST"):
        publish(lab, "filing-apple-2024", note)


def test_reader_editor_and_csrf(tmp_path):
    lab = filing_lab(tmp_path)
    credentials = {"reader": "r" * 20, "editor": "e" * 20}
    with pytest.raises(ValueError):
        create_app(lab, filing_access={})
    app = create_app(lab, filing_access=credentials)
    reader = ("reader", credentials["reader"])
    editor = ("editor", credentials["editor"])
    with TestClient(app) as c:
        url = "/api/notes/note-test"
        assert c.get(url).status_code == 401
        assert c.get("/api/documents/filing-apple-2024").status_code == 401
        page = c.get("/", auth=reader)
        assert page.status_code == 200 and 'data-role="reader"' in page.text
        token = re.search(r'name="lab-token" content="([^"]+)"', page.text).group(1)
        body = {"base_version": 0, "title": "Test", "text": "example"}
        assert c.put(url, auth=editor, json=body).status_code == 403
        c.headers["x-lab-token"] = token
        assert c.put(url, auth=reader, json=body).status_code == 403
        assert c.post("/api/ask", auth=reader, json={"query": "tsla"}).status_code == 403
        assert c.put(url, auth=editor, json=body).status_code == 200
        assert c.put(url, auth=editor, json=body).status_code == 409
        assert c.put("/api/notes/filing-apple-2024", auth=editor, json=body).status_code == 422
        assert c.get(url, auth=reader).json()["versions"][0]["version"] == 1
        result = c.post(
            "/api/search",
            auth=reader,
            json={"query": "Apple 2024 net income", "retrieval": "rerank"},
        )
        assert result.status_code == 200
        assert any("93,736" in e["text"] for e in result.json()["evidence"])


def test_rollback_on_interrupted_write(tmp_path):
    lab = filing_lab(tmp_path)
    rev = lab.corpus.revision
    with lab.corpus.connect() as db:
        db.execute(
            "CREATE TRIGGER abort_insert BEFORE INSERT ON chunks "
            "BEGIN SELECT RAISE(ABORT,'stop'); END;"
        )
    import sqlite3

    with pytest.raises(sqlite3.IntegrityError):
        publish(lab, "note-example", Note(title="Rollback", text="Stop here", base_version=0))
    assert lab.corpus.revision == rev
    assert versions(lab.corpus, "note-example") == []
    with pytest.raises(LabError):
        lab.corpus.document("note-example")


@pytest.fixture
def tools_path(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "tools"))


def test_retrieval_denominators(tools_path):
    from compare_retrieval import metrics

    result = metrics(
        [
            {"ranked_documents": ["a", "a", "b"], "required_documents": ["a", "b"]},
            {"ranked_documents": ["c", "b"], "required_documents": ["a", "b"]},
        ]
    )
    assert result == {
        "questions": 2,
        "hit_at_1": 1,
        "all_required_at_5": 1,
        "macro_recall_at_5": 0.75,
        "mrr_at_5": 0.75,
    }


def test_human_review_disagreements(tools_path):
    from grade_claims import compare_reviews, grade
    from prepare_human_review import packet

    run = {
        "complete": True,
        "records": [
            {
                "id": "exam",
                "repeat": 1,
                "status": "OK",
                "category": "example",
                "query": "Identify the marker",
                "reference_claims": ["alpha"],
                "answer": {
                    "text": "alpha",
                    "citations": [{"chunk_id": "s"}],
                    "claims": [{"text": "alpha", "citation_ids": ["s"]}],
                },
                "evidence": [],
            }
        ],
    }
    blob = json.dumps(run).encode()
    first = packet(blob)
    first.update(reviewer_type="human", reviewer_id="participant-a")
    row = first["records"][0]
    row.update(
        appropriate_status=True, review_date="2025-01-01", completeness="complete", rationale="test"
    )
    row["claims"][0].update(support="supported", rationale="test")
    with pytest.raises(ValueError, match="factuality"):
        grade(blob, first)
    row.update(factuality="correct")
    with pytest.raises(ValueError, match="distinct reviewer"):
        compare_reviews(blob, first, first)
    second = deepcopy(first)
    second["reviewer_id"] = "participant-b"
    second["records"][0]["completeness"] = "partial"
    result = compare_reviews(blob, first, second)
    assert result["decisions"] == 4
    assert [r["field"] for r in result["disagreements"]] == ["completeness"]
    assert result["reviewers"][0]["quality"]["factuality"]["rate"] == 1
    second["records"][0]["reference_claims"] = ["edited"]
    with pytest.raises(ValueError, match="reference"):
        compare_reviews(blob, first, second)
