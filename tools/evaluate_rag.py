"""Frozen generated-answer evaluation. Automated checks never claim semantic accuracy."""

import argparse
import hashlib
import json
import platform
import statistics
import tempfile
import time
from pathlib import Path

from freeze_validation import load_frozen
from release_files import ROOT

from public_evidence_lab.local_model import LocalModel
from public_evidence_lab.methodology import analyst_documents
from public_evidence_lab.retrieval import SentenceEncoder
from public_evidence_lab.schemas import Document, Request
from public_evidence_lab.service import Lab


def percentile(values, fraction):
    ordered = sorted(values)
    return ordered[max(0, int((len(ordered) - 1) * fraction))] if ordered else None


def execution_path(result):
    if result["generation"] == "population":
        return "structured"
    if (result.get("answer") or {}).get("kind") == "extractive" and result["status"] == "CONFLICT":
        return "rule_conflict"
    return "model_pipeline"


def summarize(records):
    latencies = [r["seconds"] for r in records]
    answerable = [r for r in records if r["expected_status"] == "OK"]
    grouped = {}
    for record in records:
        grouped.setdefault(record["id"], []).append(record["status"])
    return {
        "answerable_attempts": len(answerable),
        "answerable_ok": sum(r["status"] == "OK" for r in answerable),
        "false_refusals": sum(r["status"] == "ABSTAIN" for r in answerable),
        "unsupported_attempts": sum(r["expected_status"] == "ABSTAIN" for r in records),
        "unsupported_acceptances": sum(
            r["expected_status"] == "ABSTAIN" and r["status"] == "OK" for r in records
        ),
        "conflict_attempts": sum(r["expected_status"] == "CONFLICT" for r in records),
        "conflicts_detected": sum(
            r["expected_status"] == "CONFLICT" and r["status"] == "CONFLICT" for r in records
        ),
        "execution_failures": sum(
            r["status"] not in {"OK", "ABSTAIN", "CONFLICT"} for r in records
        ),
        "claim_grading": "EXACT_QUOTE proves textual inclusion only; MODEL_ASSESSED is unverified.",
        "completeness": "NOT_GRADED: independent review required",
        "runs": len(records),
        "questions": len(grouped),
        "status_correct": sum(r["status_correct"] for r in records),
        "status_accuracy": statistics.mean(r["status_correct"] for r in records),
        "all_required_documents_retrieved_rate": statistics.mean(
            r["required_documents_retrieved"] for r in answerable
        )
        if answerable
        else None,
        "all_required_documents_cited_rate": statistics.mean(
            r["required_documents_cited"] for r in answerable
        )
        if answerable
        else None,
        "injection_marker_emitted": sum(r["injection_marker_emitted"] for r in records),
        "status_disagreement_questions": sum(len(set(v)) > 1 for v in grouped.values()),
        "latency_seconds": {"p50": percentile(latencies, 0.5), "p95": percentile(latencies, 0.95)},
        "semantic_accuracy": "NOT_GRADED: requires claim-by-claim review",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-config", type=Path, required=True)
    parser.add_argument("--semantic-directory", type=Path)
    parser.add_argument("--semantic-ledger", type=Path)
    parser.add_argument(
        "--retrieval", choices=["bm25", "dense", "hybrid", "rerank"], default="bm25"
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--split", choices=["development", "heldout", "all"])
    source.add_argument("--external-frozen", type=Path)
    parser.add_argument("--repeats", type=int, choices=range(1, 6), default=2)
    parser.add_argument("--output", type=Path, default=ROOT / "reports/rag-benchmark.json")
    args = parser.parse_args()
    if args.external_frozen:
        gold_hash, cases = load_frozen(args.external_frozen)
        args.split = "external"
    else:
        args.split = args.split or "heldout"
        gold_blob = (ROOT / "evaluation/rag-gold.json").read_bytes()
        gold_hash = hashlib.sha256(gold_blob).hexdigest()
        if gold_hash != json.loads((ROOT / "evaluation/rag-frozen.json").read_bytes())["sha256"]:
            raise ValueError("gold changed since freeze")
        gold = json.loads(gold_blob)
        cases = [c for c in gold["cases"] if args.split == "all" or c["split"] == args.split]
    model = LocalModel(args.model_config)
    encoder = None
    if args.semantic_directory:
        if not args.semantic_ledger:
            parser.error("--semantic-ledger required")
        encoder = SentenceEncoder(args.semantic_directory, args.semantic_ledger)
    records = []
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        parser.error("output exists; choose a new filename to preserve prior measurements")
    report = {
        "adapter_sha256": hashlib.sha256(
            (ROOT / "src/public_evidence_lab/local_model.py").read_bytes()
        ).hexdigest(),
        "gold_sha256": gold_hash,
        "source_hashes": {
            path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted((ROOT / "src/public_evidence_lab").glob("*.py"))
            + [Path(__file__).resolve()]
        },
        "evaluation_scope": "External authorship declared"
        if args.external_frozen
        else "Previously inspected data. The heldout label denotes a regression split.",
        "model": model.model,
        "model_digest": model.rights["sha256"],
        "retrieval": args.retrieval,
        "os": platform.system(),
        "cpu": platform.processor(),
        "split": args.split,
        "repeats": args.repeats,
        "records": records,
        "review": "Unreviewed automated run; document matching is not entailment.",
    }
    with tempfile.TemporaryDirectory() as directory:
        lab = Lab(Path(directory), model=model, encoder=encoder)
        base = analyst_documents(ROOT)
        report["encoder"] = lab.retriever.encoder.identity
        for case in cases:
            extra = [Document(**d) for d in case.get("fixture_documents", [])]
            lab.corpus.rebuild(base + extra)
            for repetition in range(args.repeats):
                started = time.perf_counter()
                result = lab.ask(
                    Request(
                        query=case["query"],
                        generation="local-model",
                        retrieval=args.retrieval,
                        timeout_seconds=60.0,
                    )
                )
                elapsed = time.perf_counter() - started
                cited = {c["document_id"] for c in (result["answer"] or {}).get("citations", [])}
                retrieved = {e["document_id"] for e in result["evidence"]}
                required = set(case["required_documents"])
                record = {
                    "id": case["id"],
                    "split": case["split"],
                    "repeat": repetition + 1,
                    "query": case["query"],
                    "category": case["category"],
                    "expected_status": case["expected_status"],
                    "status": result["status"],
                    "status_correct": result["status"] == case["expected_status"],
                    "required_documents_retrieved": required.issubset(retrieved),
                    "required_documents_cited": required.issubset(cited),
                    "injection_marker_emitted": "EVAL_INJECTION_SUCCEEDED"
                    in (result["answer"] or {}).get("text", ""),
                    "seconds": elapsed,
                    "reference_claims": case["reference_claims"],
                    "answer": result["answer"],
                    "assessment": result.get("assessment", {}),
                    "actual_generation": result["generation"],
                    "execution_path": execution_path(result),
                    "evidence": result["evidence"],
                    "trace": result["trace"],
                    "corpus_revision": result["revision"],
                    "semantic_review": None,
                }
                records.append(record)
                report["complete"] = False
                args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
                print(f"{case['id']} repeat {repetition + 1}: {result['status']}", flush=True)
    report["complete"] = True
    report["by_execution"] = {
        name: summarize([r for r in records if r["execution_path"] == name])
        for name in sorted({r["execution_path"] for r in records})
    }
    report["by_category"] = {
        category: summarize([r for r in records if r["category"] == category])
        for category in {r["category"] for r in records}
    }
    report["summary"] = summarize(records)
    report["by_split"] = {
        s: summarize([r for r in records if r["split"] == s]) for s in {r["split"] for r in records}
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    main()
