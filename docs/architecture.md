# Architecture and graph contract

[Documentation index](index.md) · [Operations](operations.md) · [Security](../SECURITY.md)
`corpus.py` normalizes original or approved documents, deduplicates content, creates bounded
chunks and updates SQLite. `retrieval.py` implements BM25, cosine search, safe vector caching,
and reciprocal rank fusion. `answers.py` handles conservative extraction and citation checks.
`agent.py` owns the actual LangGraph builder and typed state. `local_model.py` contains the
only runtime model transport. `service.py` owns sessions, review and local exports;
`web.py` and `static/` provide FastAPI and a small same-origin UI. `acquisition.py` is an
explicit setup-only downloader. Only evaluation tools read gold labels.

```mermaid
flowchart LR
  F[Original fixtures] --> N[Normalize and chunk]
  P[Approved public manifest] --> A[Opt-in acquisition]
  A --> N
  N --> S[Atomic SQLite snapshot]
  S --> R[BM25 / cosine / rank fusion]
  R --> G[Bounded graph]
  G --> V[Schema and citation checks]
  V --> H[Exact-content human review]
  H --> E[Local JSON and Markdown]
```


## A. Shared state

`State` is a `TypedDict`. Replacement fields are query, revision, retrieval/generation modes,
timeout/deadline/start time, evidence, proposed tool calls, raw structured model response,
answer/citations, result status, terminal flag, review state/digest/approval, step/tool counts,
per-node retry counters, searches, reads, reformulations, and retrieval milliseconds.
Only `messages`, `errors`, and `trace` use append reducers. Messages contain concise decisions,
not hidden reasoning. New requests get fresh UUID threads and explicitly empty evidence,
counters, messages and approval; a thread ID cannot be supplied through the query API.

## B. Node contracts

| Node | Input → output | Single responsibility |
|---|---|---|
| request_validation | Request fields → validated state or terminal status | Validate request and backend availability |
| model_request | Query + bounded evidence → structured proposal | Fixture proposal or loopback model I/O |
| model_decision | Proposal → validated proposed call or answer choice | Pure schema/argument validation; no I/O |
| tool_execution | Valid call + revision → evidence and counters | Execute the real retriever or reader |
| evidence_preparation | Tool evidence → at most five typed chunks | Bound and validate evidence |
| answer_generation | Query + evidence → typed answer | Extract facts or request local generation |
| output_validation | Answer + evidence + revision → pending-review digest | Check citations against this request and live corpus |
| review | Explicit approval + exact digest → approved/rejected | Verify user decision and revalidate current evidence |
| completion | Approved state → completed approved state | Finish the reviewed workflow |
Decision parsing remains a pure method called within the guarded model_request node.
Output validation reserves two steps for review and completion before exposing PENDING.
All nodes are wrapped by counter/deadline/error guards. A retry remains within its guarded
node, records its counter, and cannot create an unbounded graph loop.

## C. Exact transitions and limits

This diagram matches `build_graph`; the static checkpoint interrupt occurs immediately
before `review`. Any terminal result from a guarded node takes its conditional edge to END.

```mermaid
flowchart TD
  START --> request_validation
  request_validation -->|valid| model_request
  request_validation -->|terminal| END
  model_request -->|terminal| END
  model_request -->|call| tool_execution
  model_request -->|answer| evidence_preparation
  tool_execution -->|continue| model_request
  tool_execution -->|fixture read completed| evidence_preparation
  tool_execution -->|terminal| END
  evidence_preparation -->|bounded evidence| answer_generation
  evidence_preparation -->|terminal| END
  answer_generation -->|answer| output_validation
  answer_generation -->|terminal| END
  output_validation -->|checkpoint pause before review| review
  output_validation -->|terminal| END
  review -->|approved| completion
  review -->|terminal| END
  completion --> END
```

The fixture path performs a real search and a real read of the top retrieved chunk. It reaches
review at 8 executed steps and completion at 10. The real local model selects structured calls
via Ollama; it can finish sooner, reformulate once, or exhaust the graph budget. Four tool calls
is a maximum, not a promise that every sequence fits the independent 12-step ceiling.
`search_corpus` accepts only a 3–500 character query and integer limit 1–5. Its first query must
match the request; at most one further search is allowed. `read_chunk` accepts a 24-hex-character
ID already in this request's evidence. Search replaces evidence, so old reformulation evidence
does not silently enlarge the citation set. No agent tool can fetch a URL, run a shell, read
files, import code, approve, or export.
The guards cap tools at four and executed steps at twelve, allow one retry per node for
transient connection or response-schema failures, and enforce a configurable 0–120 second
active-computation deadline (default 20). Local HTTP transport has an outer async timeout;
bounded CPU/SQLite operations check the total deadline before and after execution. This is
cooperative for CPU work, not an OS process-kill deadline. Human review wait is deliberately
outside that deadline. Review and completion still count toward the step ceiling.
| Terminal status | Meaning |
|---|---|
| INVALID_REQUEST / INVALID_TOOL | Rejected request, denied tool, bad arguments or unknown read ID |
| MODEL_NOT_AVAILABLE | Missing runtime, checkpoint, optional dependency or verified model ledger |
| LICENSE_UNVERIFIED | Public acquisition unavailable or hash/rights validation failed |
| EMPTY_EVIDENCE / ABSTAIN | No evidence / retrieved evidence does not support the requested facts |
| CONFLICT | Multiple documented values; answer remains flagged for review |
| INVALID_OUTPUT / STALE_CITATION | Forged, out-of-scope, incorrect-offset or outdated citation |
| TIMEOUT / CIRCUIT_BREAKER / RETRY_EXHAUSTED | Visible deadline, step/tool, or retry limit outcome |
| REJECTED / ERROR | Review denied/invalid or local cache failure |

## D. Governance and observations

The UI/API trace includes node, status, executed tool name, cited IDs, measured elapsed time,
step/tool/retry counters and sanitized error codes. It omits raw query, document text, secrets
and private reasoning. The response intentionally contains evidence for inspection; it is not
a log. Access logging and inherited hosted tracing are disabled. In-memory checkpoints retain
the request/evidence until process exit or session eviction; they are not sanitized audit logs.

## E–F. Human gate and checkpoints

`InMemorySaver` is passed to `StateGraph.compile`, with `interrupt_before=['review']`.
The service saves the pending result, validates the explicit user-submitted digest, updates
the checkpoint's approval field and calls `graph.invoke(None, config)` to resume. Tests inspect
real checkpoint history and resume this graph. There is no simulated pause and no model approval.
The digest binds answer, citations, evidence, revision and modes. Review and export both
check the current corpus. Changed or deleted documents invalidate old citations and approvals.
Exports use a server-generated UUID directory under the configured state root; each export
creates new files. No arbitrary output path or overwrite operation exists. Approval is a
local user action, not identity attestation or a guarantee of factual accuracy.

## Storage and provenance

SQLite stores normalized documents, chunks, aliases and corpus revision. A single transaction
replaces documents, chunks and FTS rows; exceptions roll back to the previous usable snapshot.
Stable IDs depend on document ID, section, offset and chunk text. The corpus revision hashes
sorted normalized documents and metadata; document hashes cover normalized text. NFC, LF line
endings, trailing-space removal and final LF define the character-coordinate system. Offsets
are Python Unicode character offsets, not raw byte or browser UTF-16 offsets.
Chunks have no overlap and at most 650 characters. Exact duplicate document text is indexed
once with deterministic aliases. Retrieval ties use chunk IDs. Dense archives use NumPy NPZ,
`allow_pickle=False`, revision/ID validation and atomic publication. Their filenames bind corpus
revision and encoder identity. No vector database service is required.
Fixture extraction matches explicit key:value fact keys, demands coverage of query terms,
quotes the exact matching lines, and flags distinct values for one key. This deliberately
narrow grammar is not a general semantic QA system. Public prose needs human inspection or
the separately configured local-model profile. Structural citation validity alone cannot prove
that a local-model paraphrase follows from its quotations.

## Public evidence-search path

`tools/public_demo.py` verifies the bundled manifest hashes before rebuilding a separate
public index. `/api/search` uses the same bounded retriever under the service lock and
returns up to five revision-bound evidence objects. It bypasses generation and the agent
graph deliberately, creates no review session, and cannot export an approved answer.
The existing `/api/ask` graph still implements fixture and optional local-model generation.
Population numeric mode resolves typed intents and retrieves exact operands through parameterized
SQLite queries inside search_corpus; the tool allowlist remains search_corpus/read_chunk.
It computes arithmetic only from those retrieved records. It reports structured retrieval,
independently of the document retriever choice. Model mode receives bounded prior action names
and remaining-work context. Generation selects schema-constrained short citation IDs. The backend resolves each ID
to exact retrieved text, offsets, and revision; unknown IDs are rejected.

## Population profile and draft review

The [population demo](../tools/population_demo.py) verifies a snapshot of 225 observations,
two explanatory notes and three methodology documents. Search-only mode calls `/api/search`
and leaves approval disabled. Recognized numeric requests to `/api/ask` run through the
structured path even if the client selected local generation. Both selected and actual
generation modes appear in the response.

1. The decision node accepts bounded tool calls and a small set of retrieved passages.
2. For methodology questions, the adapter identifies requested facts and candidate evidence.
   A simple question permits one fact. A lexical heuristic permits up to five for comparisons
   and multi-part questions. This can miss implicit requests.
3. The adapter requests one statement per fact, each citing a candidate source ID.
4. The same model evaluates each statement with its own passage and estimates coverage.
   Missing evidence or negative judgments trigger abstention. This check is fallible.
5. The server binds each statement to the full retrieved text and normalized offsets.
   An exact quote flag requires literal inclusion. Other statements carry a model-assessed label.
6. Approval binds the answer, assessment, evidence, modes and corpus revision to a digest.
   Exports revalidate the current sources. A restart discards pending sessions.

A narrow conflict rule surfaces incompatible, equally applicable dated values in controlled
examples. The system has no general contradiction detector. The [failure analysis](../reports/release-evaluation.md)
includes an example where the model's self-review accepted the wrong quantity.
