"""Build the offline World Bank population index and serve the cited numeric demo."""

import argparse
from pathlib import Path

import uvicorn

from public_evidence_lab.methodology import analyst_documents
from public_evidence_lab.service import Lab
from public_evidence_lab.web import create_app

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--model-config", type=Path)
    parser.add_argument("--semantic-directory", type=Path)
    parser.add_argument("--semantic-ledger", type=Path)
    parser.add_argument("--state-dir", type=Path, default=ROOT / "state/population-demo")
    parser.add_argument("--listen-host", choices=["127.0.0.1", "0.0.0.0"], default="127.0.0.1")
    args = parser.parse_args()
    from public_evidence_lab.local_model import LocalModel
    from public_evidence_lab.retrieval import SentenceEncoder

    model = LocalModel(args.model_config) if args.model_config else None
    encoder = None
    if args.semantic_directory:
        if not args.semantic_ledger:
            parser.error("--semantic-ledger is required")
        encoder = SentenceEncoder(args.semantic_directory, args.semantic_ledger)
    docs = analyst_documents(ROOT)
    lab = Lab(args.state_dir, model=model, encoder=encoder)
    lab.corpus.rebuild(docs)
    uvicorn.run(create_app(lab), host=args.listen_host, port=args.port, access_log=False)


if __name__ == "__main__":
    main()
