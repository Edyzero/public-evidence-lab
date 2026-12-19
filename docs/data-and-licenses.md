# Data, software and model rights

[Documentation index](index.md) · [Third-party notices](../THIRD_PARTY_NOTICES.md)

This repository uses public data and original fictional examples. No employer or private
material was used. ChatGPT assisted with development and is not part of the running application.

The [MIT license](../LICENSE) covers the code and project documentation. Original fixture data
is dedicated separately under [CC0-1.0](../LICENSE-FIXTURES). Third-party materials keep their
own licenses.

## License ledger

| Artifact | Version / identity | Rights and verification |
|---|---|---|
| New Python, HTML, JavaScript and docs | 0.1.0; code hashes in reports | MIT; [license](../LICENSE) |
| Original fictional documents and gold fixtures | original-v1; [frozen gold hash](../evaluation/frozen.json) | CC0-1.0; [dedication](../LICENSE-FIXTURES); newly authored |
| Original token-hash encoder | original-token-hash-v1-1024 | New MIT code; no downloaded model weights |
| Python Tutorial control-flow chapter | CPython tag v3.12.8 + exact SHA-256 | VERIFIED for this exact selected chapter; PSF-2.0 documentation terms; examples additionally dual licensed 0BSD |
| Python notices | Same tag + hashes | Full LICENSE, documentation license and copyright retained |
| Installed dependencies | Resolved versions in uv.lock | Installed metadata/license-file inventory; independent dependency licenses, not corpus rights |
| Generation checkpoint | Llama 3.2, digest in [ledger](../config/llama3.2-ledger.json) | Llama 3.2 Community License; weights not redistributed |
| Sentence embedding checkpoint | all-MiniLM-L6-v2, revision in [ledger](../config/minilm-ledger.json) | Apache-2.0; weights not redistributed |
| SQuAD 2.0 | No release selected or downloaded | LICENSE_UNVERIFIED; unavailable |
| HotpotQA | No release selected or downloaded | LICENSE_UNVERIFIED; optional future multi-hop profile unavailable |
| scikit-learn documentation | Not selected or downloaded | LICENSE_UNVERIFIED; unavailable |

The project license does not relicense Python, package dependencies or model weights.

## Exact Python sample

The original publisher is the Python Software Foundation and contributors. The original
artifact is [CPython v3.12.8 controlflow.rst](https://github.com/python/cpython/blob/v3.12.8/Doc/tutorial/controlflow.rst).
The [version-specific documentation license](https://github.com/python/cpython/blob/v3.12.8/Doc/license.rst)
explicitly covers documentation and separately states the example-code dual licensing.
The [copyright record](https://github.com/python/cpython/blob/v3.12.8/Doc/copyright.rst)
and complete [release license](https://github.com/python/cpython/blob/v3.12.8/LICENSE) are retained.

The selected chapter was inspected for separate copyright/license notices; none were found.
The documentation's incorporated-software notices were reviewed as separate notices, not as
an umbrella license for unrelated datasets. This review covers the selected Tutorial chapter,
not every file in CPython or arbitrary outbound links.

The [approved manifest](../src/public_evidence_lab/profiles/python-tutorial.json) records exact
URLs, publisher, release, byte sizes, SHA-256 hashes, retrieval timestamps, license source,
attribution, obligations, change summary and VERIFIED status. The
[fetch record](../third_party/python-3.12.8/fetch-record.json) records successful fetches on
2026-11-29 America/New_York (2026-11-30 UTC). Tags are pinned additionally by content hashes;
a moved tag produces a hash failure. A commit hash was not inferred or fabricated.

Keep all supplied copyright notices and license terms with redistributions, and retain a
brief change summary. Here the original bytes are unchanged; the indexed view converts RST
headings, normalizes whitespace, and chunks the text. No endorsement is claimed. The example
code's 0BSD option does not turn prose documentation into 0BSD or CC0.

## Reproducible acquisition

The setup-only command `evidence-lab acquire --allow-download` downloads precisely the four
manifest artifacts (one 40,828-byte chapter plus three notices). It rejects redirects, unexpected
URLs, excessive lengths and hash mismatches. No crawler or arbitrary-URL tool exists.
`evidence-lab rebuild --profile python-tutorial` verifies all cached artifacts again before indexing.
The original public sample and notices are also retained under `third_party/python-3.12.8`.
The fixture corpus remains the default and is not silently substituted into public evaluation.

## Other QA datasets and models

No SQuAD or HotpotQA annotations or Wikipedia excerpts are redistributed. A future SQuAD 2.0
profile must verify exact release annotation rights and underlying context-text rights,
preserve article-relative unanswerability scope and official splits, and retain required
attribution/share-alike terms for excerpts or derivatives. A software repository license is
insufficient evidence. HotpotQA has the same independent review requirement and remains optional.

Model setup requires a user-reviewed ledger with original publisher URL, exact revision,
content digest, retrieval date, license identifier/source, attribution and redistribution terms.
Generation and embedding ledgers are separate. The software checks completeness and content
identity; it cannot certify the correctness of a person's legal review. No checkpoint license
is guessed from the runtime's software license. See [operations](operations.md) for the local-only path.

The [dependency inventory](../reports/dependencies.json) records installed package metadata,
license-file hashes and resolved distribution references. It is not a comprehensive transitive
license audit or vulnerability audit. Dependencies themselves are not vendored in the release archive.


## Public developer onboarding profile

The pinned Python 3.12.8 Tutorial profile now includes controlflow, datastructures,
errors, modules, and inputoutput. Each original RST artifact has its own URL, retrieval
time, byte count, and SHA-256 in the acquisition manifest. PSF-2.0 covers documentation;
code examples also offer 0BSD. All original license and copyright notices are retained.
The normalized indexed view converts headings and whitespace; original bytes remain intact.
Run `python tools/public_demo.py` from the repository for the isolated public index and
loopback evidence-inspection UI on port 8766. No model weights or public QA labels are included.


World Bank population profile: CC BY 4.0 with World Bank additional terms;
UN Population Division, NSOs, Eurostat and UN Statistics Division credited upstream.
Selected observations and labelled derived arithmetic; no endorsement.
See [population provenance](population-demo.md).


Model updates: Built with Llama. The tested Llama 3.2 community license is retained in
third_party/llama3.2/LICENSE.txt and the exact installed digest in config/llama3.2-ledger.json.
MiniLM all-MiniLM-L6-v2 weights are Apache-2.0, with a separate embedding ledger and model card.
No generation/embedding weights or upstream training datasets are redistributed. Original
methodology notes explain project calculations; they are not official World Bank prose.
