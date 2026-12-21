"""Atomic SQLite snapshots, normalized offsets, and bounded evidence retrieval."""

import hashlib
import json
import re
import sqlite3
import unicodedata
from contextlib import contextmanager
from pathlib import Path

from .schemas import Document, Evidence, LabError

STOP = frozenset(
    "a an the is are was were what which how do does can of to in for and or "
    "please tell me about with on from when where much many i it be using".split()
)


def digest(value: str | bytes) -> str:
    return hashlib.sha256(value.encode("utf-8") if isinstance(value, str) else value).hexdigest()


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def normalize(text: str) -> str:
    """Offsets address NFC text with LF newlines, trimmed lines, and one final LF."""
    text = unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))
    return "\n".join(line.rstrip() for line in text.splitlines()).strip() + "\n"


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9_]+", text.lower()) if t not in STOP]


def chunks(doc: Document, size: int = 650) -> list[dict]:
    """Split sections at exact character boundaries; no overlap or invented offsets."""
    text = normalize(doc.text)
    section = doc.title
    spans = []
    start = 0
    for match in re.finditer(r"(?m)^#{1,6} (.+)\n", text):
        if match.start() > start:
            spans.append((start, match.start(), section))
        section = match.group(1)
        start = match.end()
    spans.append((start, len(text), section))
    result = []
    for begin, end, heading in spans:
        while begin < end:
            finish = min(begin + size, end)
            if finish < end:
                sentences = list(re.finditer(r"[.!?](?=\s)", text[begin:finish]))
                boundary = begin + sentences[-1].end() if sentences else -1
                if boundary < begin + size // 3:
                    boundary = text.rfind(" ", begin + size // 2, finish)
                if boundary > begin:
                    finish = boundary
            while begin < finish and text[begin].isspace():
                begin += 1
            while finish > begin and text[finish - 1].isspace():
                finish -= 1
            if finish > begin:
                snippet = text[begin:finish]
                result.append(
                    {
                        "chunk_id": digest(canonical([doc.id, heading, begin, snippet]))[:24],
                        "document_id": doc.id,
                        "section": heading,
                        "start": begin,
                        "end": finish,
                        "text": snippet,
                        "document_hash": digest(text),
                        "source_url": doc.source_url,
                    }
                )
            begin = max(finish, begin + 1)
    return result


class Corpus:
    """Readers see either the old complete transaction or the new complete transaction."""

    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS docs (id TEXT PRIMARY KEY, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS chunks (id TEXT PRIMARY KEY, payload TEXT NOT NULL);
                CREATE VIRTUAL TABLE IF NOT EXISTS fts USING fts5(id UNINDEXED, text);
            """)

    @contextmanager
    def connect(self):
        """Commit/rollback and close: sqlite's own context manager does not close handles."""
        connection = sqlite3.connect(self.path, timeout=10)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    @property
    def revision(self) -> str:
        with self.connect() as db:
            row = db.execute("SELECT value FROM meta WHERE key='revision'").fetchone()
        return row[0] if row else "EMPTY"

    def rebuild(self, documents: list[Document]) -> dict:
        """Replace documents, chunks and search entries together when the revision changes."""
        normalized = [d.model_copy(update={"text": normalize(d.text)}) for d in documents]
        normalized.sort(key=lambda d: d.id)
        if len({d.id for d in normalized}) != len(normalized):
            raise ValueError("duplicate document identifier")
        unique, aliases, seen = [], {}, {}
        for doc in normalized:
            key = digest(doc.text)
            if key in seen:
                aliases[doc.id] = seen[key]
            else:
                seen[key] = doc.id
                unique.append(doc)
        prepared = [c for d in unique for c in chunks(d)]
        revision = digest(
            canonical(
                {
                    "documents": [d.model_dump() for d in normalized],
                    "chunks": [c["chunk_id"] for c in prepared],
                }
            )
        )
        if self.revision == revision:
            return {"revision": revision, "changed": False, "aliases": aliases}
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM fts")
            db.execute("DELETE FROM chunks")
            db.execute("DELETE FROM docs")
            db.executemany(
                "INSERT INTO docs VALUES (?,?)", [(d.id, canonical(d.model_dump())) for d in unique]
            )
            db.executemany(
                "INSERT INTO chunks VALUES (?,?)", [(c["chunk_id"], canonical(c)) for c in prepared]
            )
            db.executemany(
                "INSERT INTO fts VALUES (?,?)", [(c["chunk_id"], c["text"]) for c in prepared]
            )
            db.execute("INSERT OR REPLACE INTO meta VALUES ('revision', ?)", (revision,))
            db.execute("INSERT OR REPLACE INTO meta VALUES ('aliases', ?)", (canonical(aliases),))
        return {"revision": revision, "changed": True, "aliases": aliases}

    def read(self, chunk_id: str, revision: str, score: float = 0.0) -> Evidence:
        with self.connect() as db:
            db.execute("BEGIN")
            current = db.execute("SELECT value FROM meta WHERE key='revision'").fetchone()
            if current is None or current[0] != revision:
                raise LabError("STALE_CITATION")
            row = db.execute("SELECT payload FROM chunks WHERE id=?", (chunk_id,)).fetchone()
        if row is None:
            raise LabError("INVALID_TOOL")
        return Evidence(**json.loads(row[0]), revision=revision, score=float(score))

    def all_chunks(self, revision: str) -> list[Evidence]:
        with self.connect() as db:
            db.execute("BEGIN")
            current = db.execute("SELECT value FROM meta WHERE key='revision'").fetchone()
            if (current[0] if current else "EMPTY") != revision:
                raise LabError("STALE_CITATION")
            return [
                Evidence(**json.loads(row[0]), revision=revision, score=0.0)
                for row in db.execute("SELECT payload FROM chunks ORDER BY id")
            ]

    def document(self, doc_id: str) -> dict:
        with self.connect() as db:
            row = db.execute("SELECT payload FROM docs WHERE id=?", (doc_id,)).fetchone()
        if row is None:
            raise LabError("INVALID_REQUEST")
        return json.loads(row[0])

    def bm25(self, query: str, revision: str, limit: int = 5) -> list[Evidence]:
        words = sorted(set(tokens(query)))[:40]
        if not words:
            return []
        expression = " OR ".join('"' + w + '"' for w in words)
        with self.connect() as db:
            rows = db.execute(
                "SELECT id, bm25(fts) AS score FROM fts WHERE fts MATCH ? "
                "ORDER BY score, id LIMIT ?",
                (expression, limit),
            ).fetchall()
        return [self.read(cid, revision, -score) for cid, score in rows]


def fixture_documents() -> list[Document]:
    """Load only shipped original documents; evaluation labels live elsewhere."""
    path = Path(__file__).parent / "fixtures" / "documents.json"
    return [Document.model_validate(d) for d in json.loads(path.read_text(encoding="utf-8"))]
