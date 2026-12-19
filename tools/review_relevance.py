"""Apply explicit alternative passage judgments to a retained run without rerunning it."""

import argparse
import hashlib
import json
from pathlib import Path


def covers(groups, passage_ids):
    """Each required fact needs at least one of its explicitly accepted passages."""
    if not groups or any(not group for group in groups):
        raise ValueError("nonempty relevance groups required")
    return all(set(group) & set(passage_ids) for group in groups)


def review(run_blob, judgments):
    if hashlib.sha256(run_blob).hexdigest() != judgments["run_sha256"]:
        raise ValueError("judgments do not match retained run")
    records = {(r["id"], r["repeat"]): r for r in json.loads(run_blob)["records"]}
    results = []
    for judgment in judgments["records"]:
        record = records[(judgment["id"], judgment["repeat"])]
        groups = judgment["acceptable_passage_groups"]
        cited = [c["chunk_id"] for c in (record["answer"] or {}).get("citations", [])]
        retrieved = [e["chunk_id"] for e in record["evidence"]]
        results.append(
            {
                "id": record["id"],
                "repeat": record["repeat"],
                "retrieved": covers(groups, retrieved),
                "cited": covers(groups, cited),
            }
        )
    return {
        "reviewer_type": judgments["reviewer_type"],
        "records": results,
        "limits": "Explicit relevance judgments only; no claim of entailment or completeness.",
    }


def main():
    parser = argparse.ArgumentParser()
    for name in ("run", "judgments", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output exists")
    result = review(args.run.read_bytes(), json.loads(args.judgments.read_text()))
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
