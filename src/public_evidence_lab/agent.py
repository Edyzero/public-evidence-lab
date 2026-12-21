"""Run a bounded LangGraph workflow and resume from a checkpoint for human review."""

import json
import operator
import time
import uuid
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from .answers import dated_assertion_conflict, extract, validate_answer
from .corpus import canonical, digest
from .schemas import (
    Answer,
    Decision,
    Evidence,
    LabError,
    ReadArgs,
    Request,
    SearchArgs,
)


class State(TypedDict, total=False):
    # Only trace/errors/messages accumulate. All other channels replace previous values.
    query: str
    revision: str
    retrieval: str
    generation: str
    timeout_seconds: float
    started: float
    deadline: float
    steps: int
    tools: int
    retries: dict[str, int]
    reformulations: int
    searches: int
    reads: int
    messages: Annotated[list[dict], operator.add]
    evidence: list[dict]
    proposed_calls: list[dict]
    model_response: dict
    answer: dict | None
    status: str
    terminal: bool
    review_state: str
    review_digest: str
    approval: dict | None
    retrieval_ms: float
    trace: Annotated[list[dict], operator.add]
    errors: Annotated[list[str], operator.add]
    assessment: dict


def review_digest(state: State) -> str:
    return digest(
        canonical(
            {
                "answer": state["answer"],
                "assessment": state.get("assessment", {}),
                "revision": state["revision"],
                "evidence": state["evidence"],
                "retrieval": state["retrieval"],
                "generation": state["generation"],
            }
        )
    )


class Agent:
    """Every run receives a new thread ID; only explicit review can resume that thread."""

    def __init__(self, retriever, model=None, clock=time.perf_counter, max_steps=12, max_tools=4):
        self.retriever = retriever
        self.model = model
        self.clock = clock
        self.max_steps = min(max_steps, 12)
        self.max_tools = min(max_tools, 4)
        self.checkpointer = InMemorySaver()
        self.graph = self.build_graph()

    def guarded(self, name, function):
        def run(state):
            began = self.clock()
            steps = state["steps"] + 1
            if state["steps"] >= self.max_steps:
                return self.failure(state, name, "CIRCUIT_BREAKER", state["steps"])
            if name not in {"review", "completion"} and began >= state["deadline"]:
                return self.failure(state, name, "TIMEOUT", steps)
            counts = dict(state["retries"])
            failure_type = None
            while True:
                try:
                    update = function(state)
                    break
                except (ValidationError, ValueError, ConnectionError) as error:
                    failure_type = type(error).__name__
                    # One retry per failing node; no untrusted exception strings in trace.
                    if counts.get(name, 0) >= 1:
                        update = {
                            "status": "RETRY_EXHAUSTED",
                            "terminal": True,
                            "errors": ["RETRY_EXHAUSTED"],
                        }
                        break
                    counts[name] = 1
                    if self.clock() >= state["deadline"]:
                        update = {"status": "TIMEOUT", "terminal": True, "errors": ["TIMEOUT"]}
                        break
                    del error
                except LabError as error:
                    update = {"status": error.code, "terminal": True, "errors": [error.code]}
                    break
                except TimeoutError:
                    update = {"status": "TIMEOUT", "terminal": True, "errors": ["TIMEOUT"]}
                    break
            if name not in {"review", "completion"} and self.clock() >= state["deadline"]:
                update.update(status="TIMEOUT", terminal=True, errors=["TIMEOUT"])
            update["steps"] = steps
            update["retries"] = counts
            trace = {
                "node": name,
                "status": update.get("status", state["status"]),
                "elapsed_ms": round((self.clock() - began) * 1000, 3),
                "steps": steps,
                "tools": update.get("tools", state["tools"]),
                "retries": sum(counts.values()),
                "cited_ids": [
                    c["chunk_id"] for c in (update.get("answer") or {}).get("citations", [])
                ],
            }
            if name == "tool_execution":
                trace["tool"] = (state.get("proposed_calls") or [{}])[0].get("name")
            if failure_type:
                trace["failure_type"] = failure_type
                trace["model_stage"] = getattr(self.model, "last_stage", "not_available")
            update["trace"] = [trace]
            return update

        return run

    def failure(self, state, node, code, steps):
        return {
            "status": code,
            "terminal": True,
            "steps": steps,
            "errors": [code],
            "trace": [
                {
                    "node": node,
                    "status": code,
                    "elapsed_ms": 0.0,
                    "steps": steps,
                    "tools": state["tools"],
                    "cited_ids": [],
                }
            ],
        }

    def build_graph(self):
        builder = StateGraph(State)
        nodes = {
            "request_validation": self.request_validation,
            "model_request": self.request_and_decide,
            "tool_execution": self.tool_execution,
            "evidence_preparation": self.evidence_preparation,
            "answer_generation": self.generate,
            "output_validation": self.output_validation,
            "review": self.review,
            "completion": lambda state: {"review_state": "APPROVED"},
        }
        for name, method in nodes.items():
            builder.add_node(name, self.guarded(name, method))
        builder.add_edge(START, "request_validation")
        next_nodes = {
            "request_validation": "model_request",
            "evidence_preparation": "answer_generation",
            "answer_generation": "output_validation",
            "output_validation": "review",
            "review": "completion",
        }
        for name, target in next_nodes.items():
            builder.add_conditional_edges(
                name, lambda s, t=target: END if s["terminal"] else t, [END, target]
            )
        builder.add_conditional_edges(
            "model_request", self.after_decision, [END, "tool_execution", "evidence_preparation"]
        )
        builder.add_conditional_edges(
            "tool_execution", self.after_tools, [END, "model_request", "evidence_preparation"]
        )
        builder.add_edge("completion", END)
        return builder.compile(checkpointer=self.checkpointer, interrupt_before=["review"])

    def after_decision(self, state):
        if state["terminal"]:
            return END
        return "tool_execution" if state["proposed_calls"] else "evidence_preparation"

    def after_tools(self, state):
        if state["terminal"]:
            return END
        if state["generation"] in {"fixture", "population"} and state["reads"]:
            return "evidence_preparation"
        return "model_request"

    def request_validation(self, state):
        try:
            Request.model_validate(
                {k: state[k] for k in ["query", "retrieval", "generation", "timeout_seconds"]}
            )
        except ValidationError:
            raise LabError("INVALID_REQUEST") from None
        if state["generation"] == "local-model" and self.model is None:
            raise LabError("MODEL_NOT_AVAILABLE")
        return {"messages": [{"role": "system", "summary": "Request validated; evidence is data."}]}

    def request_and_decide(self, state):
        response = self.model_request(state)
        return {**response, **self.model_decision({**state, **response})}

    def model_request(self, state):
        if hasattr(self.model, "set_context"):
            self.model.set_context(state)
        if state["generation"] in {"fixture", "population"}:
            if not state["searches"]:
                decision = {
                    "action": "tool",
                    "call": {
                        "name": "search_corpus",
                        "arguments": {"query": state["query"], "limit": 5},
                    },
                }
            elif state["evidence"] and not state["reads"]:
                decision = {
                    "action": "tool",
                    "call": {
                        "name": "read_chunk",
                        "arguments": {"chunk_id": state["evidence"][0]["chunk_id"]},
                    },
                }
            else:
                decision = {"action": "answer", "call": None}
        else:
            decision = self.model.request(
                state["query"],
                state["evidence"],
                "decision",
                max(0.01, state["deadline"] - self.clock()),
            )
        return {"model_response": decision}

    def model_decision(self, state):
        # Pure decision parsing. No filesystem, model transport, or retriever access here.
        try:
            decision = Decision.model_validate(state["model_response"])
            if (decision.action == "tool") != (decision.call is not None):
                raise ValueError
            if decision.call:
                args = SearchArgs if decision.call.name == "search_corpus" else ReadArgs
                args.model_validate(decision.call.arguments)
        except (ValidationError, ValueError):
            raise LabError("INVALID_TOOL") from None
        return {
            "proposed_calls": [decision.call.model_dump()] if decision.call else [],
            "messages": [{"role": "assistant", "summary": decision.action}],
        }

    def tool_execution(self, state):
        if state["tools"] >= self.max_tools:
            raise LabError("CIRCUIT_BREAKER")
        call = state["proposed_calls"][0]
        began = self.clock()
        update = {"tools": state["tools"] + 1, "proposed_calls": []}
        if call["name"] == "search_corpus":
            args = SearchArgs.model_validate(call["arguments"])
            if state["searches"] >= 2:
                raise LabError("CIRCUIT_BREAKER")
            if state["searches"] == 0 and args.query != state["query"]:
                raise LabError("INVALID_TOOL")
            if state["generation"] == "population":
                from .population_query import retrieve_population

                result = retrieve_population(self.retriever.corpus, args.query, state["revision"])
            else:
                result = self.retriever.search(
                    args.query, state["retrieval"], state["revision"], args.limit
                )
            update.update(
                evidence=[e.model_dump() for e in result],
                searches=state["searches"] + 1,
                reformulations=state["searches"],
                retrieval_ms=state["retrieval_ms"] + (self.clock() - began) * 1000,
            )
        elif call["name"] == "read_chunk":
            args = ReadArgs.model_validate(call["arguments"])
            if args.chunk_id not in {e["chunk_id"] for e in state["evidence"]}:
                raise LabError("INVALID_TOOL")
            prior = next(e for e in state["evidence"] if e["chunk_id"] == args.chunk_id)
            result = self.retriever.corpus.read(args.chunk_id, state["revision"], prior["score"])
            update.update(
                reads=state["reads"] + 1,
                evidence=[
                    result.model_dump() if e["chunk_id"] == args.chunk_id else e
                    for e in state["evidence"]
                ],
            )
        else:
            raise LabError("INVALID_TOOL")
        return update

    def evidence_preparation(self, state):
        evidence = [Evidence.model_validate(e) for e in state["evidence"]]
        if not evidence and state["generation"] != "population":
            raise LabError("EMPTY_EVIDENCE")
        return {"evidence": [e.model_dump() for e in evidence[:5]]}

    def generate(self, state):
        if state["generation"] == "local-model":
            conflict = dated_assertion_conflict(
                state["query"], [Evidence.model_validate(e) for e in state["evidence"]]
            )
            if conflict:
                return {"answer": conflict.model_dump(), "status": "CONFLICT"}
        if state["generation"] == "population":
            from .population_query import answer_population

            answer = answer_population(
                state["query"], [Evidence.model_validate(e) for e in state["evidence"]]
            )
        elif state["generation"] == "fixture":
            answer = extract(
                state["query"], [Evidence.model_validate(e) for e in state["evidence"]]
            )
        else:
            raw = self.model.request(
                state["query"],
                state["evidence"],
                "answer",
                max(0.01, state["deadline"] - self.clock()),
            )
            answer = Answer.model_validate(raw)
            if answer.kind != "local-model" or answer.support != "HUMAN_REVIEW_REQUIRED":
                raise ValueError("wrong answer provenance")
        return {
            "answer": answer.model_dump(),
            "status": answer.status,
            "assessment": getattr(self.model, "last_assessment", {})
            if state["generation"] == "local-model"
            else {},
        }

    def output_validation(self, state):
        if state["steps"] + 3 > self.max_steps:
            raise LabError("CIRCUIT_BREAKER")
        answer = Answer.model_validate(state["answer"])
        validate_answer(
            answer,
            [Evidence.model_validate(e) for e in state["evidence"]],
            self.retriever.corpus,
            state["revision"],
        )
        return {"review_state": "PENDING", "review_digest": review_digest(state)}

    def review(self, state):
        approval = state.get("approval") or {}
        if not approval.get("approve") or approval.get("digest") != review_digest(state):
            raise LabError("REJECTED")
        validate_answer(
            Answer.model_validate(state["answer"]),
            [Evidence.model_validate(e) for e in state["evidence"]],
            self.retriever.corpus,
            state["revision"],
        )
        return {"review_state": "APPROVED"}

    def run(self, request: Request | dict) -> tuple[str, State]:
        raw = request.model_dump() if isinstance(request, Request) else request
        started = self.clock()
        state = State(
            query=raw.get("query", ""),
            retrieval=raw.get("retrieval", "bm25"),
            generation=raw.get("generation", "fixture"),
            timeout_seconds=raw.get("timeout_seconds", 20.0),
            revision=self.retriever.corpus.revision,
            started=started,
            deadline=started + 120,
            steps=0,
            tools=0,
            retries={},
            reformulations=0,
            searches=0,
            reads=0,
            messages=[],
            evidence=[],
            proposed_calls=[],
            model_response={},
            answer=None,
            status="OK",
            terminal=False,
            review_state="NOT_READY",
            review_digest="",
            approval=None,
            retrieval_ms=0.0,
            trace=[],
            errors=[],
        )
        try:
            parsed = Request.model_validate(raw)
            state["deadline"] = started + parsed.timeout_seconds
        except ValidationError:
            state.update(status="INVALID_REQUEST", terminal=True, errors=["INVALID_REQUEST"])
            return str(uuid.uuid4()), state
        thread = str(uuid.uuid4())
        config = {"configurable": {"thread_id": thread}, "recursion_limit": 30}
        output = self.graph.invoke(state, config)
        # Ensure only JSON primitives leave the orchestration layer.
        return thread, json.loads(json.dumps(output))

    def resume(self, thread: str, approval: dict) -> State:
        config = {"configurable": {"thread_id": thread}, "recursion_limit": 30}
        snapshot = self.graph.get_state(config)
        if snapshot.next != ("review",):
            raise LabError("REJECTED")
        self.graph.update_state(config, {"approval": approval})
        return self.graph.invoke(None, config)
