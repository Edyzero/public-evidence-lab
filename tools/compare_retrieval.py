"""Compare document rankings on the same queries. Relevance labels stay out of the index."""

import argparse
import json
import platform
import tempfile
from importlib.metadata import version
from pathlib import Path

from release_files import ROOT

from public_evidence_lab.corpus import Corpus, digest
from public_evidence_lab.filings import filing_documents
from public_evidence_lab.methodology import analyst_documents
from public_evidence_lab.retrieval import Retriever, SentenceEncoder
from public_evidence_lab.schemas import Document

MODES = ("bm25", "dense", "hybrid", "rerank")


def metrics(rows):
    """Match document IDs among five passages. A repeated passage cannot inflate recall."""
    total, first, covered, recall, reciprocal = 0, 0, 0, 0.0, 0.0
    for row in rows:
        required, ranked = set(row["required_documents"]), row["ranked_documents"]
        if not required:
            raise ValueError("missing relevance labels")
        positions = [i for i, doc in enumerate(ranked[:5], 1) if doc in required]
        total += 1
        first += bool(positions and positions[0] == 1)
        covered += required.issubset(ranked[:5])
        recall += len(required.intersection(ranked[:5])) / len(required)
        reciprocal += 1 / positions[0] if positions else 0
    if not total:
        raise ValueError("empty results")
    return {
        "questions": total,
        "hit_at_1": first,
        "all_required_at_5": covered,
        "macro_recall_at_5": round(recall / total, 5),
        "mrr_at_5": round(reciprocal / total, 5),
    }


def run(encoder, cache):
    gold = (ROOT / "evaluation/rag-gold.json").read_bytes()
    if digest(gold) != json.loads((ROOT / "evaluation/rag-frozen.json").read_bytes())["sha256"]:
        raise ValueError("population gold changed")
    finance = (ROOT / "evaluation/filings-retrieval.json").read_bytes()
    questions = [
        dict(c, domain="population")
        for c in json.loads(gold)["cases"]
        if c["expected_status"] == "OK" and c["category"] != "lookup"
    ] + [dict(c, domain="filings") for c in json.loads(finance)]
    docs = analyst_documents(ROOT) + filing_documents()
    corpus = Corpus(cache / "index.sqlite")
    retriever = Retriever(corpus, cache / "vectors", encoder)
    observed = []
    for q in questions:
        extras = [Document(**d) for d in q.get("fixture_documents", [])]
        revision = corpus.rebuild(docs + extras)["revision"]
        if not set(q["required_documents"]).issubset({d.id for d in docs + extras}):
            raise ValueError(f"unknown reference: {q['id']}")
        for mode in MODES:
            hits = retriever.search(q["query"], mode, revision, limit=5)
            observed.append(
                {
                    "id": q["id"],
                    "domain": q["domain"],
                    "revision": revision,
                    "mode": mode,
                    "required_documents": q["required_documents"],
                    "ranked_documents": [r.document_id for r in hits],
                    "chunks": [r.chunk_id for r in hits],
                }
            )
    return {
        "scope": "Exploratory document matching. No entailment grading or generation.",
        "encoder": encoder.identity,
        "python": platform.python_version(),
        "platform": platform.system(),
        "inputs": {"rag-gold.json": digest(gold), "filings-retrieval.json": digest(finance)},
        "base_documents": len(docs),
        "summary": {
            domain: {
                mode: metrics(
                    [
                        row
                        for row in observed
                        if row["mode"] == mode and domain in ("all", row["domain"])
                    ]
                )
                for mode in MODES
            }
            for domain in ("all", "population", "filings")
        },
        "observations": observed,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=ROOT / "models/all-MiniLM-L6-v2")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("choose an unused file")
    encoder = SentenceEncoder(args.model, ROOT / "config/minilm-ledger.json")
    with tempfile.TemporaryDirectory() as directory:
        result = run(encoder, Path(directory))
    result["versions"] = {p: version(p) for p in ("sentence-transformers", "numpy", "torch")}
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()
