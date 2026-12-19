"""Prepare an ungraded packet from retained outputs; never invent human judgments."""

import argparse
import hashlib
import json
from pathlib import Path


def packet(blob):
    run = json.loads(blob)
    if not run.get("complete") or not run.get("records"):
        raise ValueError("review requires a completed evaluation")
    return {
        "run_sha256": hashlib.sha256(blob).hexdigest(),
        "reviewer_type": "UNASSIGNED",
        "reviewer_id": "",
        "sampling": "All retained attempts; review independently before filling labels.",
        "records": [
            {
                "id": row["id"],
                "repeat": row["repeat"],
                "query": row["query"],
                "status": row["status"],
                "reference_claims": row.get("reference_claims", []),
                "factuality": "UNREVIEWED",
                "completeness": "UNREVIEWED",
                "appropriate_status": None,
                "rationale": "",
                "review_date": "",
                "claims": [
                    {
                        "text": c["text"],
                        "citation_ids": c["citation_ids"],
                        "support": "UNREVIEWED",
                        "rationale": "",
                    }
                    for c in (row["answer"] or {}).get("claims", [])
                ],
                "answer": row["answer"],
                "evidence": row["evidence"],
            }
            for row in run["records"]
        ],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(packet(args.run.read_bytes()), stream, indent=2)


if __name__ == "__main__":
    main()
