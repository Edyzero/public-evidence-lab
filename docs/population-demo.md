# Population provenance and RAG walkthrough

## Dataset and rights

World Bank World Development Indicators, indicator SP.POP.TOTL (Population, total).
Official indicator: https://data.worldbank.org/indicator/SP.POP.TOTL
License: CC BY 4.0, https://creativecommons.org/licenses/by/4.0/
Additional World Bank terms: https://datacatalog.worldbank.org/public-licenses
Underlying sources credited by the indicator include UN Population Division, national
statistical offices, Eurostat and UN Statistics Division. No endorsement is implied.

The bundled JSON contains 225 observations: eight countries and World, 2000–2024.
World is an aggregate and must not be added to country totals. Values are annual population
estimates in people, not live counts or forecasts. This is not a complete world ranking.
The source metadata reports last update 2026-11-11. The snapshot was retrieved 2026-11-30;
its exact query URL, bytes and SHA-256 are in
[the rights manifest](../third_party/worldbank-population/manifest.json).
The live API can revise historical values. Offline builds verify the retained snapshot.

Changes: selected API slice, normalized fact text, two original explanatory notes; arithmetic is computed per request. Original API bytes are retained. Derived facts include raw
operands and formulas; percentage growth is rounded to two decimals and is total period
change, not an annual rate. All nine 2000 and 2024 endpoint pairs are present in this slice.

## RAG behavior

Run `python tools/population_demo.py`. The isolated state/population-demo index contains
227 short documents. The existing bounded graph executes real search_corpus/read_chunk
calls, extracts matching numeric facts, validates exact citation membership/offsets/revision,
and pauses for human review. Answers cannot be exported before approval. Evidence and
source links remain inspectable. No LLM, model download, or runtime internet is needed.

Supported examples: `India population 2024`, `Nigeria population growth 2000 2024`,
`India China population difference 2024`. Unsupported causes, projections and unrepresented
years abstain. The intent parser has a constrained vocabulary; it is not a general SQL agent. Country aliases
and alternative year pairs are supported; every arithmetic operand is cited.
Local-model generation remains an optional separately configured mode, tested in two development examples, not a general accuracy benchmark.

## Validation

Ten public-profile tests cover numeric totals, a comparison, growth arithmetic, exact
citations, absent years, unsupported causal questions, tamper rejection, and review/export.
They are development/integration checks, not a frozen held-out public benchmark. Synthetic
benchmark results remain separately labelled. See [validation](../reports/validation.md).

[README](../README.md) · [Documentation index](index.md)
