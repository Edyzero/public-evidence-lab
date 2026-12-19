# Third-party notices

[License ledger](docs/data-and-licenses.md) · [New code license](LICENSE)

The selected Python Tutorial chapter is from CPython **v3.12.8**, published by the Python
Software Foundation and contributors. Python documentation is subject to the PSF license
agreement; example code has the separately stated PSF/0BSD dual licensing option.

The original [release LICENSE](third_party/python-3.12.8/LICENSE),
[documentation license and incorporated-software notices](third_party/python-3.12.8/Doc_license.rst),
and [copyright notices](third_party/python-3.12.8/Doc_copyright.rst) are included unchanged.
Keep these with any redistribution of the sample or derived material.

Copyright © 2001-2023 Python Software Foundation. All rights reserved.
Copyright © 2000 BeOpen.com. All rights reserved.
Copyright © 1995-2000 Corporation for National Research Initiatives. All rights reserved.
Copyright © 1991-1995 Stichting Mathematisch Centrum. All rights reserved.

Changes: one chapter is selected from the release. Original source bytes are retained.
The indexed view converts underlined RST headings to section headings, normalizes whitespace
and Unicode, and splits text into bounded chunks. The material is not relicensed MIT or CC0.
No PSF endorsement is claimed.

Installed third-party Python packages remain separately licensed. They are resolved in
`uv.lock`, installed during setup, and not bundled in the source archive. The
[dependency inventory](reports/dependencies.json) records metadata and license-file hashes;
consult each original distribution's full notices before redistributing dependencies.

No third-party model weights, SQuAD, HotpotQA, Wikipedia excerpts or scikit-learn documentation
are included. Their permissions have not been inferred from repository software licenses.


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
See [population provenance](docs/population-demo.md).


Model updates: Built with Llama. The tested Llama 3.2 community license is retained in
third_party/llama3.2/LICENSE.txt and the exact installed digest in config/llama3.2-ledger.json.
MiniLM all-MiniLM-L6-v2 weights are Apache-2.0, with a separate embedding ledger and model card.
No generation/embedding weights or upstream training datasets are redistributed. Original
methodology notes explain project calculations; they are not official World Bank prose.

## World Bank indicator metadata

Three raw WDI metadata responses for SP.POP.TOTL, SP.POP.GROW and EN.POP.DNST are retained
in third_party/worldbank-methodology. Each response declares CC BY-4.0 and its license URL.
The manifest records source URLs, hashes, reference periods, retrieval timestamp and attribution.
Definitions, methodology and limitations are rendered as headed text with whitespace normalized; the original raw response is retained.
Publication dates are not supplied. World Bank and source contributors are credited; no endorsement.
License and additional terms: https://datacatalog.worldbank.org/public-licenses#cc-by


## Optional installed comparison model

DeepSeek-R1-Distill-Qwen-14B was compared locally using the installed Ollama deepseek-r1:14b
artifact. MIT license text is retained in third_party/deepseek-r1/LICENSE.txt; the Qwen base
is Apache-2.0. Exact installed digest and official source links are in
config/deepseek-r1-ledger.json. No weights are redistributed or downloaded by the demo.
