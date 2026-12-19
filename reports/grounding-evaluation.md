# Grounding upgrade evaluation — 2026-12-01

> Historical report. See the [current results](release-evaluation.md) and [current review format](../docs/independent-validation.md).

This is a local portfolio demonstration, not production validation. Historical artifacts remain

intact. [Final run](grounding-regression-final.json) and [baseline](rag-regression-v5.json)

contain 60 assistant-authored questions, each measured twice. The previously inspected held-out

split is regression data. Repeats are not independent questions.

## Before and after

| Diagnostic | Baseline | Historical candidate |
|---|---:|---:|
| Correct terminal status | 90/120 (75%) | 106/120 (88.3%) |
| Inspected held-out regression | 56/80 (70%) | 72/80 (90%) |
| Unsupported requests accepted | 2/28 | 0/28 |
| Controlled conflicts detected | 0/4 | 4/4 |
| Historical supported-question status success | — | 74/88 |
| Historical false refusals | — | 10/88 |
| Historical execution failures | — | 4/120 |
| Overall p50 / p95 seconds | 1.93 / 2.90 | 2.60 / 5.17 |

These are mixed-system results: recognized numerical requests now bypass generation and use

exact records; controlled versioned conflicts use a deterministic adapter. This is not a pure

LLM improvement experiment. Per-category metrics are retained in the final JSON. Required-document

retrieval coverage fell from approximately 95.5% to 93.2%; document matching is neither passage

entailment nor completeness. Do not infer semantic accuracy from this table.

## What changed and why

- Numerical intent routes through the existing validated population parser in every mode.

  Missing indicator operands, city observations, countries and years refuse; explanatory queries

  can still mention dates or countries. The router is bounded heuristics, not a general NLU guarantee.

- Assessment exposes short requested-fact/evidence/missing-information records. Generation can

  explicitly downgrade to abstention. No hidden reasoning is displayed and same-model assessment

  is not independent verification. Early false refusals remain; automatic extra retrieval was not

  added because high existing coverage did not justify repeating the same search.

- Generated text is rendered from claims with individual passage IDs. The bibliography is derived

  from those mappings. Exact-offset/revision validation remains. EXACT_QUOTE proves inclusion only;

  MODEL_ASSESSED still requires factual review. Unsupported paraphrases are not reliably rejected.

- Sentence-aware chunking preserves normalized offsets and avoids observed sentence fragmentation.

  No new numerical data or unlicensed text was added.

- A narrow conflict adapter handles explicit same-version, same-effective-date, non-superseding

  numeric assertions with matching subject and unit, returning both values and citations.

  Generic inspection-interval tests extend beyond the original policy subjects. This is not a

  general contradiction engine: free prose, implicit precedence and arbitrary scopes remain limits.

- Trace failures include sanitized exception type and model stage, preserving retry/deadline limits.

## Semantic and completeness audit

[Review records](grounding-claim-reviews.json) and [aggregate](grounding-claim-audit.json) are a

purposive review by the implementing assistant: three of 120 attempts, five claims, four supported,

one unsupported, one complete answer and two partial answers. This is not independent human review

or an estimate of benchmark-wide accuracy. No unreviewed answer is counted as factually correct.

The unsupported claim is rag-012's refugee exception: its mapped total-population passages do not

support that exception. Other passages in the bibliography do not repair the mapping. Rag-041

quotes two formulas but omits the requested total-population explanation and growth-period context.

Rag-036 now answers the refugee methodology question correctly in both repeats; its original

failure cannot be attributed uniquely to chunking because the historical trace lacked inner stages.

Current rag-009 and rag-035 fail twice each in the answer stage (ValueError and ValidationError).

The general reliability gate remains unmet: an unsupported claim is present in the audited sample.

The scoped numerical, controlled-conflict and deterministic-calculation targets pass. The project

should be demonstrated with these failures, not described as fully grounded or reliable.

## Retrieval and model comparisons

Four fixed development questions were run once per configuration, with the same evidence setup,

60-second ceiling and bounded retries, sequentially on an NVIDIA RTX 3090 (24 GB VRAM):
| Configuration | Correct status | Per-question seconds |
|---|---:|---|
| Llama 3.2 + MiniLM hybrid | 3/4 | 4.05, 2.70, 1.83, 3.88 |
| Llama 3.2 + BM25 | 3/4 | 3.64, 2.79, 1.50, 4.01 |
| DeepSeek-R1 14B + MiniLM hybrid | 4/4 | 25.09, 14.21, 13.03, 12.29 |

Reports: [Llama](grounding-llama-comparison.json), [BM25](grounding-bm25-comparison.json),

[14B](grounding-deepseek-comparison.json). These single-run measurements include load/warmup effects.

No semantic grading or broad model ranking is implied. The 14B model uses approximately 9 GB of

installed weight storage versus approximately 2 GB for Llama; peak VRAM was not measured. Existing

weights only were used, with verified license and exact digest. The default remains Llama.

There is no demonstrated status advantage for hybrid on this sample; no reranker was added.

## Fresh validation and review tools

[Six fresh questions](../evaluation/grounding-fresh.json) and their hash/acceptance targets were

frozen before model tuning and evaluated once after the final candidate: [6/6 correct statuses](grounding-fresh-results.json).

The implementing assistant authored them. Numerical cases overlap subsequent unit tests, and the

freeze followed the first numerical routing edit, so this is not a fully blind independent holdout.

No tuning followed these results; six questions cannot establish generalization.

`tools/grade_claims.py` binds explicit reviews to a retained run hash, checks quoted claim references,

and aggregates support/completeness by category. It does not automate truth judgments.

`tools/review_relevance.py` accepts a list of alternative passage IDs for each required fact; all

fact groups need at least one accepted passage. [Example judgments](grounding-relevance-judgments.json)

and [result](grounding-relevance-audit.json) demonstrate interchangeable supporting passages for

rag-036 without mutating frozen historical gold or conflating relevance with support.

## Verification and reproducibility

The initial upgraded Windows and offline Linux suites passed 206 tests with one skip. Final checks

including review-tool tests are recorded in [Windows validation](validation.md) and

[Linux validation](grounding-linux-validation-final.json). Model benchmarks require installed,

license-verified weights; ordinary tests run offline. [Original Linux upgrade check](grounding-linux-validation.json)

also includes a two-start HTTP smoke test. Browser checks use the local preview and never approve a

real user's report. Approval/export protections remain covered by tests using temporary state.

Run from the checkout using the locked environment:

```powershell

.\.venv\Scripts\python.exe tools/check.py

.\.venv\Scripts\python.exe tools/grounding_probe.py --model-config config/llama3.2-local.json --output reports/my-fresh-run.json


```

Next engineering work should target the retained answer-stage schema failures and incomplete

multi-part explanations, then evaluate a new independently authored set with human claim grading.

Broader conflict parsing and intent coverage need explicit tests before expanding their guarantees.

Browser verification identified a persisted-index migration bug after the benchmark: source-only
revision hashes could retain old chunks. The delivered revision now includes chunk identities,
with a regression test proving changed layout rebuilds and rejects stale evidence. The benchmark
used newly created indexes and already used sentence-aware chunks; its retained revision strings
predate this identity fix. No model/prompt tuning followed the fresh validation.

Final verification: **209 passed, one skipped on Windows and Linux**. Lint, package build,
documentation links and hygiene passed. Linux startup/restart smoke checks passed.
[Browser validation](grounding-browser-validation.json) confirmed numerical routing, claim display,
migrated sentence boundaries and approval controls; no real report was approved or exported.
