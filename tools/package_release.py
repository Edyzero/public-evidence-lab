"""Build a source-only ZIP from explicit generated deliverables; no git mutation."""

import hashlib
import json
import zipfile

from release_files import ROOT, release_files


def main():
    output = ROOT / "dist/public-evidence-lab-source.zip"
    output.parent.mkdir(exist_ok=True)
    files = list(release_files())
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, "public-evidence-lab/" + path.relative_to(ROOT).as_posix())
    result = {
        "artifact": output.relative_to(ROOT).as_posix(),
        "files": len(files),
        "bytes": output.stat().st_size,
        "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
    }
    output.with_suffix(".json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
