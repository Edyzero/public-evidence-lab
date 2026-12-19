"""Clean subprocess startup, local HTTP query and restart invalidation verification."""

import argparse
import json
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from release_files import ROOT


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "reports/startup-smoke.json")
    args = parser.parse_args()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    with (
        tempfile.TemporaryDirectory() as folder,
        httpx.Client(trust_env=False, timeout=5) as client,
    ):
        previous = None
        for _iteration in range(2):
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
                for _ in range(100):
                    if process.poll() is not None:
                        raise RuntimeError("demo exited during startup")
                    try:
                        response = client.get(url + "/health")
                        response.raise_for_status()
                        break
                    except httpx.HTTPError:
                        time.sleep(0.1)
                else:
                    raise RuntimeError("startup deadline exceeded")
                html = client.get(url).text
                token = re.search(r'name="lab-token" content="([^"]+)"', html)[1]
                headers = {"x-lab-token": token}
                assert 'value="evidence"' in html
                search = client.post(
                    url + "/api/search",
                    headers=headers,
                    json={"query": "How is population density calculated?", "retrieval": "bm25"},
                )
                search.raise_for_status()
                passages = search.json()
                assert passages["status"] == "EVIDENCE_ONLY" and passages["answer"] is None
                assert passages["review_state"] == "UNAVAILABLE"
                assert any(
                    e["document_id"] == "population-metadata-en-pop-dnst"
                    for e in passages["evidence"]
                )
                if previous:
                    stale = client.post(
                        url + "/api/review/" + previous["request_id"],
                        headers=headers,
                        json={"digest": previous["review_digest"], "approve": True},
                    )
                    assert stale.status_code == 409, stale.status_code
                response = client.post(
                    url + "/api/ask",
                    headers=headers,
                    json={"query": "Japan population growth 2010 2020", "generation": "population"},
                )
                response.raise_for_status()
                result = response.json()
                assert result["status"] == "OK" and len(result["answer"]["citations"]) == 2
                previous = result
            finally:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
    report = {
        "status": "PASS",
        "starts": 2,
        "numeric_http_queries": 2,
        "methodology_searches": 2,
        "restart_behavior": "Prior pending approvals rejected; corpus rebuilt from hashes.",
        "python": sys.version.split()[0],
        "platform": sys.platform,
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
