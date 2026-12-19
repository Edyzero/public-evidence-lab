# Documentation map

- [Current RAG results and failure analysis](../reports/release-evaluation.md)
- [Independent evaluation workflow](independent-validation.md)

- [README and quickstart](../README.md): setup and one-command demo.
- [Architecture](architecture.md): actual modules, graph, typed state, node contracts and limits.
- [Data and licenses](data-and-licenses.md): fixture rights, public manifest, software and model records.
- [Evaluation](evaluation.md): frozen splits, exact metrics, observed runs and interpretation.
- [Operations](operations.md): commands, review/export, local model opt-in, recovery.
- [Security](../SECURITY.md): trust boundaries and limits.
- [Framework references](framework-references.md): official APIs checked during the build.
- [Contributing](../CONTRIBUTING.md): changes, verification and release review.
- [ADR 001](adrs/001-local-storage.md): atomic SQLite snapshots and local vectors.
- [ADR 002](adrs/002-controller-and-review.md): distinct controllers and same-process review.
- [ADR 003](adrs/003-fixture-retrieval.md): guaranteed offline retrieval comparison.
- [Development measurements](../reports/development.md) and [held-out measurements](../reports/heldout.md).
- [Delivery checks](../reports/validation.md): actual checks and unavailable integrations.

Examples use the World Bank snapshot, original synthetic fixtures and a separate Python Tutorial sample.

- [Employer demonstration](employer-demo.md)


World Bank population profile: CC BY 4.0 with World Bank additional terms;
UN Population Division, NSOs, Eurostat and UN Statistics Division credited upstream.
Selected observations and labelled derived arithmetic; no endorsement.
See [population provenance](population-demo.md).

[Portfolio case study](portfolio-case-study.md) · [Generated-answer rubric](rag-review-rubric.md) · [User-test protocol](user-test-protocol.md)
