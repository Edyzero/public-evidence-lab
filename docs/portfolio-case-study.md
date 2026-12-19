# Engineering decisions

**Problem.** Analysts working with indicator definitions and population records need to know which source supports an explanation and how a number was calculated. An answer can be fluent while quietly substituting a rate for a count.

## Keep calculations inspectable

[Population intent parsing](../src/public_evidence_lab/population_query.py) identifies supported entities, years and operations. The structured path looks up the operands in SQLite. For India minus China in 2024, the signed difference is 41,960,791 people. Reversing the inputs changes the sign. The same record IDs make this easy to test. The tradeoff is a restricted set of supported queries and paraphrases.

## Give the model a bounded role

[LangGraph](../src/public_evidence_lab/agent.py) coordinates search, passage reads and a pause for approval. [The local adapter](../src/public_evidence_lab/local_model.py) accepts only retrieved source IDs for each requested fact. The backend resolves each claim to the source span and checks the current corpus revision. This keeps transcription errors out of the citation layer. A prompt can still misclassify a measure or overlook a caveat.

## Find out why an answer failed

The [regression analysis](../reports/release-evaluation.md) separates retrieval, generation and structured lookups. For one question on projection uncertainty, the correct passage was available, yet the assessment declined to answer. In another, an exact passage about total percentage change supported the wrong concept in the model's draft. Both errors require looking beyond retrieval rank. A second pass by the same model shares its blind spots.

The next experiment should measure independent claim support and question coverage on new questions written by people who have not seen these results. [The review workflow](independent-validation.md) records omissions, mismatched citations and status decisions separately.

## Scope and operation

The app serializes requests to protect a single local session store. [Queue and service measurements](../reports/operations.json) illustrate the cost. Approvals expire on restart, and each export requires review of the exact evidence and draft. A hosted service would need authentication, per-user isolation and capacity testing. This repository includes no hosted inference endpoint.

Development used ChatGPT assistance. Benchmark authorship and assistant-reviewed examples are declared with the results. No independent usage study or productivity claim is included.

[Run the demo](../README.md) · [Graph contract](architecture.md) · [Validation protocol](independent-validation.md)
