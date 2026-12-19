"""Process-local sessions and explicit human approval of immutable report content."""

import json
import re
import threading
import time
import uuid
from pathlib import Path

from .agent import Agent, review_digest
from .answers import validate_answer
from .corpus import Corpus, fixture_documents
from .retrieval import Retriever
from .schemas import Answer, Evidence, LabError, Request, Review


class Lab:
    def __init__(self, state: Path, model=None, encoder=None):
        self.state = state
        self.corpus = Corpus(state / "corpus.sqlite")
        if self.corpus.revision == "EMPTY":
            self.corpus.rebuild(fixture_documents())
        self.retriever = Retriever(self.corpus, state / "vectors", encoder)
        self.agent = Agent(self.retriever, model)
        self.sessions: dict[str, dict] = {}
        self.lock = threading.RLock()

    def search(self, request: Request) -> dict:
        """Return bounded public evidence without claiming to answer the question."""
        with self.lock:
            revision = self.corpus.revision
            evidence = self.retriever.search(request.query, request.retrieval, revision)
            return {
                "status": "EVIDENCE_ONLY" if evidence else "EMPTY_EVIDENCE",
                "answer": None,
                "evidence": [e.model_dump() for e in evidence],
                "revision": revision,
                "retrieval": request.retrieval,
                "encoder": self.retriever.encoder.identity,
                "generation": "none",
                "review_state": "UNAVAILABLE",
                "trace": [],
            }

    def ask(self, request: Request) -> dict:
        submitted = time.perf_counter()
        with self.lock:
            started = time.perf_counter()
            requested_generation = request.generation
            from .population_query import numerical_request

            with self.corpus.connect() as db:
                population_profile = db.execute(
                    "SELECT 1 FROM docs WHERE id='population-methodology-units'"
                ).fetchone()
            if population_profile and numerical_request(request.query):
                request = request.model_copy(update={"generation": "population"})
            thread, state = self.agent.run(request)
            state["requested_generation"] = requested_generation
            state["timing"] = {
                "queue_ms": (started - submitted) * 1000,
                "execution_ms": (time.perf_counter() - started) * 1000,
                "total_ms": (time.perf_counter() - submitted) * 1000,
            }
            # Bounded process storage. Eviction invalidates outstanding approvals.
            if len(self.sessions) >= 100:
                old = next(iter(self.sessions))
                del self.sessions[old]
                self.agent.checkpointer.delete_thread(old)
            self.sessions[thread] = state
            return self.public(thread, state)

    def public(self, thread, state):
        return {
            "request_id": thread,
            "status": state["status"],
            "answer": state["answer"],
            "evidence": state["evidence"],
            "revision": state["revision"],
            "retrieval": "structured"
            if state["generation"] == "population"
            else state["retrieval"],
            "encoder": "not-used"
            if state["generation"] == "population"
            else self.retriever.encoder.identity,
            "generation": state["generation"],
            "requested_generation": state.get("requested_generation", state["generation"]),
            "review_state": state["review_state"],
            "review_digest": state["review_digest"],
            "trace": state["trace"],
            "retrieval_ms": state["retrieval_ms"],
            "errors": state["errors"],
            "timing": state.get("timing", {}),
            "assessment": state.get("assessment", {}),
        }

    def approve(self, thread: str, review: Review) -> dict:
        with self.lock:
            state = self.sessions.get(thread)
            if state is None or state["review_state"] != "PENDING":
                raise LabError("REJECTED")
            if review.digest != review_digest(state):
                raise LabError("REJECTED")
            result = self.agent.resume(thread, review.model_dump())
            result["timing"] = state.get("timing", {})
            result["requested_generation"] = state.get("requested_generation", state["generation"])
            self.sessions[thread] = result
            if result["terminal"]:
                raise LabError(result["status"])
            return self.public(thread, result)

    def export(self, thread: str) -> dict:
        """Export only approved bytes under a server-chosen UUID directory, without overwrite."""
        with self.lock:
            state = self.sessions.get(thread)
            if (
                state is None
                or state["review_state"] != "APPROVED"
                or state["terminal"]
                or state["approval"]["digest"] != review_digest(state)
            ):
                raise LabError("REJECTED")
            validate_answer(
                Answer.model_validate(state["answer"]),
                [Evidence.model_validate(e) for e in state["evidence"]],
                self.corpus,
                state["revision"],
            )
            root = (self.state / "exports").resolve()
            root.mkdir(parents=True, exist_ok=True)
            target = root / str(uuid.uuid4())
            target.mkdir(exist_ok=False)
            report = self.public(thread, state)
            report["reviewed"] = True
            report["review_note"] = "Explicit user approval; not a factual-accuracy certification."
            text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
            markdown = render_markdown(report)
            (target / "report.json").write_text(text, encoding="utf-8")
            (target / "report.md").write_text(markdown, encoding="utf-8")
            return {"report_id": target.name, "json": text, "markdown": markdown}


def render_markdown(report: dict) -> str:
    """Fence untrusted answer/evidence so embedded HTML remains inert in ordinary viewers."""

    def quote(text):
        fence = "`" * (max([len(s) for s in re.findall(r"`+", text)] + [3]) + 1)
        return fence + "text\n" + text + "\n" + fence

    answer = report["answer"]
    lines = [
        "# Reviewed evidence report",
        "",
        "Educational reference; human reviewed locally.",
        "",
        "Corpus revision: " + report["revision"],
        "",
        "Status: " + report["status"],
        "",
        "Retrieval: " + report["retrieval"] + "; generation: " + report["generation"],
        "",
        quote(answer["text"]),
        "",
        "## Exact citations",
        "",
    ]
    for cite in answer["citations"]:
        lines += [
            quote(
                f"{cite['document_id']} / {cite['section']} "
                f"[{cite['start']}:{cite['end']}]\n{cite['quote']}"
            ),
            "",
        ]
    lines += ["## Source provenance", ""]
    for claim in answer.get("claims", []):
        lines += [
            "### Claim support",
            quote(claim["text"]),
            "Evidence IDs: " + ", ".join(claim["citation_ids"]),
            "Support label: "
            + claim["support"]
            + " (not independent verification of relevance or completeness).",
            "",
        ]
    for item in report["evidence"]:
        if item.get("source_url"):
            lines.append(item["document_id"] + ": " + item["source_url"])
    if any(e["document_id"].startswith("population-") for e in report["evidence"]):
        lines += [
            "",
            "Population estimates in people. Source: World Bank WDI SP.POP.TOTL; "
            "UN Population Division, national statistical offices, Eurostat and UNSD.",
            "CC BY 4.0: https://creativecommons.org/licenses/by/4.0/ ; additional terms: "
            "https://datacatalog.worldbank.org/public-licenses . "
            "Derived arithmetic is labelled; no endorsement.",
            "World Bank indicator metadata is also CC BY 4.0. Original project "
            "methodology notes remain project-authored, not official World Bank guidance.",
        ]
    return "\n".join(lines)
