"""Incremental notes stored separately from immutable, source-backed filing facts."""

import json
from pathlib import Path

from pydantic import Field

from .corpus import Corpus, canonical, chunks, digest, normalize
from .filings import filing_documents
from .schemas import Document, LabError, Strict
from .service import Lab


class Note(Strict):
    base_version: int = Field(ge=0)
    title: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=1, max_length=3000)


def filing_lab(path: Path, encoder=None, model=None) -> Lab:
    """Initialize once. A subsequent start preserves the current note versions."""
    corpus = Corpus(path / "corpus.sqlite")
    if corpus.revision == "EMPTY":
        corpus.rebuild(filing_documents())
    with corpus.connect() as db:
        expected = {doc.id: doc.model_dump() for doc in filing_documents()}
        actual = {
            key: json.loads(value)
            for key, value in db.execute("SELECT id,payload FROM docs")
            if not key.startswith("note-")
        }
        if actual != expected:
            raise ValueError("select a dedicated filing state directory")
        db.executescript("""
            CREATE TABLE IF NOT EXISTS note_versions (
                id TEXT NOT NULL, version INTEGER NOT NULL,
                revision TEXT NOT NULL, payload TEXT NOT NULL,
                saved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (id, version)
            );
            CREATE TABLE IF NOT EXISTS note_chunks (
                document_id TEXT NOT NULL, chunk_id TEXT PRIMARY KEY
            );
        """)
    return Lab(path, encoder=encoder, model=model)


def versions(corpus: Corpus, note_id: str) -> list[dict]:
    with corpus.connect() as db:
        rows = db.execute(
            "SELECT version,revision,payload,saved_at FROM note_versions "
            "WHERE id=? ORDER BY version DESC",
            (note_id,),
        ).fetchall()
    return [
        {
            "version": version,
            "revision": revision,
            "document": json.loads(payload),
            "saved_at_utc": saved,
        }
        for version, revision, payload, saved in rows
    ]


def publish(lab: Lab, note_id: str, note: Note) -> dict:
    """Optimistic write. Update only the current note in the live document and FTS index."""
    if not note_id.startswith("note-") or not note.title.strip() or not note.text.strip():
        raise LabError("INVALID_REQUEST")
    document = Document(
        id=note_id, title=note.title.strip(), text=normalize(note.text), synthetic=True
    )
    payload = canonical(document.model_dump())
    snippets = chunks(document)
    if not snippets:
        raise LabError("EMPTY_EVIDENCE")
    with lab.lock, lab.corpus.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        latest = db.execute(
            "SELECT version,payload FROM note_versions WHERE id=? ORDER BY version DESC LIMIT 1",
            (note_id,),
        ).fetchone()
        if (latest[0] if latest else 0) != note.base_version:
            raise LabError("STALE_CITATION")
        parent = db.execute("SELECT value FROM meta WHERE key='revision'").fetchone()[0]
        if latest and payload == latest[1]:
            return {"version": note.base_version, "revision": parent, "changed": False}
        version = note.base_version + 1
        revision = digest(canonical([parent, version, payload]))
        db.execute(
            "INSERT INTO note_versions(id,version,revision,payload) VALUES(?,?,?,?)",
            (note_id, version, revision, payload),
        )
        db.execute("INSERT OR REPLACE INTO docs VALUES (?,?)", (note_id, payload))
        previous = db.execute(
            "SELECT chunk_id FROM note_chunks WHERE document_id=?", (note_id,)
        ).fetchall()
        db.executemany("DELETE FROM fts WHERE id=?", previous)
        db.executemany("DELETE FROM chunks WHERE id=?", previous)
        db.execute("DELETE FROM note_chunks WHERE document_id=?", (note_id,))
        for c in snippets:
            db.execute("INSERT INTO note_chunks VALUES(?,?)", (note_id, c["chunk_id"]))
            db.execute("INSERT INTO chunks VALUES(?,?)", (c["chunk_id"], canonical(c)))
            db.execute("INSERT INTO fts VALUES(?,?)", (c["chunk_id"], c["text"]))
        db.execute("UPDATE meta SET value=? WHERE key='revision'", (revision,))
    return {"version": version, "revision": revision, "changed": True}
