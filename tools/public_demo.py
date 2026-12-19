"""Rebuild the public profile from hash-verified bundled sources; optionally serve it."""

import argparse
import json
from pathlib import Path

from public_evidence_lab.acquisition import load_python, manifest
from public_evidence_lab.corpus import digest
from public_evidence_lab.schemas import Request
from public_evidence_lab.service import Lab

ROOT = Path(__file__).resolve().parents[1]


def prepare(state: Path) -> Lab:
    target = state / "downloads/python-3.12.8"
    target.mkdir(parents=True, exist_ok=True)
    staged = []
    for entry in manifest()["artifacts"]:
        name = entry["path"].replace("/", "_")
        blob = (ROOT / "third_party/python-3.12.8" / name).read_bytes()
        if digest(blob) != entry["sha256"]:
            raise ValueError("Public source hash mismatch")
        staged.append((name, blob))
    for name, blob in staged:
        (target / name).write_bytes(blob)
    lab = Lab(state)
    lab.corpus.rebuild(load_python(state))
    return lab


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    lab = prepare(ROOT / "state/public-demo")
    if args.check:
        cases = [
            ("list comprehensions", "datastructures"),
            ("handling exceptions", "errors"),
            ("reading and writing files", "inputoutput"),
            ("import modules", "modules"),
            ("default argument values", "controlflow"),
        ]
        results = []
        for query, chapter in cases:
            response = lab.search(Request(query=query))
            results.append(
                {
                    "query": query,
                    "expected_chapter": chapter,
                    "found": any(chapter in e["document_id"] for e in response["evidence"]),
                    "documents": [e["document_id"] for e in response["evidence"]],
                }
            )
        report = {
            "profile": manifest()["profile"],
            "revision": lab.corpus.revision,
            "kind": "development smoke checks, not a held-out benchmark",
            "results": results,
            "passed": all(r["found"] for r in results),
        }
        (ROOT / "reports/public-demo.json").write_text(json.dumps(report, indent=2))
        print(json.dumps(report, indent=2))
        raise SystemExit(0 if report["passed"] else 1)
    import uvicorn

    from public_evidence_lab.web import create_app

    uvicorn.run(create_app(lab), host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    main()
