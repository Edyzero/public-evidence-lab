"""Maintainer-only rights verification fetch for this explicitly selected public release."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://raw.githubusercontent.com/python/cpython/v3.12.8/"


def main():
    output = ROOT / "third_party/python-3.12.8"
    output.mkdir(parents=True, exist_ok=True)
    entries = []
    with httpx.Client(trust_env=False, timeout=30, follow_redirects=False) as client:
        for name in [
            "LICENSE",
            "Doc/license.rst",
            "Doc/copyright.rst",
            "Doc/tutorial/controlflow.rst",
            "Doc/tutorial/datastructures.rst",
            "Doc/tutorial/errors.rst",
            "Doc/tutorial/modules.rst",
            "Doc/tutorial/inputoutput.rst",
        ]:
            response = client.get(BASE + name)
            response.raise_for_status()
            blob = response.content
            destination = output / name.replace("/", "_")
            destination.write_bytes(blob)
            entries.append(
                {
                    "path": name,
                    "url": BASE + name,
                    "sha256": hashlib.sha256(blob).hexdigest(),
                    "bytes": len(blob),
                    "retrieved_at": datetime.now(UTC).isoformat(),
                }
            )
    (output / "fetch-record.json").write_text(
        json.dumps(entries, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(entries, indent=2))


if __name__ == "__main__":
    main()
