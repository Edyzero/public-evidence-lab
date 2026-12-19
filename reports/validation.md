# Actual delivery checks

Overall: **PASS**

Platform: Windows; Python 3.12.16; 2026-12-19T03:12:11.946496+00:00

Pytest counters: `{"errors": "0", "failures": "0", "skipped": "1", "tests": "222", "time": "9.225"}`

| Check | Outcome | Seconds |
|---|---|---:|
| lint | PASS | 0.087 |
| offline_tests | PASS | 10.851 |
| package_build | PASS | 5.037 |
| docs | PASS | 1.277 |
| hygiene | PASS | 0.298 |

[Machine-readable commands and actual output](validation.json)

NOT_TESTED here: hosted GitHub CI and broad model-quality generalization.
Local model and learned-encoder results are recorded separately;
the offline suite skips inference.

Offline tests prohibit application socket connections. Windows asyncio's internal
stdlib socket-pair creation is the sole fixture exception. The test run required
an execution environment allowing that loopback primitive.

JUnit local paths and hostname are redacted; test counts and timings are unchanged.
Hygiene scanning covers generated release files only and is heuristic, not a secrecy,
security, licensing, or production-readiness certification.

[Documentation index](../docs/index.md)
