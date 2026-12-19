# Independent validation and user feedback

Status: not completed. The existing questions were written with the AI assistant used during
development, so they count as regression data. This page describes how to collect independent evidence.

## Independent author task

Ask a person who has not inspected benchmark answers to use the licensed source documents and
write new questions. Cover definitions, multi-part contrasts, arithmetic, unavailable observations,
geographic scope, and conflicts. Provide expected status, reference claims and accepted passages.
Keep paraphrases and related questions together; check overlap with inspected sets manually.
Choose enough questions per category to expose meaningful failures; report uncertainty and counts.
Do not tune on the final set after seeing results. Archive a failed final run rather than rename it
as development retroactively. Use a second reviewer on a subset and record disagreements.

Input format for `tools/freeze_validation.py`:

```json
{"author_id":"reviewer name", "author_type":"human", "cases":[
  {"id":"external-001", "query":"REPLACE WITH A NEW QUESTION", "category":"methodology",
   "expected_status":"OK", "required_documents":["population-metadata-sp-pop-totl"], "reference_claims":["REPLACE WITH SOURCE-SUPPORTED REFERENCE"]}
]}
```

This is a format example, not a question or an evaluation result. Store the actual input privately
until frozen. The freeze tool preserves exact bytes/hash, rejects exact overlap with inspected
questions, and refuses overwrite. It cannot authenticate authorship or detect semantic duplicates.
Use an existing private directory such as `state/` for all inputs and outputs.
Create it first if needed. Configure [local generation](../README.md#enable-local-generation-and-learned-retrieval)
before evaluating. Each output path must be new.

```sh
uv run --no-sync python tools/freeze_validation.py --input state/questions.json --output state/frozen.json
uv run --no-sync python tools/evaluate_rag.py --external-frozen state/frozen.json --model-config config/llama3.2-local.json --retrieval bm25 --output state/independent.json
```

This example uses BM25. For the published hybrid configuration add the same semantic options
and retrieval mode as the [regression command](../reports/release-evaluation.md#reproduce-the-run).
The evaluator rechecks the source bytes, parsed questions, hash and exact overlap. An answerable
question requires at least one document ID. Keep the hash separately before inference so that
changes can be detected. Review paraphrase overlap manually.

## Review packet

```sh
uv run --no-sync python tools/prepare_human_review.py --run reports/release-regression.json --output state/review.json
uv run --no-sync python tools/grade_claims.py --run reports/release-regression.json --reviews state/review.json --output state/audit.json
```

Between commands, a reviewer must fill in the first file. To grade the independent run instead,
replace the input run in both commands. Declare `reviewer_type` as `human`, provide a reviewer ID,
and document sampling. Remove fully unreviewed attempts for a partial sample. Keep each selected
attempt's evidence, original claim text, citation IDs and order unchanged.

Set `review_date` to YYYY-MM-DD, `appropriate_status` to true or false, and `completeness` to
`complete`, `partial` or `incorrect`. Add a rationale for each decision. Grade each claim as
`supported`, `unsupported` or `contradicted` with a rationale. If a claim contains multiple
assertions, inspect each and explain any unsupported part. Numeric and abstention records
may have no model claims. Grade their response at the attempt level. The [rubric](rag-review-rubric.md)
defines what to check. Reviewer identity and human authorship remain self-declared.

Set `factuality` to `correct`, `incorrect` or `indeterminate` for an answer. Use `no_answer` when the status is not `OK`. A true but incomplete answer can receive `correct` and `partial` independently.

Give two reviewers separate blank copies of the same packet and keep their judgments private until both finish. Use distinct reviewer IDs and retain the same attempts and claims. Run the comparison before adjudication.

```sh
uv run --no-sync python tools/grade_claims.py --run reports/release-regression.json --reviews state/first.json --second state/second.json --output state/disagreements.json
```

Preserve the returned scores and disagreements. Have an adjudicator document the deciding passage for each dispute in a separate file. The published [assistant review](../reports/quality-review.json) only illustrates one reading of the existing run. It cannot substitute for either human packet.

## Small usability study

Recruit several people outside the implementation process. Give each the same tasks: locate a
population comparison, explain its source, recognize an unsupported request, and prepare a brief.
Compare with manually consulting the source. Record completion, elapsed time, incorrect conclusions,
source-verification success and user comments. Obtain consent before recording. Use public inputs.
Report all observations, sample size and selection method; do not invent time savings or users.

No external participant has completed these tasks yet.
