"""The only external acquisition path: explicit opt-in, exact URLs, sizes and hashes."""

import json
import re
from pathlib import Path

import httpx

from .corpus import digest
from .schemas import Document, LabError

MANIFEST = Path(__file__).parent / "profiles/python-tutorial.json"
ALLOWED = "https://raw.githubusercontent.com/python/cpython/v3.12.8/"


def manifest() -> dict:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if data["verification_status"] != "VERIFIED":
        raise LabError("LICENSE_UNVERIFIED")
    return data


def acquire_python(state: Path, allow_download: bool) -> dict:
    """Fetch only the approved manifest; never follow redirects or arbitrary corpus links."""
    if not allow_download:
        raise LabError("LICENSE_UNVERIFIED")
    profile = manifest()
    target = state / "downloads/python-3.12.8"
    target.mkdir(parents=True, exist_ok=True)
    staged = []
    with httpx.Client(trust_env=False, follow_redirects=False, timeout=20) as client:
        for entry in profile["artifacts"]:
            if entry["url"] != ALLOWED + entry["path"] or ".." in entry["path"]:
                raise LabError("LICENSE_UNVERIFIED")
            with client.stream("GET", entry["url"]) as response:
                response.raise_for_status()
                parts, size = [], 0
                for part in response.iter_bytes():
                    size += len(part)
                    if size > entry["bytes"]:
                        raise LabError("LICENSE_UNVERIFIED")
                    parts.append(part)
            blob = b"".join(parts)
            if digest(blob) != entry["sha256"]:
                raise LabError("LICENSE_UNVERIFIED")
            staged.append((entry["path"].replace("/", "_"), blob))
    for name, blob in staged:
        destination = target / name
        if destination.exists() and destination.read_bytes() != blob:
            raise LabError("LICENSE_UNVERIFIED")
        destination.write_bytes(blob)
    return {"profile": profile["profile"], "status": "VERIFIED", "files": len(staged)}


def rst_view(text: str) -> str:
    """Convert underlined RST headings for section labels; leave other RST as source text."""
    lines = text.splitlines()
    out = []
    index = 0
    while index < len(lines):
        if (
            index + 1 < len(lines)
            and lines[index].strip()
            and re.fullmatch(r"[=\-~]{3,}", lines[index + 1])
        ):
            out.append("## " + lines[index])
            index += 2
        else:
            out.append(lines[index])
            index += 1
    return "\n".join(out)


def load_python(state: Path) -> list[Document]:
    profile = manifest()
    directory = state / "downloads/python-3.12.8"
    contents = {}
    for entry in profile["artifacts"]:
        try:
            blob = (directory / entry["path"].replace("/", "_")).read_bytes()
        except OSError:
            raise LabError("LICENSE_UNVERIFIED") from None
        if digest(blob) != entry["sha256"]:
            raise LabError("LICENSE_UNVERIFIED")
        contents[entry["path"]] = blob.decode("utf-8")
    return [
        Document(
            id="python-" + Path(path).stem + "-3128",
            title="Python 3.12.8: " + Path(path).stem,
            text=rst_view(text),
            synthetic=False,
            source_url=ALLOWED + path,
        )
        for path, text in contents.items()
        if path.startswith("Doc/tutorial/")
    ]
