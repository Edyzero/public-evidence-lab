"""Explicit release allowlist; never scan neighboring repositories or runtime directories."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRECTORIES = {
    "src",
    "tests",
    "tools",
    "docs",
    "config",
    "evaluation",
    "reports",
    "third_party",
    ".github",
}
FILES = {
    "Dockerfile",
    ".gitattributes",
    ".dockerignore",
    "README.md",
    "SECURITY.md",
    "CONTRIBUTING.md",
    "LICENSE",
    "LICENSE-FIXTURES",
    "THIRD_PARTY_NOTICES.md",
    "pyproject.toml",
    "uv.lock",
    ".gitignore",
    ".python-version",
}


def release_files():
    for name in sorted(FILES):
        path = ROOT / name
        if path.is_file():
            yield path
    for name in sorted(DIRECTORIES):
        for path in sorted((ROOT / name).rglob("*")):
            if (
                path.is_file()
                and "__pycache__" not in path.parts
                and path.suffix not in {".pyc", ".tmp"}
                and not path.is_symlink()
            ):
                yield path
