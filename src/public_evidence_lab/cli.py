"""Explicit setup, fixture demo, inspection, evaluation, and interactive review commands."""

import argparse
import json
from pathlib import Path

from .corpus import fixture_documents
from .local_model import LocalModel
from .schemas import LabError, Request, Review
from .service import Lab


def main():
    parser = argparse.ArgumentParser(prog="evidence-lab")
    parser.add_argument("--state", type=Path, default=Path("state"))
    sub = parser.add_subparsers(dest="command", required=True)
    demo = sub.add_parser("demo")
    demo.add_argument("--port", type=int, default=8766)
    demo.add_argument("--model-config", type=Path)
    ask = sub.add_parser("ask")
    ask.add_argument("query")
    ask.add_argument("--retrieval", choices=["bm25", "dense", "hybrid"], default="bm25")
    ask.add_argument(
        "--generation", choices=["fixture", "population", "local-model"], default="fixture"
    )
    ask.add_argument("--model-config", type=Path)
    ask.add_argument("--review", action="store_true")
    rebuild = sub.add_parser("rebuild")
    rebuild.add_argument("--profile", choices=["fixture", "python-tutorial"], default="fixture")
    acquire = sub.add_parser("acquire")
    acquire.add_argument("--allow-download", action="store_true")
    evaluate = sub.add_parser("evaluate")
    evaluate.add_argument("--split", choices=["development", "heldout"], default="heldout")
    evaluate.add_argument("--output", type=Path, default=Path("reports/heldout"))
    evaluate.add_argument("--root", type=Path, default=Path.cwd())
    evaluate.add_argument("--semantic-directory", type=Path)
    evaluate.add_argument("--semantic-ledger", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "evaluate":
            from .evaluation import evaluate
            from .retrieval import SentenceEncoder

            encoder = None
            if args.semantic_directory:
                if not args.semantic_ledger:
                    raise LabError("MODEL_NOT_AVAILABLE")
                encoder = SentenceEncoder(args.semantic_directory, args.semantic_ledger)
            result = evaluate(args.root, args.output, args.split, encoder)
            print(json.dumps(result["summary"], indent=2))
            return
        if args.command == "acquire":
            from .acquisition import acquire_python

            print(json.dumps(acquire_python(args.state, args.allow_download), indent=2))
            return
        model = LocalModel(args.model_config) if getattr(args, "model_config", None) else None
        lab = Lab(args.state, model=model)
        if args.command == "demo":
            import uvicorn

            from .web import create_app

            uvicorn.run(create_app(lab), host="127.0.0.1", port=args.port, access_log=False)
        elif args.command == "rebuild":
            if args.profile == "fixture":
                docs = fixture_documents()
            else:
                from .acquisition import load_python

                docs = load_python(args.state)
            print(json.dumps(lab.corpus.rebuild(docs), indent=2))
        else:
            response = lab.ask(
                Request(query=args.query, retrieval=args.retrieval, generation=args.generation)
            )
            print(json.dumps(response, indent=2))
            if args.review and response["review_state"] == "PENDING":
                typed = input(
                    "Review the exact answer and citations above. "
                    "Type its full review_digest to approve: "
                )
                if typed != response["review_digest"]:
                    raise LabError("REJECTED")
                lab.approve(response["request_id"], Review(digest=typed, approve=True))
                result = lab.export(response["request_id"])
                print("Saved local reviewed JSON and Markdown report: " + result["report_id"])
    except LabError as error:
        parser.exit(2, error.code + "\n")


if __name__ == "__main__":
    main()
