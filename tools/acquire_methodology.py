"""Explicit, bounded acquisition of three licensed World Bank metadata documents."""

import argparse
import json
from datetime import UTC, datetime

import httpx
from release_files import ROOT

from public_evidence_lab.corpus import digest

CODES = ("SP.POP.TOTL", "SP.POP.GROW", "EN.POP.DNST")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--allow-download", action="store_true", required=True)
    parser.parse_args()
    target = ROOT / "third_party/worldbank-methodology"
    target.mkdir(exist_ok=True)
    entries = []
    with httpx.Client(timeout=30, follow_redirects=False, trust_env=False) as client:
        for code in CODES:
            url = f"https://api.worldbank.org/v2/sources/2/series/{code}/metadata?format=json"
            with client.stream("GET", url) as response:
                response.raise_for_status()
                blob = bytearray()
                for part in response.iter_bytes():
                    blob.extend(part)
                    if len(blob) > 200_000:
                        raise ValueError("metadata exceeds acquisition limit")
            raw = json.loads(blob)
            variable = raw["source"][0]["concept"][0]["variable"][0]
            fields = {x["id"]: x["value"] for x in variable["metatype"]}
            if raw["pages"] != 1 or variable["id"] != code:
                raise ValueError("unexpected metadata response")
            if fields.get("License_Type") != "CC BY-4.0":
                raise ValueError("unverified metadata license")
            filename = code.lower().replace(".", "-") + ".json"
            (target / filename).write_bytes(blob)
            entries.append(
                {
                    "code": code,
                    "file": filename,
                    "sha256": digest(bytes(blob)),
                    "source_url": url,
                    "title": fields["IndicatorName"],
                    "license": "CC-BY-4.0",
                    "license_url": fields["License_URL"],
                    "reference_period": fields.get("Referenceperiod"),
                    "publication_date": None,
                }
            )
    manifest = {
        "retrieved_at": datetime.now(UTC).isoformat(),
        "documents": entries,
        "attribution": "World Bank, World Development Indicators indicator metadata.",
        "changes": "Raw API JSON retained; explanatory fields rendered as headed text "
        "with normalized whitespace.",
        "version": "Content-addressed snapshot; upstream publication dates not supplied.",
    }
    (target / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"documents": len(entries), "status": "VERIFIED"}))


if __name__ == "__main__":
    main()
