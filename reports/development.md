# Measured evaluation: development

Original synthetic fixture profile, not a public benchmark.

Corpus: `ca8d1dcf6fdcc3acc71159fe3c7976717eb1a2965159ef505a8463159c645f4b`

Code: `c77586b2830ea29a397a46892b6ee446f4fa56b9ebff6b2e4e6a0947fa8882e5`

Gold: `081a338f430964d5ff60c1c968fdb12c3796269fa491ec810314854a00718b2b`

Measured: 2026-11-30T02:36:02.866125+00:00

Hardware: {"machine":"AMD64","os":"Windows","processor":"AMD64 Family 25 Model 97 Stepping 2, AuthenticAMD","python":"3.12.16","release":"11"}

Settings: {"encoder":"original-token-hash-v1-1024","generation":"fixture-extractive","latency":"sequential; first dense query includes cache build; review excluded","rrf_k":60,"timeout_seconds":20,"top_k":5}

| Mode | Recall@5 | MRR@5 | EM | F1 | Abstention | Structural | Gold support | Retrieval ms | Total ms | Target |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| bm25 | 1.0000 (n=22) | 1.0000 (n=22) | 1.0000 (n=21) | 1.0000 (n=21) | 1.0000 (n=6) | 1.0000 (n=22) | 1.0000 (n=22) | 2.6826 (n=34) | 9.8534 (n=34) | PASS |
| dense | 1.0000 (n=22) | 1.0000 (n=22) | 1.0000 (n=21) | 1.0000 (n=21) | 1.0000 (n=6) | 1.0000 (n=22) | 1.0000 (n=22) | 23.9218 (n=34) | 30.7014 (n=34) | PASS |
| hybrid | 1.0000 (n=22) | 1.0000 (n=22) | 1.0000 (n=21) | 1.0000 (n=21) | 1.0000 (n=6) | 1.0000 (n=22) | 1.0000 (n=22) | 29.1972 (n=34) | 36.3381 (n=34) | PASS |

Latency values are measured means, not service guarantees. See paired JSON for samples,
failures, versions, and counters. The support oracle covers only authored exact facts.
Review wait and export are outside graph latency. Structural/safety tests are separate.

NOT_TESTED: real local generation, learned semantic embeddings, public benchmark scores.

[Metric definitions and limitations](../docs/evaluation.md)
