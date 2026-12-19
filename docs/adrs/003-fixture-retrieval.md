# ADR 003: an honest offline dense baseline

Accepted. [Evaluation](../evaluation.md) · [License ledger](../data-and-licenses.md)

A guaranteed no-weights demo cannot silently claim a pretrained embedding model. The default
dense mode uses an original 1024-dimensional signed token-hash encoder and NumPy cosine search.
It exercises vector persistence, ranking and hybrid fusion while remaining explicitly lexical.

Learned CPU embeddings are a separate optional local safetensors path requiring a verified
checkpoint ledger and offline loading. No learned embedding score is reported without running
that profile. The cost is that the default three-mode comparison does not demonstrate semantic
retrieval quality. Its purpose is transparent engineering behavior and reproducible measurement.
