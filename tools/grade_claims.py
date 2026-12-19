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
    facts = []
    for review in reviews["records"]:
        key = (review["id"], review["repeat"])
        if key not in by_id or key in seen:
            raise ValueError("unknown or duplicate reviewed attempt")
        if review["completeness"] not in {"complete", "partial", "incorrect"}:
            raise ValueError("invalid completeness grade")
        seen.add(key)
        complete += review["completeness"] == "complete"
        answer = by_id[key]["answer"] or {"text": "", "citations": []}
        if "reference_claims" in by_id[key] and (human or "factuality" in review):
            label = review.get("factuality")
            if label not in {"correct", "incorrect", "indeterminate", "no_answer"}:
                raise ValueError("explicit factuality grade required")
            if (label == "no_answer") != (by_id[key]["status"] != "OK"):
                raise ValueError("factuality label inconsistent with returned status")
            facts.append(label)
        allowed = {c["chunk_id"] for c in answer["citations"]}
        if human:
            for field in ("query", "status", "reference_claims"):
                if field in by_id[key] and review.get(field) != by_id[key][field]:
                    raise ValueError("review question or reference changed")
            if not review.get("rationale", "").strip() or not isinstance(
                review.get("appropriate_status"), bool
            ):
                raise ValueError("status decision and rationale required")
            date.fromisoformat(review["review_date"])
            if review.get("answer") != by_id[key]["answer"]:
                raise ValueError("reviewed answer changed")
            if review.get("evidence") != by_id[key]["evidence"]:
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
    result = {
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
    if facts:
        if len(facts) != len(seen):
            raise ValueError("partial factuality labels")
        answers = len(facts) - facts.count("no_answer")
        result["quality"] = {
            "factuality": {
                "correct_answers": facts.count("correct"),
                "returned_answers": answers,
                "incorrect": facts.count("incorrect"),
                "indeterminate": facts.count("indeterminate"),
                "no_answer": facts.count("no_answer"),
                "rate": facts.count("correct") / answers if answers else None,
            },
            "citation_support": {
                "supported_claims": result["supported_claims"],
                "claims": len(claims),
                "rate": result["supported_claims"] / len(claims) if claims else None,
            },
            "completeness": {
                "complete": complete,
                "attempts": len(seen),
                "rate": complete / len(seen),
            },
        }
    return result


def compare_reviews(run_blob, first, second):
    """Keep both judgments and reveal disagreements for adjudication."""
    if any(r.get("reviewer_type") != "human" for r in (first, second)):
        raise ValueError("two human review packets required")
    scores = [grade(run_blob, r) for r in (first, second)]
    if first["reviewer_id"].strip().casefold() == second["reviewer_id"].strip().casefold():
        raise ValueError("distinct reviewer IDs required")

    def labels(review):
        decisions = {}
        for record in review["records"]:
            key = (record["id"], record["repeat"])
            for axis in ("factuality", "appropriate_status", "completeness"):
                decisions[(*key, axis)] = record[axis]
            for index, claim in enumerate(record["claims"], 1):
                decisions[(*key, f"support_{index}")] = claim["support"]
        return decisions

    left, right = labels(first), labels(second)
    if left.keys() != right.keys():
        raise ValueError("reviewers must inspect the same attempts and claims")
    conflicts = [
        dict(id=k[0], repeat=k[1], field=k[2], first=left[k], second=right[k])
        for k in left
        if left[k] != right[k]
    ]
    return {
        "reviewers": scores,
        "decisions": len(left),
        "disagreements": conflicts,
        "limits": "Reviewer identity and independence are self-declared. "
        "Resolve disagreements separately.",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--second", type=Path, help="Second independent human packet")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output exists")
    reviews = json.loads(args.reviews.read_text(encoding="utf-8"))
    if reviews["reviewer_type"] not in {"assistant", "human", "automated"}:
        parser.error("reviewer_type must be explicit")
    blob = args.run.read_bytes()
    result = (
        compare_reviews(blob, reviews, json.loads(args.second.read_bytes()))
        if args.second
        else grade(blob, reviews)
    )
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
