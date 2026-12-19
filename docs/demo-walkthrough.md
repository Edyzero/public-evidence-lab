# Demo walkthrough

[README](../README.md) · [Documentation index](index.md)

A five-minute tour. Steps 1 to 3 need no model. Steps 4 and 5 need the
[optional local model](../README.md#enable-local-generation-and-learned-retrieval).

1. **Compare two numbers.** Ask `Compare China and India in 2024`. The answer shows both
   source records and the subtraction. Swap the countries and the sign flips.
2. **Ask for growth.** Ask `Japan population growth 2010 2020`. The result is total change
   over the period, with the formula and both operands cited.
3. **Ask for something the data does not have.** Ask for the population in 2099, or a
   population density figure. The app returns `ABSTAIN`. A definition of density is in the
   corpus, but a definition is not a measurement.
4. **Ask for an explanation.** Switch to local-model mode and ask `How do population total
   and population density differ?` Each generated claim links to the passage it cites. The
   model sometimes declines a question it could answer.
5. **Review and export.** Approval is a separate step from generation. It applies to the
   exact answer, citations and corpus version on screen. Export then writes JSON and Markdown.

Afterwards, read [four real attempts](../reports/release-evaluation.md#inspect-four-attempts),
including one where every citation resolves and the claim is still wrong.

## Design choices worth asking about

- Exact arithmetic bypasses retrieval. A language model is never asked to recall or compute a figure.
- A quote can be exact and still support the wrong claim, so citation checks alone are not enough.
- A second pass by the same model is not an independent review. It shares the same blind spots.
- Citations are tied to a corpus version and stop being valid when the corpus changes.

This is a local, single-user prototype. It is not hosted, and it has not been validated by
independent reviewers.
