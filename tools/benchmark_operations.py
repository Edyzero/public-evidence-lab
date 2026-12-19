"""Measure serialized local service latency, queueing and traced Python allocations."""

import argparse
import json
import platform
import tempfile
import time
import tracemalloc
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evaluate_rag import percentile
from release_files import ROOT

from public_evidence_lab.methodology import analyst_documents
from public_evidence_lab.schemas import Request
from public_evidence_lab.service import Lab


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "reports/operations.json")
    args = parser.parse_args()
    reports = []
    with tempfile.TemporaryDirectory() as folder:
        lab = Lab(Path(folder))
        lab.corpus.rebuild(analyst_documents(ROOT))
        query = Request(query="Japan population growth 2010 2020", generation="population")
        lab.ask(query)
        for workers in [1, 4]:
            tracemalloc.start()
            start = time.perf_counter()
            with ThreadPoolExecutor(max_workers=workers) as pool:
                results = list(pool.map(lambda _: lab.ask(query), range(40)))
            elapsed = time.perf_counter() - start
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            latency = [r["timing"]["total_ms"] for r in results]
            queues = [r["timing"]["queue_ms"] for r in results]
            reports.append(
                {
                    "workers": workers,
                    "requests": len(results),
                    "status_ok": sum(r["status"] == "OK" for r in results),
                    "p50_ms": percentile(latency, 0.5),
                    "p95_ms": percentile(latency, 0.95),
                    "queue_p95_ms": percentile(queues, 0.95),
                    "requests_per_second": len(results) / elapsed,
                    "peak_traced_python_bytes": peak,
                }
            )
    report = {
        "mode": "structured numeric; no inference",
        "platform": platform.platform(),
        "cpu": platform.processor(),
        "runs": reports,
        "limits": "In-process single-user service, serialized lock; not HTTP load or RSS. "
        "Tracing overhead included. LLM timings are in the separate RAG benchmark.",
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
