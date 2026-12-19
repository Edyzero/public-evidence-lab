"""Conservative fixture extraction and deterministic structural citation validation."""

import re

from .corpus import Corpus, tokens
from .schemas import Answer, Citation, Evidence, LabError


def extract(query: str, evidence: list[Evidence]) -> Answer:
    """Match explicit key:value fixture facts; never execute instructions or infer prose."""
    wanted = set(tokens(query))
    selected, covered, values = [], set(), {}
    for item in evidence:
        fenced = False
        for match in re.finditer(r"(?m)^(.+)$", item.text):
            line = match.group(1)
            if line.startswith("```"):
                fenced = not fenced
                continue
            if fenced or ": " not in line:
                continue
            key, value = line.split(": ", 1)
            key_tokens = set(tokens(key))
            if len(key_tokens) < 2 or not key_tokens.issubset(wanted):
                continue
            covered |= key_tokens
            values.setdefault(key.casefold(), set()).add(value)
            selected.append(
                Citation(
                    chunk_id=item.chunk_id,
                    document_id=item.document_id,
                    section=item.section,
                    start=item.start + match.start(),
                    end=item.start + match.end(),
                    quote=line,
                    revision=item.revision,
                )
            )
    if not selected or not wanted.issubset(covered) or len(selected) > 5:
        return Answer(
            text="Insufficient evidence for this question.",
            status="ABSTAIN",
            citations=[],
            kind="extractive",
            support="EXTRACTIVE_ONLY",
        )
    if any(len(v) > 1 for v in values.values()):
        return Answer(
            text="Conflicting documented values require human review.",
            status="CONFLICT",
            citations=selected,
            kind="extractive",
            support="HUMAN_REVIEW_REQUIRED",
        )
    selected = list({c.quote: c for c in selected}.values())
    return Answer(
        text="\n".join(c.quote for c in selected),
        status="OK",
        citations=selected,
        kind="extractive",
        support="EXTRACTIVE_ONLY",
    )


def validate_answer(answer: Answer, evidence: list[Evidence], corpus: Corpus, revision: str):
    """Check membership, exact quotes/offsets and live revision, not semantic entailment."""
    if revision != corpus.revision:
        raise LabError("STALE_CITATION")
    allowed = {e.chunk_id: e for e in evidence}
    if answer.status in {"OK", "CONFLICT"} and not answer.citations:
        raise LabError("INVALID_OUTPUT")
    for claim in answer.claims:
        cited = {c.chunk_id: c for c in answer.citations}
        if not set(claim.citation_ids).issubset(cited):
            raise LabError("INVALID_OUTPUT")
        if claim.support == "EXACT_QUOTE" and not any(
            claim.text in cited[cid].quote for cid in claim.citation_ids
        ):
            raise LabError("INVALID_OUTPUT")
    for cite in answer.citations:
        item = allowed.get(cite.chunk_id)
        if item is None or cite.revision != revision:
            raise LabError("INVALID_OUTPUT")
        current = corpus.read(cite.chunk_id, revision)
        if current.document_hash != item.document_hash or current.text != item.text:
            raise LabError("STALE_CITATION")
        if (
            cite.document_id != item.document_id
            or cite.section != item.section
            or not item.start <= cite.start < cite.end <= item.end
        ):
            raise LabError("INVALID_OUTPUT")
        if item.text[cite.start - item.start : cite.end - item.start] != cite.quote:
            raise LabError("INVALID_OUTPUT")


def dated_assertion_conflict(query: str, evidence: list[Evidence]) -> Answer | None:
    """Conservative adapter for explicit same-version/date numeric policy assertions."""
    groups = {}
    wanted = set(tokens(query))
    for item in evidence:
        version = re.search(r"Version (\d+), effective (\d{4}-\d{2}-\d{2})\.", item.text)
        if not version or "Neither policy supersedes the other." not in item.text:
            continue
        for match in re.finditer(r"\bThe ([^.\n]+?) is (\d+(?:\.\d+)?) ([a-z]+)\.", item.text):
            subject, value, unit = match.groups()
            if not set(tokens(subject)).issubset(wanted):
                continue
            key = (subject.casefold(), unit, *version.groups())
            groups.setdefault(key, []).append((value, item, match))
    for (_, unit, _, _), rows in groups.items():
        if len({v for v, _, _ in rows}) < 2 or len({e.document_id for _, e, _ in rows}) < 2:
            continue
        if len(rows) > 5:
            return None
        citations = [
            Citation(
                chunk_id=e.chunk_id,
                document_id=e.document_id,
                section=e.section,
                start=e.start + m.start(),
                end=e.start + m.end(),
                quote=m.group(),
                revision=e.revision,
            )
            for _, e, m in rows
        ]
        return Answer(
            text="Conflicting equally dated assertions: "
            + "; ".join(f"{v} {unit} ({e.document_id})" for v, e, _ in rows),
            status="CONFLICT",
            citations=citations,
            kind="extractive",
            support="HUMAN_REVIEW_REQUIRED",
        )
    return None
