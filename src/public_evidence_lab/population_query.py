"""Bounded population intent parsing, exact record retrieval, and cited arithmetic."""

import re
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from .schemas import Answer, Citation, LabError

ALIASES = {
    "india": "ind",
    "china": "chn",
    "usa": "usa",
    "us": "usa",
    "united states": "usa",
    "united states of america": "usa",
    "indonesia": "idn",
    "pakistan": "pak",
    "nigeria": "nga",
    "brazil": "bra",
    "japan": "jpn",
    "world": "wld",
    "global": "wld",
}


class PopulationIntent(BaseModel):
    operation: Literal["lookup", "growth", "difference"]
    countries: list[str]
    years: list[int]


def numerical_request(query: str) -> bool:
    """Conservative request-shape routing; explanatory requests stay in document RAG."""
    text = query.lower().strip()
    if re.match(
        r"(?:explain|why|define|describe|what does|how is|how are|how do|how does)\b", text
    ):
        return False
    if re.search(r"\b(definition|methodology|formula|meaning)\b", text):
        return False
    if text.startswith("compare ") and not re.search(r"\b\d{4}\b", text):
        # Comparing concepts requires reading definitions, even with no year.
        if re.search(r"\b(rate|percentage|density|annual|exponential)\b", text):
            return False
    if parse_population(query) is not None:
        return True
    quantity = bool(re.search(r"\b(population|density|people|inhabitants)\b", text))
    return quantity and bool(
        re.search(r"\b\d{4}\b", text)
        or re.match(r"(?:calculate|compute|how many|how much|compare)\b", text)
    )


def parse_population(query: str) -> PopulationIntent | None:
    text = query.lower().replace("u.s.a.", "usa").replace("u.s.", "us")
    if re.search(
        r"\b(why|cause\w*|forecast\w*|predict\w*|annual|largest|smallest|rank\w*)\b", text
    ):
        return None
    countries = []
    for alias in sorted(ALIASES, key=len, reverse=True):
        pattern = r"\b" + re.escape(alias) + r"\b"
        match = re.search(pattern, text)
        if match:
            countries.append((match.start(), ALIASES[alias]))
            text = re.sub(pattern, " " * len(alias), text)
    codes = list(dict.fromkeys(code for _, code in sorted(countries)))
    years = [int(y) for y in re.findall(r"\b\d{4}\b", text)]
    text = re.sub(r"\b\d{4}\b", "", text)
    allowed = set(
        "what was were is the population of in how many people lived live there "
        "did much grow growth change changed between from to and compare versus vs "
        "difference minus total for at by percentage percent increase increased "
        "decrease decreased size than bigger smaller more fewer had has with".split()
    )
    allowed.update(
        "give show provide exact number residents inhabitants estimate estimated".split()
    )
    if set(re.findall(r"[a-z]+", text)) - allowed or not codes or not years:
        return None
    if len(years) == 1 and re.search(r"\b(grow|growth|change|changed|increase|decrease)\b", text):
        return None
    if len(codes) == 1 and re.search(r"\b(compare|versus|vs|difference|minus)\b", text):
        return None
    if len(codes) == 1 and len(years) == 1:
        op = "lookup"
    elif len(codes) == 1 and len(years) == 2 and years[0] < years[1]:
        op = "growth"
    elif len(codes) == 2 and len(years) == 1:
        op = "difference"
    else:
        return None
    return PopulationIntent(operation=op, countries=codes, years=years)


def retrieve_population(corpus, query, revision):
    intent = parse_population(query)
    if intent is None:
        return []
    ids = [f"population-{c}-{y}" for c in intent.countries for y in intent.years]
    # Exact parameterized SQLite selection; no query-generated SQL or full-corpus scan.
    found = []
    with corpus.connect() as db:
        for doc_id in ids:
            rows = db.execute(
                "SELECT id FROM chunks WHERE json_extract(payload, '$.document_id')=?", (doc_id,)
            ).fetchall()
            if len(rows) != 1:
                return []
            found.append(corpus.read(rows[0][0], revision))
    return found


def answer_population(query, evidence):
    intent = parse_population(query)
    if intent is None or not evidence:
        return Answer(
            text="Insufficient evidence or unsupported population operation.",
            status="ABSTAIN",
            citations=[],
            kind="extractive",
            support="EXTRACTIVE_ONLY",
        )
    expected = [f"population-{c}-{y}" for c in intent.countries for y in intent.years]
    by_id = {e.document_id: e for e in evidence}
    if any(i not in by_id for i in expected):
        return answer_population(query, [])
    citations, values = [], []
    for identifier in expected:
        item = by_id[identifier]
        match = re.search(r": ([\d,]+) people", item.text)
        if not match:
            raise LabError("INVALID_OUTPUT")
        values.append(int(match[1].replace(",", "")))
        citations.append(
            Citation(
                chunk_id=item.chunk_id,
                document_id=item.document_id,
                section=item.section,
                start=item.start,
                end=item.end,
                quote=item.text,
                revision=item.revision,
            )
        )
    if intent.operation == "lookup":
        text = citations[0].quote
    elif intent.operation == "growth":
        before, after = values
        change = after - before
        percent = Decimal(change) * 100 / Decimal(before)
        text = (
            f"Population change {intent.years[0]}â€“{intent.years[1]}: {change:+,} people; "
            f"{percent:+.2f}% total change (not annual growth). "
            f"Derived: ({after:,} - {before:,}) / {before:,} Ã— 100."
        )
    else:
        left, right = values
        text = (
            f"{intent.countries[0].upper()} minus {intent.countries[1].upper()}, "
            f"{intent.years[0]}: {left - right:+,} people. Derived: {left:,} - {right:,}."
        )
    return Answer(
        text=text, status="OK", citations=citations, kind="extractive", support="EXTRACTIVE_ONLY"
    )
