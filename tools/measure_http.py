"""Bounded localhost HTTP load experiment with temporary state; never approves reports."""

import argparse
import concurrent.futures
import json
import platform
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from release_files import ROOT


def percentile(values, fraction):
    return sorted(values)[max(0, int((len(values) - 1) * fraction))]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--requests", type=int, choices=range(4, 101), default=40)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output exists")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    runs = []
    with tempfile.TemporaryDirectory() as folder:
        process = subprocess.Popen(
            [
                sys.executable,
                str(ROOT / "tools/population_demo.py"),
                "--port",
                str(port),
                "--state-dir",
                folder,
            ],
            cwd=ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            with httpx.Client(trust_env=False, timeout=10) as client:
                for _ in range(100):
                    if process.poll() is not None:
                        raise RuntimeError("server exited")
                    try:
                        client.get(url + "/health").raise_for_status()
                        break
                    except httpx.HTTPError:
                        time.sleep(0.1)
                else:
                    raise RuntimeError("startup deadline exceeded")
                token = re.search(r'name="lab-token" content="([^"]+)"', client.get(url).text)[1]

                def request(_):
                    began = time.perf_counter()
                    response = client.post(
                        url + "/api/ask",
                        headers={"X-Lab-Token": token},
                        json={
                            "query": "Japan population growth 2010 2020",
                            "generation": "population",
                        },
                    )
                    response.raise_for_status()
                    data = response.json()
                    return {
                        "seconds": time.perf_counter() - began,
                        "status": data["status"],
                        "queue_ms": data["timing"]["queue_ms"],
                    }

                request(0)  # Explicit warmup, excluded from measurements.
                for workers in (1, 4):
                    started = time.perf_counter()
                    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
                        samples = list(pool.map(request, range(args.requests)))
                    seconds = time.perf_counter() - started
                    runs.append(
                        {
                            "workers": workers,
                            "requests": len(samples),
                            "ok": sum(s["status"] == "OK" for s in samples),
                            "p50_seconds": percentile([s["seconds"] for s in samples], 0.5),
                            "p95_seconds": percentile([s["seconds"] for s in samples], 0.95),
                            "queue_p95_ms": percentile([s["queue_ms"] for s in samples], 0.95),
                            "requests_per_second": len(samples) / seconds,
                        }
                    )
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
    report = {
        "platform": platform.system(),
        "runs": runs,
        "scope": "numeric HTTP only",
        "limits": "Warm localhost requests; no LLM, cloud, or multi-user isolation claim.",
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
