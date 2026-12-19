"""Frozen fresh validation or fixed development model comparison; never overwrite results."""

import argparse
import hashlib
import json
import platform
import tempfile
import time
from pathlib import Path

from release_files import ROOT

from public_evidence_lab.local_model import LocalModel
from public_evidence_lab.methodology import analyst_documents
from public_evidence_lab.retrieval import SentenceEncoder
from public_evidence_lab.schemas import Request
from public_evidence_lab.service import Lab


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--comparison", action="store_true")
    parser.add_argument("--repeats", type=int, choices=range(1, 4), default=1)
    parser.add_argument("--retrieval", choices=["bm25", "hybrid"], default="hybrid")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists")
    blob = (ROOT / "evaluation/grounding-fresh.json").read_bytes()
    targets = json.loads((ROOT / "evaluation/grounding-targets.json").read_text())
    assert hashlib.sha256(blob).hexdigest() == targets["fresh_sha256"]
    cases = json.loads(blob)["cases"]
    if args.comparison:
        development = json.loads((ROOT / "evaluation/rag-gold.json").read_text())["cases"]
        cases = [c for c in development if c["split"] == "development"]
    model = LocalModel(args.model_config)
    encoder = SentenceEncoder(ROOT / "models/all-MiniLM-L6-v2", ROOT / "config/minilm-ledger.json")
    records = []
    report = {
        "profile": "development-comparison" if args.comparison else "fresh-validation",
        "model": model.model,
        "digest": model.rights["sha256"],
        "retrieval": args.retrieval,
        "cpu": platform.processor(),
        "records": records,
        "limits": "Assistant-authored; statuses are not semantic accuracy. No human grading.",
    }
    with tempfile.TemporaryDirectory() as folder:
        lab = Lab(Path(folder), model=model, encoder=encoder)
        lab.corpus.rebuild(analyst_documents(ROOT))
        for case in [c for c in cases for _ in range(args.repeats)]:
            start = time.perf_counter()
            result = lab.ask(
                Request(
                    query=case["query"],
                    generation="local-model",
                    retrieval=args.retrieval,
                    timeout_seconds=60.0,
                )
            )
            records.append(
                {
                    "id": case.get("id", case["query"]),
                    "query": case["query"],
                    "expected_status": case["expected_status"],
                    "seconds": time.perf_counter() - start,
                    "result": result,
                }
            )
            args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
            print(case["query"] + ": " + result["status"], flush=True)
    report["status_correct"] = sum(r["expected_status"] == r["result"]["status"] for r in records)
    report["n"] = len(records)
    report["complete"] = True
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
