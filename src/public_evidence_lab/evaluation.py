"""Frozen original labels are loaded only by evaluation, never by app/generation modules."""

import importlib.metadata
import json
import platform
import statistics
import tempfile
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from . import __version__
from .agent import Agent
from .answers import validate_answer
from .corpus import Corpus, canonical, digest, fixture_documents, tokens
from .retrieval import Retriever
from .schemas import Answer, Evidence, LabError


def word_f1(predicted: str, expected: str) -> float:
    left, right = Counter(tokens(predicted)), Counter(tokens(expected))
    overlap = sum((left & right).values())
    if not left or not right:
        return float(left == right)
    return 2 * overlap / (sum(left.values()) + sum(right.values()))


def average(values):
    return statistics.mean(values) if values else None


def evaluate(root: Path, output: Path, split: str, encoder=None) -> dict:
    gold_path = root / "evaluation/gold.json"
    frozen = json.loads((root / "evaluation/frozen.json").read_text(encoding="utf-8"))
    if digest(gold_path.read_bytes()) != frozen["gold_sha256"]:
        raise ValueError("frozen gold hash mismatch")
    all_cases = json.loads(gold_path.read_text(encoding="utf-8"))
    if set(frozen["development_documents"]) & set(frozen["heldout_documents"]):
        raise ValueError("source-group leakage")
    if len({c["id"] for c in all_cases}) != len(all_cases):
        raise ValueError("duplicate case IDs")
    queries = [c["query"].casefold().strip() for c in all_cases if "query" in c]
    if len(queries) != len(set(queries)):
        raise ValueError("duplicate questions")
    cases = [c for c in all_cases if c["split"] == split]
    results, summaries = {}, {}
    with tempfile.TemporaryDirectory(prefix="evidence-eval-") as directory:
        corpus = Corpus(Path(directory) / "corpus.sqlite")
        corpus.rebuild(fixture_documents())
        retriever = Retriever(corpus, Path(directory) / "vectors", encoder)
        for mode in ["bm25", "dense", "hybrid"]:
            agent = Agent(retriever)
            rows = []
            for case in cases:
                request = dict(case.get("request", {"query": case.get("query")}))
                request.setdefault("retrieval", mode)
                began = time.perf_counter()
                _, state = agent.run(request)
                elapsed = (time.perf_counter() - began) * 1000
                evidence = [Evidence.model_validate(e) for e in state["evidence"]]
                relevant = {
                    (d, s)
                    for d in case["documents"]
                    for s in case["sections"]
                    if s.lower().startswith(d.split("-")[0])
                }
                found = [(e.document_id, e.section) for e in evidence[:5]]
                recall = len(set(found) & relevant) / len(relevant) if relevant else None
                ranks = [i for i, pair in enumerate(found, 1) if pair in relevant]
                mrr = (1 / min(ranks) if ranks else 0.0) if relevant else None
                answer = Answer.model_validate(state["answer"]) if state["answer"] else None
                structural = None
                semantic = None
                if answer and answer.citations:
                    try:
                        validate_answer(answer, evidence, corpus, state["revision"])
                        structural = True
                    except LabError:
                        structural = False
                    # Semantic support is a narrow original-gold oracle, not just ID validity.
                    expected_quotes = set(case.get("evidence_quotes", []))
                    if case["answer"]:
                        expected_quotes.update(case["answer"].splitlines())
                    semantic = all(
                        c.quote in expected_quotes and c.document_id in case["documents"]
                        for c in answer.citations
                    )
                status = "ABSTAIN" if state["status"] == "EMPTY_EVIDENCE" else state["status"]
                em, f1 = None, None
                if case["answer"] is not None:
                    predicted = answer.text if answer else ""
                    em = float(
                        sorted(predicted.splitlines()) == sorted(case["answer"].splitlines())
                    )
                    f1 = word_f1(predicted, case["answer"])
                rows.append(
                    {
                        "case_id": case["id"],
                        "category": case["category"],
                        "status": state["status"],
                        "expected_status": case["status"],
                        "status_correct": status == case["status"],
                        "recall_at_5": recall,
                        "mrr_at_5": mrr,
                        "em": em,
                        "f1": f1,
                        "structural_citation_valid": structural,
                        "gold_semantic_support": semantic,
                        "tools": state["tools"],
                        "steps": state["steps"],
                        "budget_compliant": state["tools"] <= 4 and state["steps"] <= 12,
                        "retrieval_ms": state["retrieval_ms"],
                        "total_ms": elapsed,
                        "retrieved": found,
                        "cited_ids": [c.chunk_id for c in answer.citations] if answer else [],
                    }
                )

            def metric(key, rows=rows):
                values = [row[key] for row in rows if row[key] is not None]
                return {"value": average(values), "n": len(values)}

            unsupported = [r for r in rows if r["category"] == "unsupported"]
            summary = {
                key: metric(key)
                for key in [
                    "recall_at_5",
                    "mrr_at_5",
                    "em",
                    "f1",
                    "structural_citation_valid",
                    "gold_semantic_support",
                    "budget_compliant",
                    "status_correct",
                    "retrieval_ms",
                    "total_ms",
                ]
            }
            summary["correct_abstention"] = {
                "value": average([r["status_correct"] for r in unsupported]),
                "n": len(unsupported),
            }
            summary["target"] = (
                "PASS"
                if (summary["recall_at_5"]["value"] >= 0.8 and summary["mrr_at_5"]["value"] >= 0.6)
                else "FAIL"
            )
            summary["failures"] = [r["case_id"] for r in rows if not r["status_correct"]]
            summary["n"] = len(rows)
            results[mode], summaries[mode] = rows, summary
        code_files = sorted((root / "src/public_evidence_lab").glob("*.py"))
        report = {
            "profile": "original-synthetic-v1",
            "split": split,
            "measured_at": datetime.now(UTC).isoformat(),
            "corpus_revision": corpus.revision,
            "gold_sha256": frozen["gold_sha256"],
            "code_version": __version__,
            "code_sha256": digest(
                canonical([(p.name, digest(p.read_bytes())) for p in code_files])
            ),
            "lock_sha256": digest((root / "uv.lock").read_bytes()),
            "hardware": {
                "os": platform.system(),
                "release": platform.release(),
                "machine": platform.machine(),
                "processor": platform.processor(),
                "python": platform.python_version(),
            },
            "versions": {
                name: importlib.metadata.version(name)
                for name in ["langgraph", "pydantic", "numpy", "fastapi"]
            },
            "settings": {
                "encoder": retriever.encoder.identity,
                "generation": "fixture-extractive",
                "rrf_k": 60,
                "top_k": 5,
                "timeout_seconds": 20,
                "latency": "sequential; first dense query includes cache build; review excluded",
            },
            "not_tested": [
                "real-local-generation",
                "learned-semantic-embeddings",
                "public-benchmarks",
            ],
            "summary": summaries,
            "cases": results,
        }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    lines = [
        f"# Measured evaluation: {split}",
        "",
        "Original synthetic fixture profile, not a public benchmark.",
        "",
        f"Corpus: `{report['corpus_revision']}`",
        "",
        f"Code: `{report['code_sha256']}`",
        "",
        f"Gold: `{report['gold_sha256']}`",
        "",
        f"Measured: {report['measured_at']}",
        "",
        f"Hardware: {canonical(report['hardware'])}",
        "",
        f"Settings: {canonical(report['settings'])}",
        "",
        "| Mode | Recall@5 | MRR@5 | EM | F1 | Abstention | Structural | Gold support "
        "| Retrieval ms | Total ms | Target |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for mode, stats in summaries.items():
        keys = [
            "recall_at_5",
            "mrr_at_5",
            "em",
            "f1",
            "correct_abstention",
            "structural_citation_valid",
            "gold_semantic_support",
            "retrieval_ms",
            "total_ms",
        ]
        cells = [
            f"{stats[k]['value']:.4f} (n={stats[k]['n']})"
            if stats[k]["value"] is not None
            else "N/A"
            for k in keys
        ]
        lines.append("| " + " | ".join([mode] + cells + [stats["target"]]) + " |")
    lines += [
        "",
        "Latency values are measured means, not service guarantees. See paired JSON for samples,",
        "failures, versions, and counters. The support oracle covers only authored exact facts.",
        "Review wait and export are outside graph latency. Structural/safety tests are separate.",
        "",
        "NOT_TESTED: real local generation, learned semantic embeddings, public benchmark scores.",
        "",
        "[Metric definitions and limitations](../docs/evaluation.md)",
        "",
    ]
    output.with_suffix(".md").write_text("\n".join(lines), encoding="utf-8")
    return report
