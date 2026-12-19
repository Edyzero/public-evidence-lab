"""Run actual release checks and retain sanitized, machine-readable outcomes."""

import json
import os
import platform
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path

from release_files import ROOT


def sanitize(text):
    text = text.replace(str(ROOT), "<project>").replace(ROOT.as_posix(), "<project>")
    return text.replace(str(Path.home()), "<home>").replace(Path.home().as_posix(), "<home>")


def sanitize_junit():
    path = ROOT / "reports/tests.xml"
    if not path.exists():
        return None
    tree = ET.parse(path)
    for element in tree.iter():
        if "hostname" in element.attrib:
            element.attrib["hostname"] = "REDACTED_LOCAL_HOST"
        for key, value in element.attrib.items():
            element.attrib[key] = sanitize(value)
        if element.text:
            element.text = sanitize(element.text)
    tree.write(path, encoding="utf-8", xml_declaration=True)
    suite = tree.getroot().find("testsuite")
    return {k: suite.attrib[k] for k in ["tests", "failures", "errors", "skipped", "time"]}


def main():
    report_dir = ROOT / "reports"
    report_dir.mkdir(exist_ok=True)
    (report_dir / "validation.json").write_text('{"status": "RUNNING"}\n', encoding="utf-8")
    md = report_dir / "validation.md"
    md.write_text(
        "# Delivery checks\n\nChecks running; see final machine-readable result.\n",
        encoding="utf-8",
    )
    uv = shutil.which("uv") or str(ROOT / ".bootstrap/Scripts/uv.exe")
    env = dict(
        os.environ,
        UV_CACHE_DIR=str(ROOT / ".uv-cache"),
        UV_PYTHON_INSTALL_DIR=str(ROOT / ".python"),
    )
    commands = [
        ("lint", [sys.executable, "-m", "ruff", "check", "."]),
        ("offline_tests", [sys.executable, "-m", "pytest", "-q", "--junitxml=reports/tests.xml"]),
        ("package_build", [uv, "build", "--offline"]),
        ("docs", [sys.executable, "tools/validate_docs.py"]),
        ("hygiene", [sys.executable, "tools/hygiene.py"]),
    ]
    checks, tests = [], None
    for name, command in commands:
        began = time.perf_counter()
        result = subprocess.run(
            command,
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
        record = {
            "name": name,
            "command": [sanitize(c) for c in command],
            "exit_code": result.returncode,
            "elapsed_seconds": time.perf_counter() - began,
            "status": "PASS" if result.returncode == 0 else "FAIL",
            "output": sanitize(result.stdout + result.stderr),
        }
        checks.append(record)
        print(name + ": " + record["status"], flush=True)
        if name == "offline_tests":
            tests = sanitize_junit()
    report = {
        "status": "PASS" if all(c["exit_code"] == 0 for c in checks) else "FAIL",
        "measured_at": datetime.now(UTC).isoformat(),
        "os": platform.system(),
        "python": platform.python_version(),
        "tests": tests,
        "checks": checks,
        "not_tested": [
            "Hosted GitHub CI execution (Linux container results recorded separately)",
            "broad local-model quality benchmark (development smoke tests are separate)",
            "semantic generalization beyond the small frozen comparison",
            "public QA benchmarks",
        ],
        "sanitization": "Local root paths and JUnit hostname redacted; counts/timings unchanged.",
    }
    (report_dir / "validation.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# Actual delivery checks",
        "",
        f"Overall: **{report['status']}**",
        "",
        f"Platform: {report['os']}; Python {report['python']}; {report['measured_at']}",
        "",
        f"Pytest counters: `{json.dumps(tests, sort_keys=True)}`",
        "",
        "| Check | Outcome | Seconds |",
        "|---|---|---:|",
    ]
    lines += [f"| {c['name']} | {c['status']} | {c['elapsed_seconds']:.3f} |" for c in checks]
    lines += [
        "",
        "[Machine-readable commands and actual output](validation.json)",
        "",
        "NOT_TESTED here: hosted GitHub CI and broad model-quality generalization.",
        "Local model and learned-encoder results are recorded separately;",
        "the offline suite skips inference.",
        "",
        "Offline tests prohibit application socket connections. Windows asyncio's internal",
        "stdlib socket-pair creation is the sole fixture exception. The test run required",
        "an execution environment allowing that loopback primitive.",
        "",
        "JUnit local paths and hostname are redacted; test counts and timings are unchanged.",
        "Hygiene scanning covers generated release files only and is heuristic, not a secrecy,",
        "security, licensing, or production-readiness certification.",
        "",
        "[Documentation index](../docs/index.md)",
        "",
    ]
    md.write_text("\n".join(lines), encoding="utf-8")
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
