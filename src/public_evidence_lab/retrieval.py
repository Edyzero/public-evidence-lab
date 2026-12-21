"""Rank passages with BM25, dense vectors, rank fusion or a second pass over hybrid hits."""

import json
import os
import uuid
from pathlib import Path

import numpy as np

from .corpus import Corpus, canonical, digest, tokens
from .schemas import Evidence, LabError


class HashEncoder:
    """Build signed token counts in 1,024 buckets without loading model weights."""

    identity = "original-token-hash-v1-1024"

    def encode(self, texts: list[str]) -> np.ndarray:
        matrix = np.zeros((len(texts), 1024), dtype=np.float32)
        for row, text in enumerate(texts):
            for word in tokens(text):
                number = int(digest(word)[:16], 16)
                matrix[row, number % 1024] += 1 if number & 1024 else -1
        lengths = np.linalg.norm(matrix, axis=1, keepdims=True)
        return matrix / np.maximum(lengths, 1e-12)


def verify_model_ledger(path: Path, purpose: str) -> dict:
    """Require an explicit administrator rights record, independently for each checkpoint."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        required = [
            "original_url",
            "publisher",
            "revision",
            "sha256",
            "license",
            "license_source",
            "attribution",
            "redistribution",
            "retrieved_at",
        ]
        if data.get("status") != "VERIFIED" or data.get("purpose") != purpose:
            raise ValueError
        if any(not isinstance(data.get(k), str) or not data[k] for k in required):
            raise ValueError
        if len(data["sha256"]) != 64 or any(c not in "0123456789abcdef" for c in data["sha256"]):
            raise ValueError
        return data
    except (OSError, ValueError, TypeError):
        raise LabError("MODEL_NOT_AVAILABLE") from None


class SentenceEncoder:
    """Load a verified local safetensors tree without hub access or custom remote code."""

    def __init__(self, directory: Path, ledger: Path):
        rights = verify_model_ledger(ledger, "embedding")
        if not directory.is_dir():
            raise LabError("MODEL_NOT_AVAILABLE")
        files = sorted(p for p in directory.rglob("*") if p.is_file())
        if any(p.is_symlink() or p.suffix in {".bin", ".pt", ".pkl", ".pickle"} for p in files):
            raise LabError("MODEL_NOT_AVAILABLE")
        tree_hash = digest(
            canonical(
                [(p.relative_to(directory).as_posix(), digest(p.read_bytes())) for p in files]
            )
        )
        if tree_hash != rights["sha256"]:
            raise LabError("MODEL_NOT_AVAILABLE")
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        try:
            from sentence_transformers import SentenceTransformer

            self.model = SentenceTransformer(
                str(directory.resolve()),
                device="cpu",
                local_files_only=True,
                trust_remote_code=False,
                model_kwargs={"use_safetensors": True},
            )
        except (ImportError, OSError, ValueError):
            raise LabError("MODEL_NOT_AVAILABLE") from None
        self.identity = "sentence-transformers:" + tree_hash

    def encode(self, texts: list[str]) -> np.ndarray:
        return np.asarray(self.model.encode(texts, normalize_embeddings=True), dtype=np.float32)


def rerank(query: str, candidates: list[Evidence]) -> list[Evidence]:
    """Rerank the fused top 20 using query coverage and ordered adjacent terms.

    No relevance labels, per-collection vocabulary or fitted coefficients.
    """
    words = tokens(query)
    terms = set(words)
    phrases = set(zip(words, words[1:], strict=False))
    scored = []
    for rank, passage in enumerate(candidates, 1):
        stream = tokens(passage.text)
        pairs = set(zip(stream, stream[1:], strict=False))
        coverage = len(terms.intersection(stream)) / max(1, len(terms))
        proximity = len(phrases & pairs) / max(1, len(phrases))
        score = 0.50 * coverage + 0.25 * proximity + 0.25 / rank
        scored.append(passage.model_copy(update={"score": score}))
    return sorted(scored, key=lambda item: (-item.score, item.chunk_id))


class Retriever:
    def __init__(self, corpus: Corpus, cache: Path, encoder=None):
        self.corpus = corpus
        self.cache = cache
        self.encoder = encoder or HashEncoder()

    def dense(self, query: str, revision: str, limit: int) -> list[Evidence]:
        evidence = self.corpus.all_chunks(revision)
        if not evidence:
            return []
        key = digest(revision + self.encoder.identity)
        path = self.cache / (key + ".npz")
        ids = [e.chunk_id for e in evidence]
        self.cache.mkdir(parents=True, exist_ok=True)
        if path.exists():
            try:
                with np.load(path, allow_pickle=False) as saved:
                    vectors = saved["vectors"]
                    if saved["ids"].tolist() != ids or saved["revision"].item() != revision:
                        raise ValueError
                    if vectors.ndim != 2 or vectors.shape[0] != len(ids):
                        raise ValueError
            except (OSError, ValueError, KeyError):
                raise LabError("ERROR") from None
        else:
            vectors = self.encoder.encode([e.text for e in evidence])
            # Publish only a complete archive. Previous revision files remain usable.
            temporary = self.cache / (key + "." + uuid.uuid4().hex + ".tmp")
            try:
                with temporary.open("xb") as stream:
                    np.savez_compressed(
                        stream, vectors=vectors, ids=np.array(ids), revision=revision
                    )
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, path)
            finally:
                temporary.unlink(missing_ok=True)
        query_vector = self.encoder.encode([query])[0]
        if vectors.shape[1] != len(query_vector) or not np.isfinite(vectors).all():
            raise LabError("ERROR")
        scores = vectors @ query_vector
        ranked = sorted(
            zip(evidence, scores, strict=True), key=lambda x: (-float(x[1]), x[0].chunk_id)
        )
        return [e.model_copy(update={"score": float(s)}) for e, s in ranked[:limit] if s > 0]

    def search(self, query: str, mode: str, revision: str, limit: int = 5) -> list[Evidence]:
        if mode == "bm25":
            return self.corpus.bm25(query, revision, limit)
        if mode == "dense":
            return self.dense(query, revision, limit)
        if mode == "rerank":
            return rerank(query, self.search(query, "hybrid", revision, 20))[:limit]
        if mode != "hybrid":
            raise LabError("INVALID_REQUEST")
        rankings = [self.corpus.bm25(query, revision, 20), self.dense(query, revision, 20)]
        scores, by_id = {}, {}
        for ranking in rankings:
            for rank, item in enumerate(ranking, 1):
                scores[item.chunk_id] = scores.get(item.chunk_id, 0.0) + 1 / (60 + rank)
                by_id[item.chunk_id] = item
        # Preserve the strongest lexical hit: many near-identical numeric rows can
        # otherwise outrank the one explanatory passage after rank fusion.
        ranked = sorted(scores, key=lambda cid: (-scores[cid], cid))
        anchor = [rankings[0][0].chunk_id] if rankings[0] else []
        ids = (anchor + [cid for cid in ranked if cid not in anchor])[:limit]
        return [by_id[cid].model_copy(update={"score": scores[cid]}) for cid in ids]
