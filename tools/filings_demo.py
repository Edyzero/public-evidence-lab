"""Loopback-only SEC filing search. Reader/editor credentials are supplied out of band."""

import argparse
import os
from pathlib import Path

import uvicorn

from public_evidence_lab.library import filing_lab
from public_evidence_lab.retrieval import SentenceEncoder
from public_evidence_lab.web import create_app

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state-dir", type=Path, default=ROOT / "state/filings")
    parser.add_argument("--port", type=int, default=8767)
    parser.add_argument("--model", type=Path, help="Optional local MiniLM directory")
    args = parser.parse_args()
    passwords = {name: os.environ.get(f"LAB_{name.upper()}", "") for name in ("reader", "editor")}
    if min(map(len, passwords.values())) < 16 or len(set(passwords.values())) != 2:
        parser.error("set distinct LAB_READER and LAB_EDITOR passwords (at least 16 characters)")
    encoder = (
        SentenceEncoder(args.model, ROOT / "config/minilm-ledger.json") if args.model else None
    )
    lab = filing_lab(args.state_dir, encoder=encoder)
    app = create_app(lab, filing_access=passwords)
    uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    main()
