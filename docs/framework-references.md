# Framework API verification

[Documentation index](index.md)

Public official references consulted during the 2026-11-29 build; installed APIs were also
exercised by the fixture suite. These are research references, not indexed corpus documents.
Exact installed versions and package artifact hashes are in `uv.lock` and the dependency inventory.

- [LangGraph interrupts and persistence](https://docs.langchain.com/oss/python/langgraph/interrupts):
  checkpointed pause/resume, `StateGraph`, conditional edges and checkpointer integration.
  The implementation uses a static interrupt before its review node and resumes with `invoke(None)`.
- [LangGraph memory/checkpoint documentation](https://github.com/langchain-ai/docs/blob/main/src/oss/python/langgraph/add-memory.mdx):
  `InMemorySaver` supplied when compiling the graph; UUID thread configuration.
- [FastAPI request bodies](https://fastapi.tiangolo.com/tutorial/body/): Pydantic models as
  validated JSON request contracts. Tested against the resolved FastAPI/Pydantic versions.
- [Ollama chat API](https://docs.ollama.com/api/chat): local `/api/chat`, nonstreaming messages,
  JSON schema format and deterministic sampling options. Exercised with Llama 3.2; see the [evaluation](../reports/release-evaluation.md).
- [SentenceTransformer constructor](https://sbert.net/docs/package_reference/sentence_transformer/model.html):
  local paths, CPU, `local_files_only`, `trust_remote_code` and model kwargs.
  Exercised with all-MiniLM-L6-v2 from a verified local directory.
- [actions/checkout](https://github.com/actions/checkout) and
  [actions/setup-python](https://github.com/actions/setup-python): official READMEs confirmed
  the `@v7` references used in CI. These are verified major tags, not immutable invented SHAs.

No reference-page code was copied into this project. The newly written implementation and
tests are the authority for what this delivery actually does; untested optional paths remain
explicitly labeled.
