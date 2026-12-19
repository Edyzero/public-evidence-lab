"""Validate repository-local links, compile Python examples, execute selected fixture examples."""

import ast
import json
import re
import tempfile
from urllib.parse import unquote

from release_files import ROOT, release_files

from public_evidence_lab.schemas import Request
from public_evidence_lab.service import Lab


def main():
    failures, links, snippets = [], 0, 0
    for path in release_files():
        if path.suffix != ".md":
            continue
        text = path.read_text(encoding="utf-8")
        for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            destination = (path.parent / unquote(target.split("#")[0])).resolve()
            if not destination.is_relative_to(ROOT) or not destination.exists():
                failures.append(f"{path.relative_to(ROOT)}: broken local link {target}")
            links += 1
        for code in re.findall(r"```python\n(.*?)```", text, re.DOTALL):
            ast.parse(code)
            snippets += 1
    with tempfile.TemporaryDirectory(prefix="lab-docs-") as directory:
        from pathlib import Path

        lab = Lab(Path(directory))
        examples = [
            ("What is beacon batch limit?", "OK"),
            ("What is opal retry limit?", "CONFLICT"),
            ("What is harbor batch limit and iris cache capacity?", "OK"),
        ]
        for query, expected in examples:
            if lab.ask(Request(query=query))["status"] != expected:
                failures.append("documented fixture query failed")
    report = {
        "status": "FAIL" if failures else "PASS",
        "local_links": links,
        "python_examples_compiled": snippets,
        "fixture_examples_executed": len(examples),
        "remote_links": "not fetched by this offline check",
        "failures": failures,
    }
    (ROOT / "reports/docs-validation.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
