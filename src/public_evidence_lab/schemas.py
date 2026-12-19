"""Strict wire contracts shared by the graph, tools, and HTTP API."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

RetrievalMode = Literal["bm25", "dense", "hybrid", "rerank"]
Status = Literal[
    "OK",
    "ABSTAIN",
    "CONFLICT",
    "INVALID_REQUEST",
    "INVALID_TOOL",
    "INVALID_OUTPUT",
    "MODEL_NOT_AVAILABLE",
    "LICENSE_UNVERIFIED",
    "EMPTY_EVIDENCE",
    "TIMEOUT",
    "CIRCUIT_BREAKER",
    "RETRY_EXHAUSTED",
    "STALE_CITATION",
    "REJECTED",
    "ERROR",
]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Request(Strict):
    query: str = Field(min_length=3, max_length=500)
    retrieval: RetrievalMode = "bm25"
    generation: Literal["fixture", "population", "local-model"] = "fixture"
    timeout_seconds: float = Field(default=20.0, gt=0, le=120)

    @field_validator("query")
    @classmethod
    def nonblank(cls, value: str) -> str:
        if not value.strip() or any(ord(c) < 32 for c in value):
            raise ValueError("query must be nonblank printable text")
        return value.strip()


class Document(Strict):
    id: str = Field(pattern=r"^[a-z0-9_-]{1,80}$")
    title: str
    text: str = Field(max_length=200_000)
    source_url: str | None = None
    synthetic: bool = True


class Evidence(Strict):
    chunk_id: str
    document_id: str
    section: str
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    text: str
    document_hash: str
    revision: str
    source_url: str | None
    score: float


class Citation(Strict):
    chunk_id: str
    document_id: str
    section: str
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    quote: str = Field(min_length=1, max_length=700)
    revision: str


class Claim(Strict):
    text: str = Field(min_length=1, max_length=1000)
    citation_ids: list[str] = Field(min_length=1, max_length=5)
    support: Literal["MODEL_ASSESSED", "EXACT_QUOTE"] = "MODEL_ASSESSED"
    fact_ids: list[str] = Field(default_factory=list, max_length=5)


class Answer(Strict):
    text: str = Field(max_length=5000)
    status: Literal["OK", "ABSTAIN", "CONFLICT"]
    citations: list[Citation] = Field(max_length=5)
    kind: Literal["extractive", "local-model"]
    support: Literal["EXTRACTIVE_ONLY", "HUMAN_REVIEW_REQUIRED"]
    claims: list[Claim] = Field(default_factory=list, max_length=8)
    completeness: Literal[
        "NOT_ASSESSED", "MODEL_ASSESSED_COMPLETE", "MODEL_ASSESSED_INCOMPLETE"
    ] = "NOT_ASSESSED"


class SearchArgs(Strict):
    query: str = Field(min_length=3, max_length=500)
    limit: int = Field(default=5, ge=1, le=5)


class ReadArgs(Strict):
    chunk_id: str = Field(pattern=r"^[0-9a-f]{24}$")


class ToolCall(Strict):
    name: Literal["search_corpus", "read_chunk"]
    arguments: dict


class Decision(Strict):
    action: Literal["tool", "answer"]
    call: ToolCall | None = None


class Review(Strict):
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    approve: bool


class LabError(Exception):
    """Carry a safe public error code, never an untrusted exception message."""

    def __init__(self, code: Status):
        self.code = code
        super().__init__(code)
