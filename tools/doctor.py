"""Offline prerequisite checks; optional explicit loopback model connectivity check."""

import argparse
import importlib.metadata
import json
import platform
import shutil
import sqlite3
import tempfile
from pathlib import Path

import httpx
from release_files import ROOT

from public_evidence_lab.local_model import LocalModel
from public_evidence_lab.methodology import analyst_documents


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-config", type=Path)
    parser.add_argument("--probe-model", action="store_true")
    args = parser.parse_args()
    checks = []

    def check(name, operation):
        try:
            details = operation()
            checks.append({"name": name, "status": "PASS", "details": details})
        except Exception as error:
            checks.append({"name": name, "status": "FAIL", "error_type": type(error).__name__})

    def sqlite_fts():
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE VIRTUAL TABLE test USING fts5(text)")
        return sqlite3.sqlite_version

    def writable():
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            Path(folder, "probe").write_text("ok")
        return True

    def model_check():
        model = LocalModel(args.model_config)
        if not args.probe_model:
            return "Configuration verified; connectivity NOT_TESTED"
        response = httpx.get(model.url + "/api/tags", timeout=5, trust_env=False)
        response.raise_for_status()
        assert any(
            m["name"] == model.model
            and m["digest"].removeprefix("sha256:") == model.rights["sha256"]
            for m in response.json()["models"]
        )
        return {"model": model.model, "digest": model.rights["sha256"]}

    check("sqlite_fts5", sqlite_fts)
    check("corpus_hashes_and_licenses", lambda: {"documents": len(analyst_documents(ROOT))})
    check("writable_workspace", writable)
    check(
        "dependencies",
        lambda: {
            p: importlib.metadata.version(p)
            for p in ["fastapi", "langgraph", "numpy", "httpx", "pydantic"]
        },
    )
    if args.model_config:
        check("generation_model", model_check)
    elif args.probe_model:
        parser.error("--probe-model requires --model-config")
    print(
        json.dumps(
            {
                "python": platform.python_version(),
                "os": platform.system(),
                "docker_available": bool(shutil.which("docker")),
                "checks": checks,
            },
            indent=2,
        )
    )
    if any(c["status"] == "FAIL" for c in checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
