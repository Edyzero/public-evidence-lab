# Project review: Public Evidence Lab

Review date: 2026-11-30 (user timezone). Scope: current repository, core ingestion/indexing,
retrieval, graph, model transport, population transformations, API/UI code, export path,
evaluation, tests, packaging configuration, and documentation. No production code changed.
This is a code and behavior review, not an independent security or license certification.

## Verdict

A useful portfolio foundation for evidence-oriented Python engineering. It is not yet a strong
standalone demonstration of modern LLM RAG or autonomous AI engineering. Present it as a
local-first retrieval and citation-validation lab with deterministic numeric answering.
The implementation is stronger on validation, provenance, and boundaries than on language
understanding, model integration, or real-data evaluation. Earlier delivery summaries described
passing checks correctly, but a green suite does not establish capability outside those cases.

## Verification

Reran tools/check.py: 170 tests passed, one real-model test skipped; lint, build, documentation,
and generated-file hygiene checks passed. No real LLM or learned embedding execution was
validated. Linux CI was not executed in this review. See validation.json and validation.md.
Added exploratory behavioral results in review-probes.json; these are not held-out metrics.
Of twelve deliberately selected probes, five returned OK and seven abstained. That is not an
accuracy estimate: one probe was an unsupported future year and several requested unimplemented
operations. More importantly, simple paraphrases and an ordinary country alias failed despite
available observations. A scripted local-model transport reproduced the review-budget defect.

## Findings, ordered by impact

### 1. High: a valid model tool sequence cannot complete human review

Location: src/public_evidence_lab/agent.py:86 and graph routing around lines 190–200.
A local-model sequence search_corpus -> read_chunk -> answer reaches PENDING at 12 steps.
Approving that exact answer returns CIRCUIT_BREAKER because review and completion consume the
same exhausted budget. The fixture controller shortcuts a decision cycle, hiding this defect
from the main happy-path tests. Reproduced with valid scripted model responses; no real model
was used. Reserve review/completion capacity, or simplify graph transitions within the original
12-step contract, and add the complete model-tool-answer-approve-export integration regression.
Do not show PENDING as actionable when approval is guaranteed to fail.

### 2. High portfolio limitation: normal language is not understood reliably

Location: src/public_evidence_lab/answers.py:24 and :39.
Answer selection requires exact token-set coverage of authored key:value labels. For example,
'What was the population of India in 2024?' succeeds, but 'How many people lived in India in
2024?' abstains. 'Population of the USA in 2024' abstains while 'United States population 2024'
succeeds. This is safe refusal, but not evidence absence. It will frustrate an unscripted demo.
Add typed intent/entity/year resolution and evaluate paraphrases and aliases independently.
If introducing a model parser, validate its output and continue doing arithmetic deterministically.

### 3. High portfolio limitation: the current answer path does not exercise an LLM

Locations: agent.py:215, :305; retrieval.py:14 and :96.
The population controller selects fixed search/read actions; generation copies matching evidence.
Dense means token-hash cosine, not trained semantic embeddings. Learned embeddings and the
loopback generation adapter exist but are untested. Those are honest baselines, not proof of
semantic RAG, prompt quality, model-based planning, or grounded synthesis. Demonstrate one real
licensed model and one learned encoder, with measured quality, latency, failure handling, and
cost/resource tradeoffs before making those claims.

### 4. Medium: calculations are selected materialized facts, not general numerical reasoning

Location: src/public_evidence_lab/population.py:50–73.
Nine growth documents cover only 2000 -> 2024. A single comparison is explicitly India minus
China in 2024. 'Japan population growth 2010 2020' abstains although both endpoint observations
exist. This is correctly described in the new documentation but limits generality.
For a convincing population system, store observations as typed records, resolve requested
entities/years, compute validated operations, and cite every operand. Use document retrieval for
indicator definitions and methodological caveats. Compare against a direct SQL baseline: these
small structured facts alone do not establish that vector retrieval is the right solution.

### 5. Medium: the population launcher cannot configure the advertised optional model

Location: tools/population_demo.py:17–20.
The launcher accepts only --port and creates Lab without a model, so selecting local-model in
that launched UI always returns MODEL_NOT_AVAILABLE. A separate generic CLI can instantiate a
model, but the main population walkthrough does not expose that setup. Add a documented
--model-config path or accurately disable unavailable choices and explain how to enable them.
Likewise provide an explicit learned-encoder configuration path if showcasing semantic retrieval.

### 6. Medium: the main corpus has no held-out quality evaluation

Location: src/public_evidence_lab/evaluation.py:50 and :154; tests/test_population.py.
The evaluation command always indexes synthetic fixtures. Its perfect scores cannot be carried
over to the population system. The ten population checks are valuable integration checks, but
not representative generalization evidence. Establish an independently authored, frozen public
question set with natural paraphrases, aliases, missing years, mixed-country/time comparisons,
world-versus-country scope, unit pitfalls, and unsupported causal questions. Report retrieval,
numeric accuracy, correct refusal, citation support, and latency by configuration. Keep development
and held-out cases separate; do not tune on the review probes and call them held-out results.

## Additional limitations and polish

- Model decisions receive query/evidence/purpose but no previous action/counter summaries.
  Repeated read actions produce unchanged evidence, so an actual model has little information
  that it already performed that read. Pass a bounded action history and remaining budget.
- InMemorySaver and session dictionaries provide same-process resume only; restart loses approvals.
  This is documented, suitable for a local demo, and not durable workflow persistence.
- One service lock serializes requests including model waits. Do not claim multi-user throughput.
- The HTML profile selection loads every chunk and performs string replacement; acceptable for
  this size, but explicit profile metadata/templates would be clearer and cheaper.
- Markdown exports lack original source URLs and population attribution/units metadata as a
  dedicated section. JSON includes evidence links, but standalone Markdown should be auditable too.
- Operations docs still show port 8765 in an API example and list only the older generation modes.
  The new profile launcher uses 8766. Documentation validation checks syntax/links, not all semantics.
- The source ZIP includes the population launcher and data; the package wheel alone does not ship
  tools/ and third_party/. Explain which artifact supports the advertised population demo.

## Strengths worth demonstrating

Real FTS5 retrieval, stable chunks with offsets, atomic rollback-safe index rebuilds, revision-bound
citations, stale-evidence rejection, explicit abstention, safe NumPy loading, strict tool schemas,
bounded graph execution, independent review gates, isolated profiles, offline regression coverage,
source hashes and attribution, and honest reporting of untested models. These are substantial
engineering fundamentals. A reviewer can inspect actual implementation instead of a slide deck.

## Highest-value next iteration

1. Fix the review-budget defect and wire an optional real model into the population launcher.
2. Use typed population records and a deterministic calculation tool for arbitrary supported pairs.
3. Add methodology documents for textual RAG; validate grounded natural-language answers against
   retrieved definitions and numeric tool results. Keep the no-model baseline for comparison.
4. Freeze a real-data evaluation set before tuning, then compare BM25, learned dense, hybrid,
   and the structured-data baseline. Report failures and measured latency as prominently as wins.
5. Reconcile the README, commands, export provenance, and package story into a five-minute demo.

A defensible present-day portfolio description is: 'Built a local-first evidence retrieval lab
with versioned public datasets, deterministic numeric answers, exact citation validation,
bounded workflows, human-reviewed exports, and offline regression tests.' Avoid claims of a
production RAG agent, proven semantic search, or tested LLM reasoning until demonstrated.
