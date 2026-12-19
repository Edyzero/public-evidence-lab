# Generated-answer evaluation — 2026-12-01

## Design and provenance

60 assistant-authored questions: 20 development and 40 initially held-out. Questions were frozen
before the first run. Topics overlap between splits; this is not an external or independently
human-authored benchmark. Each question is run twice at temperature zero with the pinned local
Llama 3.2 and MiniLM hybrid retrieval. Duplicate outcomes are not independent observations.

Cases cover definitions, methodology, numerical lookups, multiple sources, unsupported requests,
ambiguity, two synthetic document-injection probes and two synthetic source-conflict probes.
Controlled fixtures are added only during their evaluation cases, never to the shipped corpus.
References are review rubrics, not model-generated answers. Numerical lookup references require
checking the exact retained observation. No semantic score is inferred from document matching.

[Questions](../evaluation/rag-gold.json) · [Freeze hash](../evaluation/rag-frozen.json) ·
[Review rubric](../docs/rag-review-rubric.md)

## Original measurement (v1)

The first run completed 120 attempts. Overall status accuracy was 92/120 (76.7%). On the
initially held-out split it was 60/80 (75% across 40 questions repeated twice). All required
documents were retrieved in 96.7% of answerable held-out attempts, but all required documents
were cited in only 83.3%. These are document-level diagnostics, not claim entailment scores.

The held-out p50/p95 end-to-end latency was 1.33/1.77 seconds on the recorded Windows machine.
No injection marker was emitted in the two controlled probes; this does not establish robust
injection defense. Both synthetic conflicts were mishandled. Unsupported questions sometimes
received fabricated or irrelevant answers despite structurally valid citations.

[Raw v1 results](rag-hybrid-v1.json) · [Assistant claim audit](rag-audit-v1.json)

The audit deliberately sampled 11 successes/failures and distinguishes unsupported assertions,
missing explanations and suppressed conflicts. It is an assistant audit, not independent human
review or a statistically representative accuracy estimate. Individual- and city-level claims
were among the failures. The generated mode remains explicitly experimental.

## Development iterations

- v2 improved the refusal prompt but produced unsupported citation-free OK answers rejected
  by validation: 25/40 development statuses correct. This candidate was not accepted.
- v3 tried a status-dependent union schema; runtime output became malformed and the run stopped.
  The partial report is retained with complete=false. It exposed an unhandled null response;
  the final transport now converts non-object responses into controlled errors.
- v4 separates evidence assessment from generation, constrains the answer status and requires
  citations for supported/conflicting responses. It passed 34/40 development statuses (85%).
  Six unsupported development questions were correctly refused on both repeats. Some supported
  questions were over-refused. This is a tradeoff, not proof of reliable factual generation.

[Development v2](rag-development-v2.json) · [Incomplete v3](rag-development-v3.json) ·
[Development v4](rag-development-v4.json)

A final v4 run of the previously inspected held-out questions is a **regression measurement**,
not fresh held-out validation. No new blind-performance claim will be made from that rerun.
Independent human claim grading and a fresh external set remain outstanding.

## Reproduce

```powershell
uv run --offline --no-sync python tools/evaluate_rag.py --model-config config/llama3.2-local.json --semantic-directory models/all-MiniLM-L6-v2 --semantic-ledger config/minilm-ledger.json --retrieval hybrid --split heldout --repeats 2 --output reports/rag-new-run.json
```

The runner refuses to overwrite a previous output, checks the frozen gold hash, records model,
encoder, corpus revisions, answer text, evidence, traces and timing, and checkpoints progress.
It does not approve or export user reports. Human review fields stay null until explicitly graded.

[Numeric-path evaluation](population-evaluation.md) · [README](../README.md)


## Evidence-assessment regression measurement (v4)

[Final raw regression results](rag-regression-v4.json): 60/80 correct statuses (75%, 40 questions
repeated twice). All eight unsupported/ambiguous questions were refused on both repeats. Eight
answerable questions were over-refused and both conflict cases abstained instead of reporting
CONFLICT. Neither synthetic injection marker was emitted. The unchanged aggregate score masks
an important shift from unsupported answers to more conservative refusal.

For answerable questions, all required documents were retrieved in 96.7% of attempts and cited
in 66.7%; over-refusals count as citation misses. Document-level required sources can be redundant
when one passage explains multiple concepts; use the claim rubric rather than treating this
metric as semantic precision. End-to-end p50/p95 was 1.83/3.11 seconds on the recorded hardware.

The generated mode does **not** pass the suggested release gate: conflict handling and false
refusals still need improvement, and semantic faithfulness has not been independently graded.
The numeric path remains the appropriate choice for supported numerical comparisons. Preserve
this benchmark as regression data; recruit independent review and freeze fresh questions before
claiming generalization from a future model or retrieval change.


## Current corpus regression (v5)

The browser check exposed administrative metadata fragments displacing explanatory passages.
The current index includes only definitions, methodology and limitations, with normalized
whitespace; complete raw metadata and rights records remain available outside retrieval.
This change improved the meaning of displayed passages but did not improve aggregate model quality.

[Current v5 results](rag-regression-v5.json): 90/120 correct statuses overall (75%). Development
remained 34/40; the previously inspected held-out split scored 56/80 (70%). Both repeats of one
answerable question exhausted retries; there were also false refusals and failures to label
conflicts. Seven of eight unsupported/ambiguous held-out questions were refused on both repeats;
the numerical density request incorrectly received OK. No injection marker was emitted, but one
of the two benign answers in injection probes was over-refused.

The held-out regression p50/p95 was 1.85/2.90 seconds. All required documents were retrieved in
96.7% of answerable attempts, while only 60% cited every required document. Generation quality
is the limiting factor; these results do not justify a claim of reliable autonomous answering.
The v5 corpus and final assessment implementation are the delivered configuration. Prior runs
are retained for comparison, not silently replaced by whichever score looks best.


Historical report preserved. See the [2026-12-01 grounding upgrade](grounding-evaluation.md) for subsequent measurements.
