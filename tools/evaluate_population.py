"""Frozen public-data retrieval comparison and exact numeric-answer evaluation."""

import argparse
import hashlib
import json
import platform
import statistics
import tempfile
import time
from pathlib import Path

from public_evidence_lab.population import population_documents
from public_evidence_lab.schemas import Request
from public_evidence_lab.service import Lab

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--semantic-directory", type=Path)
    parser.add_argument("--semantic-ledger", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "reports/population-heldout.json")
    parser.add_argument("--gold", type=Path, default=ROOT / "evaluation/population-heldout.json")
    parser.add_argument("--frozen", type=Path, default=ROOT / "evaluation/population-frozen.json")
    args = parser.parse_args()
    encoder = None
    if args.semantic_directory:
        from public_evidence_lab.retrieval import SentenceEncoder

        if not args.semantic_ledger:
            parser.error("--semantic-ledger required")
        encoder = SentenceEncoder(args.semantic_directory, args.semantic_ledger)
    blob = args.gold.read_bytes()
    frozen = json.loads(args.frozen.read_text())
    assert hashlib.sha256(blob).hexdigest() == frozen["sha256"]
    cases = json.loads(blob)
    data = json.loads((ROOT / "third_party/worldbank-population/population.json").read_bytes())[1]
    raw = {(r["countryiso3code"].lower(), int(r["date"])): r["value"] for r in data}
    rows = []
    with tempfile.TemporaryDirectory() as directory:
        lab = Lab(Path(directory), encoder=encoder)
        lab.corpus.rebuild(population_documents(ROOT / "third_party/worldbank-population"))
        for case in cases:
            expected_ids = {f"population-{c}-{y}" for c in case["countries"] for y in case["years"]}
            began = time.perf_counter()
            result = lab.ask(Request(query=case["query"], generation="population"))
            elapsed = (time.perf_counter() - began) * 1000
            expected_status = "ABSTAIN" if case["operation"] == "abstain" else "OK"
            numeric = None
            if expected_status == "OK":
                values = [raw[c, y] for c in case["countries"] for y in case["years"]]
                if case["operation"] == "lookup":
                    needle = f"{values[0]:,} people"
                elif case["operation"] == "growth":
                    needle = f"{values[1] - values[0]:+,} people"
                else:
                    needle = f"{values[0] - values[1]:+,} people"
                numeric = needle in (result["answer"] or {}).get("text", "")
            retrieval = {}
            for mode in ["bm25", "dense", "hybrid"]:
                started = time.perf_counter()
                evidence = lab.retriever.search(case["query"], mode, lab.corpus.revision)
                found = [e.document_id for e in evidence]
                ranks = [i for i, d in enumerate(found, 1) if d in expected_ids]
                retrieval[mode] = {
                    "recall_at_5": len(set(found) & expected_ids) / len(expected_ids)
                    if expected_ids
                    else None,
                    "mrr_at_5": 1 / min(ranks) if ranks else (0 if expected_ids else None),
                    "ms": (time.perf_counter() - started) * 1000,
                }
            rows.append(
                {
                    "query": case["query"],
                    "status": result["status"],
                    "status_correct": result["status"] == expected_status,
                    "numeric_correct": numeric,
                    "total_ms": elapsed,
                    "exact_operands_cited": {
                        c["document_id"] for c in (result["answer"] or {}).get("citations", [])
                    }
                    == expected_ids,
                    "retrieval": retrieval,
                }
            )
    report = {
        "profile": frozen.get("profile", "population-frozen-regression-v1"),
        "gold_sha256": frozen["sha256"],
        "hardware": {"os": platform.system(), "cpu": platform.processor()},
        "n": len(rows),
        "status_correct": sum(r["status_correct"] for r in rows),
        "numeric_correct": sum(r["numeric_correct"] is True for r in rows),
        "numeric_denominator": sum(r["numeric_correct"] is not None for r in rows),
        "mean_total_ms": statistics.mean(r["total_ms"] for r in rows),
        "encoder": lab.retriever.encoder.identity,
        "cases": rows,
    }
    args.output.write_text(json.dumps(report, indent=2))
    report["retrieval_summary"] = {}
    for mode in ["bm25", "dense", "hybrid"]:
        eligible = [r["retrieval"][mode] for r in rows if r["numeric_correct"] is not None]
        report["retrieval_summary"][mode] = {
            "n": len(eligible),
            "recall_at_5": statistics.mean(r["recall_at_5"] for r in eligible),
            "mrr_at_5": statistics.mean(r["mrr_at_5"] for r in eligible),
        }
    report["limitation"] = frozen.get(
        "limitation",
        "Small regression set with a known unsupported-year example. No tuning.",
    )
    args.output.write_text(json.dumps(report, indent=2))
    print(json.dumps({k: v for k, v in report.items() if k != "cases"}, indent=2))


if __name__ == "__main__":
    main()
