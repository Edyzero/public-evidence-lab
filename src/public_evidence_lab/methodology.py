"""Offline, hash-verified explanatory documents alongside the numerical snapshot."""

import json
import re
from pathlib import Path

from .corpus import digest
from .population import population_documents
from .schemas import Document, LabError


def methodology_documents(directory: Path) -> list[Document]:
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    documents = []
    for entry in manifest["documents"]:
        path = (directory / entry["file"]).resolve()
        if not path.is_relative_to(directory.resolve()):
            raise LabError("LICENSE_UNVERIFIED")
        blob = path.read_bytes()
        if entry["license"] != "CC-BY-4.0" or digest(blob) != entry["sha256"]:
            raise LabError("LICENSE_UNVERIFIED")
        variable = json.loads(blob)["source"][0]["concept"][0]["variable"][0]
        fields = {x["id"]: x["value"] for x in variable["metatype"]}
        if fields.get("License_Type") != "CC BY-4.0" or variable["id"] != entry["code"]:
            raise LabError("LICENSE_UNVERIFIED")
        sections = [f"# {entry['title']} ({entry['code']})"]
        for key in (
            "Longdefinition",
            "Statisticalconceptandmethodology",
            "Limitationsandexceptions",
        ):
            value = fields.get(key, "")
            if value.strip():
                value = re.sub(r"\s+", " ", value).strip()
                sections.append(f"## {entry['title']} / {key}\n{value}")
        documents.append(
            Document(
                id="population-metadata-" + entry["code"].lower().replace(".", "-"),
                title=entry["title"],
                text="\n\n".join(sections) + "\n",
                source_url=entry["source_url"],
                synthetic=False,
            )
        )
    return documents


def analyst_documents(root: Path) -> list[Document]:
    return population_documents(root / "third_party/worldbank-population") + methodology_documents(
        root / "third_party/worldbank-methodology"
    )
