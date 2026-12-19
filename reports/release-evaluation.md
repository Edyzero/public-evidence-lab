# RAG evaluation and failure analysis

[Run with all passages and traces](release-regression.json) · [Frozen questions](../evaluation/rag-gold.json) · [Scoring code](../tools/evaluate_rag.py) · [Earlier run](grounding-evaluation.md)

The benchmark exercises the whole application. It contains 20 development questions and 40 previously inspected regression questions. The legacy file label `heldout` identifies the second split. All questions were assistant-authored. Repeating each question twice measures repeatability on this machine. There are 60 distinct questions.

## Outcomes by execution path

| Route | Attempts | Status matches | Answerable attempts answered | False refusals | Unsupported requests accepted |
| --- | ---: | ---: | ---: | ---: | ---: |
| Model pipeline | 88 | 72 | 60 / 76 | 16 | 0 / 12 |
| Exact records | 28 | 28 | 12 / 12 | 0 | 0 / 16 |
| Dated conflict rule | 4 | 4 | — | 0 | — |
| **Combined** | **120** | **104** | **72 / 88** | **16** | **0 / 28** |

A status match checks whether the returned label equals the expected one. Two repetitions produced identical labels for every question. They may still differ in wording. The four conflict attempts use controlled fixtures. The whole-system score includes rule-based answers and routes that bypass generation.

For the model path alone, the retriever returned all required document IDs on 74 of 76 answerable attempts. The draft cited all required document IDs on 50 of 76. The latter denominator includes refusals. Exact document matching can reject a valid alternative source or accept an irrelevant passage within the correct document. The model pipeline took 2.17 seconds at p50 and 2.66 at p95 on this sequential local run.

## Changes since the previous run

| Same 60 questions, two repeats | Earlier run | Current run |
| --- | ---: | ---: |
| Expected status matched | 106 / 120 | 104 / 120 |
| Development | 34 / 40 | 36 / 40 |
| Previously inspected regression split | 72 / 80 | 68 / 80 |
| Execution failures | 4 | 0 |
| False refusals | 10 | 16 |
| All required documents retrieved | 82 / 88 | 86 / 88 |
| All required documents cited | 70 / 88 | 62 / 88 |
| Full request latency, p50 / p95 | 2.60 s / 5.17 s | 2.05 s / 2.60 s |

The model now identifies requested facts, drafts one claim per identified fact and checks each claim with its own passage. The server resolves the passage IDs. This removes a source of quote transcription errors. The extra checks can reject valid answers. The runs also differ in routing and prompt structure, so the table cannot isolate the effect of one change.

## Inspect four attempts

These are selected first attempts from the retained output. The [assistant review](release-review.json) and [aggregate](release-audit.json) document a deliberate sample of successes and failures. The review covers five claim units across four attempts. It cannot estimate population accuracy.

### A complete comparison · rag-012

**Question** — How do population total and population density differ?

The first claim quotes the definition that includes residents regardless of legal status or citizenship. The second quotes the midyear population divided by land area in square kilometers. The claim IDs resolve to different passages, `236c256c5ff6114483b563e7` and `361e707bf300c5336b0840c2`. Both parts of the question are addressed.

### A bad answer with a valid citation · rag-041

**Question** — Explain why a population total is neither a density nor a growth rate.

The first generated claim begins “A population total is calculated as the end period population minus the start period population” and continues with division and multiplication by 100. Passage `ffaf3760ca8044b555cd841e` describes **total percentage change**, a different quantity. The citation exists and the model accepted its own claim. An analyst should reject this draft. A population total counts people at a given reference time.

### A correct fragment · rag-044

The draft quotes the total-period percentage change formula accurately. The question asks why the result differs from annual growth. The missing explanation is that the annual exponential measure uses a log ratio divided by the number of years. A claim can have support while the answer remains incomplete.

### A false refusal · rag-007

The question asks whether projections can be treated as certain. The retriever returned a passage explicitly discussing uncertainty, but the assessment stage declined the question. Increasing retrieval depth alone would leave this example unresolved.

## Reproduce the run

From the repository root, configure the [optional model and MiniLM](../README.md#enable-local-generation-and-learned-retrieval) first. The evaluator refuses to overwrite measurements.

```sh
uv run --no-sync python tools/evaluate_rag.py --model-config config/llama3.2-local.json --semantic-directory models/all-MiniLM-L6-v2 --semantic-ledger config/minilm-ledger.json --retrieval hybrid --split all --repeats 2 --output reports/my-run.json
uv run --no-sync python tools/grade_claims.py --run reports/release-regression.json --reviews reports/release-review.json --output reports/my-audit.json
```

The second command reproduces the published review of the original run. It rejects reviews bound to a different file hash. The raw report retains model and encoder identities, source hashes at measurement time, corpus revisions, exact passages, timings and operational traces. Subsequent UI changes are outside the measured model path.

For new evidence, [freeze independent questions and prepare a human review packet](../docs/independent-validation.md). No independent human assessment has been collected.
