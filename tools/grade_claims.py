"""Aggregate explicit claim reviews without presenting automated proxies as semantic truth."""

import argparse
import hashlib
import json
from datetime import date
from pathlib import Path


def grade(run_blob, reviews):
    if hashlib.sha256(run_blob).hexdigest() != reviews["run_sha256"]:
        raise ValueError("reviews do not match the retained run")
    run = json.loads(run_blob)
    by_id = {(r["id"], r["repeat"]): r for r in run["records"]}
    if not reviews["records"] or len(by_id) != len(run["records"]):
        raise ValueError("empty reviews or duplicate attempts in run")
    human = reviews.get("reviewer_type") == "human"
    if human and not reviews.get("reviewer_id", "").strip():
        raise ValueError("reviewer ID required")
    seen, claims, complete = set(), [], 0
    for review in reviews["records"]:
        key = (review["id"], review["repeat"])
        if key not in by_id or key in seen:
            raise ValueError("unknown or duplicate reviewed attempt")
        if review["completeness"] not in {"complete", "partial", "incorrect"}:
            raise ValueError("invalid completeness grade")
        seen.add(key)
        complete += review["completeness"] == "complete"
        answer = by_id[key]["answer"] or {"text": "", "citations": []}
        allowed = {c["chunk_id"] for c in answer["citations"]}
        if human:
            if not review.get("rationale", "").strip() or not isinstance(
                review.get("appropriate_status"), bool
            ):
                raise ValueError("status decision and rationale required")
            date.fromisoformat(review["review_date"])
            if "answer" in review and review["answer"] != by_id[key]["answer"]:
                raise ValueError("reviewed answer changed")
            if "evidence" in review and review["evidence"] != by_id[key]["evidence"]:
                raise ValueError("reviewed evidence changed")
        original = answer.get("claims", [])
        if original and [(r["text"], r["citation_ids"]) for r in review["claims"]] != [
            (c["text"], c["citation_ids"]) for c in original
        ]:
            raise ValueError("review must retain every claim and its own citations in order")
        for claim in review["claims"]:
            if claim["support"] not in {"supported", "contradicted", "unsupported"}:
                raise ValueError("invalid support grade")
            if not claim["text"] or claim["text"] not in answer["text"]:
                raise ValueError("review claim must quote the answer verbatim")
            if not set(claim["citation_ids"]).issubset(allowed):
                raise ValueError("review references an uncited passage")
            if claim["support"] == "supported" and not claim["citation_ids"]:
                raise ValueError("supported claim needs evidence")
            if not claim["rationale"]:
                raise ValueError("review rationale required")
            claims.append(claim)
    return {
        "reviewer_type": reviews["reviewer_type"],
        "reviewer_id": reviews["reviewer_id"],
        "reviewed_attempts": len(seen),
        "total_attempts": len(by_id),
        "status_judgments": sum(
            isinstance(r.get("appropriate_status"), bool) for r in reviews["records"]
        ),
        "appropriate_status_count": sum(
            r.get("appropriate_status") is True for r in reviews["records"]
        ),
        "reviewed_claims": len(claims),
        "supported_claims": sum(c["support"] == "supported" for c in claims),
        "unsupported_claims": sum(c["support"] == "unsupported" for c in claims),
        "contradicted_claims": sum(c["support"] == "contradicted" for c in claims),
        "complete_answers": complete,
        "sampling": reviews["sampling"],
        "by_category": {
            category: {
                "reviewed_attempts": len(group),
                "complete_answers": sum(r["completeness"] == "complete" for r in group),
                "reviewed_claims": sum(len(r["claims"]) for r in group),
                "supported_claims": sum(
                    c["support"] == "supported" for r in group for c in r["claims"]
                ),
            }
            for category in {by_id[(r["id"], r["repeat"])]["category"] for r in reviews["records"]}
            for group in [
                [
                    r
                    for r in reviews["records"]
                    if by_id[(r["id"], r["repeat"])]["category"] == category
                ]
            ]
        },
        "limits": "Reviewer judgments on the stated sample; not whole-benchmark accuracy. "
        "Textual inclusion validates review references, not semantic entailment.",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output exists")
    reviews = json.loads(args.reviews.read_text(encoding="utf-8"))
    if reviews["reviewer_type"] not in {"assistant", "human", "automated"}:
        parser.error("reviewer_type must be explicit")
    result = grade(args.run.read_bytes(), reviews)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
