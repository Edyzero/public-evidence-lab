"""Record actual installed package metadata and lock artifacts, without machine paths."""

import hashlib
import importlib.metadata as metadata
import json
import tomllib
from datetime import UTC, datetime

from release_files import ROOT


def main():
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    packages = {p["name"].lower().replace("_", "-"): p for p in lock["package"]}
    records = []
    for distribution in sorted(metadata.distributions(), key=lambda d: d.metadata["Name"].lower()):
        name = distribution.metadata["Name"]
        if name == "public-evidence-lab":
            continue
        package = packages.get(name.lower().replace("_", "-"), {})
        license_files = []
        for file in distribution.files or []:
            if file.name.lower().startswith(("license", "copying", "notice")):
                location = distribution.locate_file(file)
                if location.is_file():
                    license_files.append(
                        {
                            "path_in_distribution": str(file).replace("\\", "/"),
                            "sha256": hashlib.sha256(location.read_bytes()).hexdigest(),
                        }
                    )
        expression = distribution.metadata.get("License-Expression")
        legacy = distribution.metadata.get("License", "")
        records.append(
            {
                "name": name,
                "version": distribution.version,
                "publisher_metadata": distribution.metadata.get("Author")
                or distribution.metadata.get("Author-email"),
                "original_project_urls": distribution.metadata.get_all("Project-URL") or [],
                "license_expression": expression
                or (legacy if len(legacy) < 150 else "SEE_LICENSE_FILES"),
                "license_classifiers": [
                    c
                    for c in distribution.metadata.get_all("Classifier", [])
                    if c.startswith("License")
                ],
                "license_files": license_files,
                "metadata_sha256": hashlib.sha256(
                    distribution.read_text("METADATA").encode()
                ).hexdigest(),
                "source_artifact": package.get("sdist"),
                "verification_status": "INSTALLED_METADATA_RECORDED_NOT_FULL_SOURCE_AUDIT",
                "redistribution": "Not vendored. Consult complete upstream distribution "
                "notices before redistribution.",
            }
        )
    report = {
        "recorded_at": datetime.now(UTC).isoformat(),
        "packages": records,
        "optional_semantic_dependencies": "resolved in uv.lock, not installed or audited",
        "note": "Package software licenses do not establish corpus, annotation, "
        "or model-weight rights.",
    }
    (ROOT / "reports/dependencies.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Recorded metadata for {len(records)} installed distributions.")


if __name__ == "__main__":
    main()
