# Five-minute employer demonstration

1. Start the population demo with the verified local model and MiniLM flags from the README.
2. In numeric mode ask `How many people lived in India in 2024?` and inspect its exact source.
3. Ask `Japan population growth 2010 2020`; show the computed formula and both operand citations.
4. Switch to local-model mode and ask what total period percentage population change means.
   Show real generated prose, retrieved methodology evidence, and the bounded tool trace.
5. Demonstrate that approval is separate from generation; export a report only after reviewing it.
6. Show the measured BM25/dense/hybrid comparison and explain why structured data uses exact
   retrieval and arithmetic rather than asking a language model to calculate from memory.

The portfolio claim is a tested local RAG and structured-analysis prototype with explicit
provenance, bounded tools, and regression evidence. It is not production-ready or broadly validated.
Source ZIP includes data/tools; model weights require separately authorized setup and are omitted.

[README](../README.md) · [Results](../reports/population-evaluation.md)
