# Public Evidence Lab

[![Offline checks](https://github.com/Edyzero/public-evidence-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/Edyzero/public-evidence-lab/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-316895)](pyproject.toml)

**How many more people lived in India than China in 2024?** The bundled World Bank estimates give a difference of **41,960,791 people**. The app shows both source records and the calculation, `1,450,935,791 − 1,408,975,000`. Ask how population density is defined and the app takes a different path. It retrieves methodology passages and lets a local LLM draft an explanation with a citation for each claim.

![The answer, the subtraction behind it, and the two World Bank records it cites](docs/assets/population-comparison.png)

This single-user application combines **Python, FastAPI, LangGraph, SQLite, BM25, MiniLM and Ollama**. An analyst can inspect the exact evidence, review the draft and export a JSON or Markdown brief. Generated explanations are experimental and can be wrong even when every citation resolves.

[See a successful answer and a failure](reports/release-evaluation.md#inspect-four-attempts) · [Architecture](docs/architecture.md) · [Engineering decisions](docs/portfolio-case-study.md) · [Source data](docs/population-demo.md)

## Try it locally

Use a source checkout, Python 3.12 and uv. The first command installs the locked dependencies. The default demo then runs offline without model weights, an API key or a cloud account.

```sh
git clone https://github.com/Edyzero/public-evidence-lab.git
cd public-evidence-lab
uv sync --locked
uv run --no-sync python tools/population_demo.py
```

Open [the local app](http://127.0.0.1:8766). Select an example, then choose **Find evidence**.

| Try | What to inspect |
| --- | --- |
| **Compare population** | China minus India returns a negative difference. Reverse the country order to reverse the sign. Both operands have citations. |
| **Search methodology** | BM25 retrieves passages on population density. Inspect the normalized text and original source. Search creates no draft to approve. |
| **Try an unsupported year** | The 2099 request returns `ABSTAIN`. No forecast is generated. |
| **Explain the methodology** | With the optional model enabled, follow each claim to its passage. Check for missing parts before approving a report. |

The [pinned WDI snapshot](third_party/worldbank-population/manifest.json) contains 225 annual estimates for eight countries and the World aggregate, 2000–2024. Two project notes and three World Bank methodology documents bring the analyst corpus to 230 documents. Density and annual growth are documented concepts. Only total population has numerical observations. Period change uses the full interval.

## How it works

```mermaid
flowchart LR
    Q[Question] --> R{Route}
    R -->|Number| S[Exact SQLite rows]
    S --> A[Validated arithmetic]
    R -->|Explanation| B[BM25 + MiniLM rank fusion]
    B --> M[Assess, draft and review with Llama]
    R -->|Search only| P[Read passages]
    A --> V[Check source IDs, spans and revision]
    M --> V
    V --> H[Human review]
    H --> E[JSON and Markdown]
```

Recognized numeric questions use parameterized queries even when the model is selected. For text questions, a bounded graph permits search and passage reads. The model selects from retrieved IDs. The server attaches the corresponding source text and checks it again before export. A small rule handles explicitly dated conflicting values. Unrecognized phrasing and broader contradictions remain failure modes.

## What the evaluation found

The [retained run](reports/release-regression.json) used 60 previously inspected, assistant-authored questions twice. A match means the system returned the expected `OK`, `ABSTAIN` or `CONFLICT` status. **These counts measure routing and response behavior. Factual accuracy is ungraded.**

| Execution path | Expected status matched | What was tested |
| --- | ---: | --- |
| Local model pipeline | 72 / 88 | 60 of 76 answerable attempts received an answer. All 12 unsupported attempts were refused. |
| Structured route | 28 / 28 | 12 answerable lookups and 16 unsupported attempts |
| Conflict rule | 4 / 4 | Two controlled conflict questions repeated twice |
| **Combined** | **104 / 120** | **16 false refusals, zero execution errors** |

The [earlier system](reports/grounding-evaluation.md) matched 106/120 with four execution failures and ten false refusals. The revised draft checks eliminated execution failures in this run and increased refusals. In one case, the model still confused percentage change with a population count. The [four-case audit](reports/release-evaluation.md) explains what happened and how to reproduce it. Independent human validation remains open.

## Enable local generation and learned retrieval

Use a running local Ollama instance with the `llama3.2:latest` weights matching the [tested digest and terms](config/llama3.2-ledger.json). Built with Llama. Generation weights are excluded. Stop the first demo before reusing its port. For BM25 with generation, only the model config is needed.

```sh
uv run --no-sync python tools/population_demo.py --model-config config/llama3.2-local.json
```

For the hybrid configuration used in the evaluation, run the following instead. The setup script downloads the pinned MiniLM revision and verifies each file against the [embedding ledger](config/minilm-ledger.json). The default dense option without MiniLM uses token hashing.

```sh
uv sync --locked --extra semantic
uv run --no-sync python tools/setup_embeddings.py --allow-download
uv run --no-sync python tools/population_demo.py --model-config config/llama3.2-local.json --semantic-directory models/all-MiniLM-L6-v2 --semantic-ledger config/minilm-ledger.json
```

## Verify the build

```sh
uv run --no-sync ruff check .
uv run --no-sync pytest -q -m "not local_model"
uv run --no-sync python tools/smoke_demo.py
```

[CI](.github/workflows/ci.yml) exercises Windows, Ubuntu and a Linux container with external networking disabled at test time. The smoke test starts the server twice and checks search, calculation and invalidation of pending approvals. [Windows checks](reports/validation.md) and [model evaluation commands](reports/release-evaluation.md#reproduce-the-run) are separate. The wheel includes the library and a synthetic fixture demo. Use the repository for the population data and tools.

[Documentation](docs/index.md) · [Operations](docs/operations.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [MIT code license](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)

World Bank WDI data and metadata are attributed under CC BY 4.0 with additional terms in the notices. Estimates can be revised. This project was developed with ChatGPT assistance.
