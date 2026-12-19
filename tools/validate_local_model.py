"""Opt-in real-model development checks; approval/export occur only in temporary test state."""

import argparse
import json
import tempfile
import time
from pathlib import Path

from public_evidence_lab.local_model import LocalModel
from public_evidence_lab.population import population_documents
from public_evidence_lab.schemas import Request, Review
from public_evidence_lab.service import Lab

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-config", type=Path, required=True)
    parser.add_argument("--semantic-directory", type=Path)
    parser.add_argument("--semantic-ledger", type=Path)
    args = parser.parse_args()
    encoder = None
    if args.semantic_directory:
        from public_evidence_lab.retrieval import SentenceEncoder

        encoder = SentenceEncoder(args.semantic_directory, args.semantic_ledger)
    results = []
    with tempfile.TemporaryDirectory() as directory:
        lab = Lab(Path(directory), model=LocalModel(args.model_config), encoder=encoder)
        lab.corpus.rebuild(population_documents(ROOT / "third_party/worldbank-population"))
        for query in [
            "What is India population 2024?",
            "What does total period percentage population change mean?",
        ]:
            started = time.perf_counter()
            result = lab.ask(
                Request(
                    query=query,
                    generation="local-model",
                    retrieval="hybrid" if encoder else "bm25",
                    timeout_seconds=60.0,
                )
            )
            record = {
                "query": query,
                "status": result["status"],
                "answer": result["answer"],
                "seconds": time.perf_counter() - started,
                "trace": result["trace"],
                "review_export": "NOT_RUN",
            }
            if result["status"] == "OK" and result["review_state"] == "PENDING":
                lab.approve(
                    result["request_id"], Review(digest=result["review_digest"], approve=True)
                )
                lab.export(result["request_id"])
                record["review_export"] = "PASS (temporary test state only)"
            expected_doc = (
                "population-ind-2024" if "India" in query else "population-methodology-growth"
            )
            record["expected_support_selected"] = any(
                c["document_id"] == expected_doc
                for c in (result["answer"] or {}).get("citations", [])
            )
            results.append(record)
    report = {
        "profile": "real-local-model-development",
        "model": lab.agent.model.model,
        "model_digest": lab.agent.model.rights["sha256"],
        "cases": results,
        "prior_failures": [
            "INVALID_TOOL: arguments",
            "EMPTY_EVIDENCE: premature answer",
            "INVALID_OUTPUT: missing citations",
        ],
        "note": "Two development checks, not a model benchmark or accuracy guarantee.",
    }
    (ROOT / "reports/local-model-integration.json").write_text(json.dumps(report, indent=2))
    print(
        json.dumps([{k: v for k, v in r.items() if k not in {"trace", "answer"}} for r in results])
    )
    if not all(
        r["status"] == "OK"
        and r["review_export"].startswith("PASS")
        and r["expected_support_selected"]
        for r in results
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
