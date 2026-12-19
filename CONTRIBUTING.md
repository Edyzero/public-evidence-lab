# Contributing

[Documentation index](docs/index.md) · [Security](SECURITY.md)

Keep contributions original or document exact third-party rights before adding data or weights.
Never use employer/private source material. New code is proposed MIT; original fixtures are
proposed CC0-1.0. Preserve third-party notices separately. Do not put models, credentials,
indexes, caches, environments, logs or runtime exports in git.

Use Python 3.12, `uv sync --locked`, `ruff check .`, `pytest -q`,
`python tools/validate_docs.py`, `python tools/hygiene.py`, and `uv build --offline`.
CI declares Windows and Linux; local execution of one platform does not certify the other.
Dependency/action references must be actually resolved or checked against official sources.

Keep each node's responsibility and tool allowlist explicit. Update the matching architecture
diagram and contracts when changing graph edges. Add a meaningful regression test for a
behavioral or safety bug. Review changes to citation validation, budgets or approval carefully.
Do not enable a hidden fallback for unavailable requested profiles.

Tune only on development cases. Held-out labels must remain separate from application code and
generation prompts. Record failures and every measured profile separately. Changing a frozen
split after seeing results invalidates its held-out interpretation; author a new untouched split.
Never relabel cases solely to increase a metric.

Before publication, review the source-only archive, dependency inventory, licenses, generated
reports and hygiene scan. The scanner is heuristic and cannot identify every secret, proprietary
idea or legal issue. Commit, push, publication and deployment remain explicit maintainer actions.
