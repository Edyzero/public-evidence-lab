# Evaluation design and observed results

[Documentation index](index.md) · [Development run](../reports/development.md) ·
[Held-out run](../reports/heldout.md) · [Validation](../reports/validation.md)

The original-v1 profile has 62 original cases: 36 answerable, 12 unsupported, two contradictory,
two document-injection, four multi-source, and six malformed requests. Development has 34
cases; held-out has 28. The split groups entire source documents, including contradictory
document pairs. Both sets' documents are indexed as knowledge, but QA labels never enter the
application or model prompts. Gold files sit outside the package in `evaluation/`.

The split and SHA-256 were frozen before evaluation. IDs and normalized nonmalformed questions
are deduplicated, and source groups are disjoint. `tools/create_original_fixtures.py` records
authorship, not a tuning mechanism. Never regenerate labels or change held-out answers to make
a result pass. Changes after held-out inspection need a new untouched split for credible claims.

## Commands

After setup/activation, run:

```sh
evidence-lab evaluate --split development --output reports/development
evidence-lab evaluate --split heldout --output reports/heldout
pytest -q --junitxml=reports/tests.xml
```

The evaluator uses one frozen corpus and case set for BM25, dense token-hash cosine, and hybrid.
It does not use fixture answer labels to choose evidence. It saves per-case JSON and a readable
Markdown report with code, lock, gold and corpus hashes, package versions, encoder settings,
hardware description and actual timing samples. The reports' `target` concerns only the two
retrieval thresholds; deterministic safety acceptance is recorded separately by pytest.

## Metrics and denominators

- **Recall@5:** per-question fraction of gold `(document, section)` pairs present in the first
  five retrieved chunks, then macro-average over questions with relevant evidence. Unsupported
  and malformed questions have no relevant-source denominator. Duplicate chunks do not inflate recall.
- **MRR@5:** reciprocal rank of the first relevant `(document, section)` among five chunks,
  zero if absent, over the same evidence-bearing question denominator. This does not measure
  retrieval of every source in a multi-source question; recall does.
- **EM:** equality of sorted answer lines for questions with a single original gold answer
  string. Sorting only ignores ordering of independent multi-source facts. Case and punctuation
  otherwise matter. Unsupported/conflict/malformed cases are excluded.
- **F1:** multiset overlap of lowercased alphanumeric tokens after the documented stopword
  filter in `corpus.tokens`; `2*overlap/(predicted tokens + gold tokens)`. This is a fixture
  diagnostic, not the official SQuAD scorer.
- **Correct abstention:** ABSTAIN or EMPTY_EVIDENCE on unsupported cases only. Service errors
  do not count as abstentions. Status accuracy also includes conflicts and malformed requests.
- **Structural citation validity:** exact evidence membership, current revision, section,
  document, offsets and quote equality, over responses with citations. Nonanswers are excluded.
- **Gold semantic support:** every cited quotation matches an authored gold fact and relevant
  source for that question, over cited responses. Conflict cases have two independent gold
  quotations. This narrow oracle is not general semantic entailment or an LLM judge.
- **Tool-budget compliance:** all cases, including errors, at most four calls and twelve
  executed graph steps. Human-review/export tests check the remaining workflow separately.
- **Latency:** measured retrieval and total graph elapsed milliseconds, with per-case samples
  and means. Sequential execution, first dense cache creation included, human review wait and
  export excluded. No service-level or performance-guarantee claim is made.

Each metric reports its actual `n` alongside the value. The held-out targets are Recall@5
at least 0.80 and MRR@5 at least 0.60. Report FAIL when a target fails; investigate using only
development cases. Do not silently substitute a different profile or discard failures.

## Limits

The fixture grammar was designed to make exact evidence handling inspectable. High scores on
this tiny regular corpus do not imply robust natural-language understanding, real-world retrieval
quality or production readiness. Dense hashing is a lexical baseline; it is not a semantic
embedding model. Added complexity may have no quality benefit and carries measured latency cost.

Learned embeddings can be measured separately with `--semantic-directory` and
`--semantic-ledger`; use a different output name and inspect its reported encoder. Real local
generation is a separate opt-in test, marked NOT_TESTED when no verified runtime is selected.
The Python chapter has acquisition/retrieval integration coverage, not QA benchmark scores.
SQuAD 2.0 and HotpotQA remain unavailable. No public benchmark result or local-LLM quality claim
is inferred from synthetic measurements.


## Population and real models (2026-12-01 update)

The original fixture results above remain synthetic. The new [public regression comparison](../reports/population-evaluation.md)
reports exact numeric correctness and document retrieval separately, including a real MiniLM encoder.
Two real Llama development runs are recorded separately; they are not a model benchmark.
