# Population evaluation results — 2026-12-01

Frozen regression set; not an independent held-out benchmark. No tuning on these results.

Structured answering: 16/16 statuses correct; 10/10 numeric answers correct.

| Retrieval | Recall@5 | MRR@5 | n |
|---|---:|---:|---:|
| BM25 | 0.900 | 0.900 | 10 |
| Token hash | 0.900 | 0.733 | 10 |
| Token hash hybrid | 0.900 | 0.900 | 10 |
| MiniLM dense | 0.900 | 0.933 | 10 |
| MiniLM hybrid | 1.000 | 1.000 | 10 |

Retrieval metrics cover ten answerable questions and exact operand-document relevance.
Numeric accuracy covers the deterministic structured path, not generated model prose.
Six refusal cases include unsupported years, countries, causes, annual rates, and operations.
The frozen set includes one previously seen unsupported-year question; do not market it as blind testing.

[Raw baseline results](population-heldout.json) · [Raw learned results](population-semantic.json)
[Real local-model development checks](local-model-integration.json)

Real Llama generation passed two development examples and isolated review/export checks.
No claim of general semantic accuracy, production throughput, or broad adversarial robustness follows.

## Separate held-out v2 set

Twelve new questions were frozen after implementation and before their first evaluation;
no implementation tuning followed these results. This is a small, single-author held-out
set, not independent external validation. Structured answering passed 12/12 status checks
and 8/8 numeric checks; four unsupported requests were refused.

| Retrieval | Recall@5 | MRR@5 | Answerable questions |
|---|---:|---:|---:|
| BM25 | 0.875 | 0.875 | 8 |
| Token hash | 0.875 | 0.792 | 8 |
| Token hash hybrid | 0.875 | 0.875 | 8 |
| MiniLM dense | 0.8125 | 0.917 | 8 |
| MiniLM hybrid | 1.000 | 1.000 | 8 |

Dense embeddings alone did not improve recall in this set. Hybrid retrieval recovered all
relevant operand documents within five results. These retrieval scores are separate from
the exact structured numeric path and do not measure generated-answer faithfulness.

[Baseline v2 results](population-heldout-v2.json) ·
[Learned v2 results](population-semantic-v2.json) ·
[Frozen questions](../evaluation/population-heldout-v2.json)

Reproduce from the project root:

```powershell
.\.venv\Scripts\python.exe tools/evaluate_population.py --gold evaluation/population-heldout-v2.json --frozen evaluation/population-frozen-v2.json --output reports/population-heldout-v2.json
.\.venv\Scripts\python.exe tools/evaluate_population.py --gold evaluation/population-heldout-v2.json --frozen evaluation/population-frozen-v2.json --semantic-directory models/all-MiniLM-L6-v2 --semantic-ledger config/minilm-ledger.json --output reports/population-semantic-v2.json
```
