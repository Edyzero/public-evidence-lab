"""Heuristic public-release scan of explicitly generated deliverables only."""

import json
import re

from release_files import ROOT, release_files


def main():
    files, findings = list(release_files()), []
    patterns = {
        "private_key": r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
        "service_token": r"(?:sk-[A-Za-z0-9]{24,}|gh[pousr]_[A-Za-z0-9]{30,})",
        "home_path": r"(?:[A-Z]:[\\/]+Users[\\/]+[^\s<]+|/" + r"home/[^\s<]+)",
        "credential_assignment": r"(?i)(?:api_key|password)\s*=\s*['\"][A-Za-z0-9/+]{16,}['\"]",
    }
    for path in files:
        if path.suffix in {".sqlite", ".npz", ".npy", ".pem", ".key"}:
            findings.append(
                {"file": path.relative_to(ROOT).as_posix(), "reason": "runtime artifact"}
            )
        text = path.read_text(encoding="utf-8", errors="replace")
        for name, pattern in patterns.items():
            # Public URLs may legitimately contain /home/ (e.g. UN statistical offices).
            # Only filesystem-path detection ignores URL spans; secret scans still see them.
            scanned = re.sub(r"https?://[^\s<>\"']+", "", text) if name == "home_path" else text
            if re.search(pattern, scanned):
                findings.append({"file": path.relative_to(ROOT).as_posix(), "reason": name})
    result = {
        "status": "FAIL" if findings else "PASS",
        "files_scanned": len(files),
        "scope": "explicit generated project release allowlist only",
        "limits": "Heuristics cannot certify absence of secrets, private concepts, "
        "vulnerabilities or legal issues.",
        "findings": findings,
    }
    (ROOT / "reports/hygiene.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2))
    if findings:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
