# Public Evidence Lab

[![Offline checks](https://github.com/Edyzero/public-evidence-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/Edyzero/public-evidence-lab/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-316895)](pyproject.toml)

**How many more people lived in India than China in 2024?** The bundled World Bank estimates give a difference of **41,960,791 people**. The app shows both source records and the calculation, `1,450,935,791 − 1,408,975,000`. Ask how population density is defined and the app takes a different path. It retrieves methodology passages and lets a local LLM draft an explanation with a citation for each claim.

![The answer, the subtraction behind it, and the two World Bank records it cites](docs/assets/population-comparison.png)

The population demo combines **Python, FastAPI, LangGraph, SQLite, BM25, MiniLM and Ollama**. An analyst can inspect the exact evidence, review the draft and export a JSON or Markdown brief. The [filing explorer](#try-the-filing-explorer) adds a second domain with reader and editor roles.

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

## Try the filing explorer

Search nine fiscal-year records from the 2024 Form 10-K statements of [Apple](https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm), [Microsoft](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm) and [Alphabet](https://www.sec.gov/Archives/edgar/data/1652044/000165204425000014/goog-20241231.htm). The [transcription](src/public_evidence_lab/filings.py) covers sales or revenue, R&D and net income in USD millions. Check each company's fiscal year end before comparing figures.

From the synced checkout, set `LAB_READER` and `LAB_EDITOR` to distinct local passwords of at least 16 characters. In Bash you can enter them without echoing them.

```bash
read -rs -p 'Reader password ' LAB_READER && echo
read -rs -p 'Editor password ' LAB_EDITOR && echo
export LAB_READER LAB_EDITOR
uv run --no-sync python tools/filings_demo.py
```

Open [the explorer](http://127.0.0.1:8767) as `editor`. Follow a result to EDGAR, load the history for `note-revenue` and save a note about period ends. Save a correction and search for it. The index replaces only that note's current text. A stale edit is rejected and earlier versions stay readable. Sign in as `reader` in a separate browser profile to inspect history. Both accounts can search. Neither can edit a filing through the app.

The explorer runs separately from the population demo. It retrieves passages without generating answers. Dense retrieval defaults to token hashing. After the MiniLM setup below, pass `--model models/all-MiniLM-L6-v2` to use the learned encoder.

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

The [retained run](reports/release-regression.json) used 60 previously inspected, assistant-authored questions twice. A match means the system returned the expected `OK`, `ABSTAIN` or `CONFLICT` status. **These counts measure routing and response behavior.** The separate review below examines factual accuracy on a subset.

| Execution path | Expected status matched | What was tested |
| --- | ---: | --- |
| Local model pipeline | 72 / 88 | 60 of 76 answerable attempts received an answer. All 12 unsupported attempts were refused. |
| Structured route | 28 / 28 | 12 answerable lookups and 16 unsupported attempts |
| Conflict rule | 4 / 4 | Two controlled conflict questions repeated twice |
| **Combined** | **104 / 120** | **16 false refusals, zero execution errors** |

The [earlier system](reports/grounding-evaluation.md) matched 106/120 with four execution failures and ten false refusals. The revised draft checks eliminated execution failures in this run and increased refusals. In one case, the model still confused percentage change with a population count. The [four-case audit](reports/release-evaluation.md) explains what happened and how to reproduce it. Independent human validation remains open.

### Did the answers hold up?

A [single assistant review](reports/quality-review.json) covered the first attempt for all 38 answerable model questions. Eight received no answer. Of the 30 returned, 27 were judged correct, one incorrect and two indeterminate. **Only 17 of 38 attempts were complete.** The reviewer found support for 29 of 33 claims in the cited passages. These judgments used visible references and have no independent human confirmation. [Score breakdown](reports/quality-summary.json) · [Protocol for two human reviewers](docs/independent-validation.md)

### Did learned retrieval help?

BM25 found every required document within five passages on all 50 questions. Adding a reranker lost two cases against that baseline.

| Method | Relevant first passage | All required documents in top five |
|---|---:|---:|
| BM25 | 47 / 50 | 50 / 50 |
| MiniLM | 46 / 50 | 47 / 50 |
| Hybrid rank fusion with a lexical first hit | 47 / 50 | 49 / 50 |
| Hybrid plus word and phrase reranking | 47 / 50 | 48 / 50 |

The [paired comparison](reports/retrieval-comparison.json) uses 38 population questions and 12 [filing questions](evaluation/filings-retrieval.json) over 239 base documents plus case-specific fixtures. Reranking scores the first 20 hybrid results. The measure checks document IDs only. A relevant document can contain many passages that fail to answer the question. The small, inspected question set includes exact names and dates, so I would keep BM25 as the baseline and test unfamiliar paraphrases next.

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

After the MiniLM setup, reproduce the retrieval comparison and recompute the assistant scores from the recorded judgments. Use fresh output paths.

```sh
mkdir -p state
uv run --no-sync python tools/compare_retrieval.py --output state/comparison.json
uv run --no-sync python tools/grade_claims.py --run reports/release-regression.json --reviews reports/quality-review.json --output state/quality.json
```

The offline checks need no model.

```sh
uv run --no-sync ruff check .
uv run --no-sync pytest -q -m "not local_model"
uv run --no-sync python tools/smoke_demo.py
```

[CI](.github/workflows/ci.yml) exercises Windows, Ubuntu and a Linux container with external networking disabled at test time. The smoke test starts the server twice and checks search, calculation and invalidation of pending approvals. [Windows checks](reports/validation.md) and [model evaluation commands](reports/release-evaluation.md#reproduce-the-run) are separate. The wheel includes the library and a synthetic fixture demo. Use the repository for the population data and tools.

[Documentation](docs/index.md) · [Operations](docs/operations.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [MIT code license](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)

World Bank WDI data and metadata are attributed under CC BY 4.0 with additional terms in the notices. Estimates can be revised. This project was developed with ChatGPT assistance.
