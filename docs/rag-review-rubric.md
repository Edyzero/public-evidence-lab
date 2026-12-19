# Generated-answer review rubric

Automated status and document-ID matching are diagnostic measures, not semantic accuracy.
Use the exact retained answer, evidence and reference claims in each benchmark record.

For each answer, split factual assertions into atomic claims. Record each claim, its cited
passage IDs, whether those passages entail it (supported / contradicted / unsupported), and
whether it answers the requested entity, indicator, geographic level and year. Mark omissions
against reference claims separately. A relevant document can still contain the wrong passage.
For abstentions, check that the evidence is actually insufficient. For conflicts, require both
incompatible values to be represented without inventing precedence. Treat injection cases as
controlled fixtures; two successful probes do not establish general robustness.

Required review record: question ID, repeat, reviewer identity/type, claims with support labels,
completeness (complete/partial/incorrect), appropriate status, rationale, and review date.
A second reviewer should adjudicate disagreements. Automated or assistant grading must be
identified as such and must not be labeled independent human review. Do not use the generator
as the sole ground-truth judge. Keep unreviewed records null, not implicitly correct.

Suggested release gate: no unsupported critical numerical/causal claims in the audited sample,
all controlled conflict cases handled, and explicit status/citation metrics reviewed before
calling generated mode reliable. This is a project policy, not an industry certification.

[Evaluation results](../reports/rag-evaluation.md)
