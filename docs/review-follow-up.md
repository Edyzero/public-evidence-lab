**Historical review.** [Current evaluation](../reports/release-evaluation.md) · [Hosted checks](https://github.com/Edyzero/public-evidence-lab/actions)

# Review follow-up — 2026-12-01

The original review remains a historical record. Production changes now include:

- Model request and pure decision parsing share one guarded graph node. Output validation
  reserves two steps for approval/completion. A full search/read/answer/approve/export regression
  verifies that the original failure is fixed under the twelve-step contract.
- Population mode parses bounded intents, aliases, requested years, and operand order; performs
  parameterized exact-record retrieval; and computes differences/percentage changes on demand.
  It reports structured retrieval. It never fabricates missing records or executes user SQL.
- Derived answer documents were removed. The corpus contains 225 observations and two original
  methodology notes. Every calculation cites its retrieved raw operands.
- The launcher accepts model and learned-encoder configuration. Missing model options are disabled
  in the UI. Prior model tool actions are supplied as bounded context.
- Real installed Llama 3.2 generation has been exercised on numerical and explanatory questions.
  Both final development examples passed citation validation and temporary-state review/export.
  Earlier tool/citation failures are recorded in the model report; no silent fallback was added.
- Model output schemas now constrain tool argument types and citation IDs to retrieved evidence.
  This improves structural correctness but does not establish factual support for arbitrary prose.
- Optional pinned MiniLM acquisition is explicit setup-only. Runtime loads verified local safetensors
  with hub access and remote code disabled. Weights remain excluded from release artifacts.
- Markdown reports include source URLs and population attribution/units. Documentation clarifies
  the source-ZIP versus library-wheel distinction and the correct local port.

## Evaluation boundaries

[Public numeric and token-hash comparison](../reports/population-heldout.json) uses a small
frozen regression set. Despite the historical filename, it is not an independent held-out
benchmark: it includes a previously seen unsupported-year example. There was no tuning against
these results. [Local model checks](../reports/local-model-integration.json) are two development
examples, not a claim of general model accuracy. [Full checks](../reports/validation.md) report
actual test/build/lint/doc outcomes. Learned retrieval comparisons use the same frozen questions.

## Remaining limits

The intent vocabulary is bounded; ranking, causal explanations, forecasts and ambiguous intents
are refused. Real LLM outputs still require human factual review. Checkpoints remain in-memory,
requests are serialized for the local single-user demo, and hosted GitHub CI has not been verified. Linux container checks are now recorded separately.
No production-readiness, calibrated confidence, or enterprise security claim is made.

[README](../README.md) · [Original review](../reports/project-review.md)


## Observed final comparison

MiniLM is installed locally and exercised offline. [Results](../reports/population-evaluation.md):
BM25 Recall@5 0.90, MiniLM dense 0.90, MiniLM hybrid 1.00 on ten answerable cases.
Structured answering passed 16/16 statuses and 10/10 numeric checks. These are small regression
results; model weights are excluded from the packaged source.

The separate v2 held-out set passed 12/12 status checks and 8/8 numeric checks.
MiniLM hybrid achieved Recall@5 1.00 on eight answerable questions; dense alone achieved
0.8125 versus BM25 0.875. See the linked results for MRR, raw outputs, and limitations.
Model-selected short citation IDs are resolved server-side to exact evidence text and offsets;
unknown IDs are rejected. The two real-model checks also verify the expected supporting source.


## Portfolio readiness implementation

The analyst demo now includes official methodology, a frozen 60-question generated-answer
benchmark, development iteration records, an assistant claim audit, a reproducible non-root
container, Linux startup/tests, operational measurements, and an external user-test protocol.
See [current generated-answer results](../reports/rag-evaluation.md) and the
[case study](portfolio-case-study.md). User testing, hosted publication and independent human
benchmark grading remain unperformed; no employer-readiness guarantee is implied.
