"""Explicit opt-in acquisition of a pinned Apache-2.0 embedding artifact, never at runtime."""

import argparse
import json
from pathlib import Path

import httpx

from public_evidence_lab.corpus import canonical, digest

ROOT = Path(__file__).resolve().parents[1]
REPO = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
FILES = [
    "1_Pooling/config.json",
    "README.md",
    "config.json",
    "config_sentence_transformers.json",
    "model.safetensors",
    "modules.json",
    "sentence_bert_config.json",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "vocab.txt",
]


def check_artifact(record, name, blob):
    if name != record["path"] or len(blob) != record["bytes"] or digest(blob) != record["sha256"]:
        raise ValueError(f"Downloaded artifact differs from ledger: {name}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--allow-download", action="store_true", required=True)
    parser.parse_args()
    target = ROOT / "models/all-MiniLM-L6-v2"
    target.mkdir(parents=True, exist_ok=True)
    ledger = json.loads((ROOT / "config/minilm-ledger.json").read_bytes())
    if ledger["revision"] != REVISION or ledger["license"] != "Apache-2.0":
        raise ValueError("Embedding revision or license mismatch")
    records = {record["path"]: record for record in ledger["artifacts"]}
    if set(records) != set(FILES):
        raise ValueError("Embedding file list differs from ledger")
    with httpx.Client(trust_env=False, follow_redirects=True, timeout=60) as client:
        metadata = client.get(f"https://huggingface.co/api/models/{REPO}/revision/{REVISION}")
        metadata.raise_for_status()
        if metadata.json()["cardData"]["license"] != "apache-2.0":
            raise ValueError("Unexpected license")
        for name in FILES:
            url = f"https://huggingface.co/{REPO}/resolve/{REVISION}/{name}"
            parts, size = [], 0
            with client.stream("GET", url) as response:
                response.raise_for_status()
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > 100_000_000:
                        raise ValueError("Artifact exceeds approved size")
                    parts.append(chunk)
            blob = b"".join(parts)
            check_artifact(records[name], name, blob)
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(blob)
    paths = sorted(p for p in target.rglob("*") if p.is_file())
    tree_hash = digest(
        canonical([(p.relative_to(target).as_posix(), digest(p.read_bytes())) for p in paths])
    )
    if tree_hash != ledger["sha256"]:
        raise ValueError("Installed model tree differs from ledger")
    print(f"Verified {len(records)} files; tree SHA256 {tree_hash}")


if __name__ == "__main__":
    main()
