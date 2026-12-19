# ADR 001: transactional SQLite and local vectors

Accepted for this educational implementation. [Architecture](../architecture.md)

The corpus is small and should run offline without a database service. SQLite FTS5 supplies
BM25 and transactional replacement of documents, chunks and revision metadata. Failed rebuilds
roll back. Content-hashed NumPy archives supply optional cosine search without pickle and are
bound to corpus/encoder identity. Rank fusion avoids pretending different raw scores share a scale.

Consequences: easy local inspection and reproducibility; no distributed scale, external search
service, or multi-writer vector coordination guarantees. The service serializes local requests.
