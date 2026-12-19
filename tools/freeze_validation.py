"""Freeze externally authored questions before running a candidate; preserve source bytes."""

import argparse
import hashlib
import json
from pathlib import Path

from release_files import ROOT


def validate(data, seen_queries):
    if not data.get("author_id") or data.get("author_type") != "human":
        raise ValueError("named human authorship declaration required; tool cannot verify identity")
    if not data.get("cases"):
        raise ValueError("empty validation set")
    seen_ids, normalized = set(), set(seen_queries)
    for case in data["cases"]:
        key = " ".join(case["query"].lower().split())
        if not key or key in normalized or case["id"] in seen_ids:
            raise ValueError("duplicate or previously inspected question")
        if case["expected_status"] not in {"OK", "ABSTAIN", "CONFLICT"}:
            raise ValueError("invalid expected status")
        if not case.get("reference_claims") or not case.get("category"):
            raise ValueError("reference claims and category required")
        documents = case.get("required_documents")
        if not isinstance(documents, list) or not all(
            isinstance(d, str) and d.strip() for d in documents
        ):
            raise ValueError("required_documents must be a list of document IDs")
        if not documents and case["expected_status"] == "OK":
            raise ValueError("answerable cases require at least one document")
        normalized.add(key)
        seen_ids.add(case["id"])


def inspected_queries():
    seen = []
    for name in ("rag-gold.json", "grounding-fresh.json"):
        cases = json.loads((ROOT / "evaluation" / name).read_text(encoding="utf-8"))["cases"]
        seen.extend(" ".join(c["query"].lower().split()) for c in cases)
    return seen


def load_frozen(path):
    artifact = json.loads(path.read_bytes())
    source = bytes.fromhex(artifact["source_bytes_hex"])
    if hashlib.sha256(source).hexdigest() != artifact["sha256"]:
        raise ValueError("source hash mismatch")
    data = json.loads(source)
    if data != artifact["questions"]:
        raise ValueError("frozen questions differ from original bytes")
    validate(data, inspected_queries())
    return artifact["sha256"], [dict(case, split="external") for case in data["cases"]]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    blob = args.input.read_bytes()
    data = json.loads(blob)
    validate(data, inspected_queries())
    artifact = {
        "sha256": hashlib.sha256(blob).hexdigest(),
        "questions": data,
        "source_bytes_hex": blob.hex(),
        "limits": "Authorship is declared, not authenticated. Paraphrase leakage needs review.",
    }
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(artifact, stream, indent=2)


if __name__ == "__main__":
    main()
