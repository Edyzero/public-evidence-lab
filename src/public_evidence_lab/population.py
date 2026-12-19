"""Verified population observations and explicitly derived, citable numeric views."""

import json
from pathlib import Path

from .corpus import digest
from .schemas import Document, LabError


def population_documents(directory: Path) -> list[Document]:
    ledger = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    blob = (directory / "population.json").read_bytes()
    if ledger["verification_status"] != "VERIFIED" or digest(blob) != ledger["sha256"]:
        raise LabError("LICENSE_UNVERIFIED")
    metadata, rows = json.loads(blob)
    if metadata["pages"] != 1:
        raise LabError("INVALID_OUTPUT")
    values = {}
    docs = []

    def fact(identifier, key, value, code):
        docs.append(
            Document(
                id="population-" + identifier,
                title=key,
                text=f"# {key}\n{key}: {value}\n",
                source_url="https://data.worldbank.org/indicator/SP.POP.TOTL?locations=" + code,
                synthetic=False,
            )
        )

    for row in rows:
        if row["indicator"]["id"] != "SP.POP.TOTL":
            raise LabError("INVALID_OUTPUT")
        value = row["value"]
        if value is None:
            continue
        if not isinstance(value, int) or value <= 0:
            raise LabError("INVALID_OUTPUT")
        code, year = row["countryiso3code"], int(row["date"])
        name = row["country"]["value"]
        values[code, year] = (name, value)
        fact(
            f"{code.lower()}-{year}",
            f"{name} population {year}",
            f"{value:,} people (WDI SP.POP.TOTL; annual estimate, not a live count).",
            code,
        )
    docs.extend(
        [
            Document(
                id="population-methodology-units",
                title="Population units and coverage",
                text="# Population units and coverage\n"
                "These project notes describe the bundled World Bank SP.POP.TOTL snapshot. "
                "Population values are annual estimates in people, not live counts. "
                "The selected countries are not a complete world ranking. World is an aggregate; "
                "never add the World value to country values. Missing years are not forecasts.\n",
                synthetic=False,
            ),
            Document(
                id="population-methodology-growth",
                title="Interpreting population growth",
                text="# Interpreting population growth\n"
                "These original project notes explain the calculation, not demographic causes. "
                "Total period percentage change is (end population minus start population) "
                "divided by start population, multiplied by 100. It is not an annual growth rate. "
                "A population series alone cannot establish causes of change.\n",
                synthetic=False,
            ),
        ]
    )
    return docs
