# Actual delivery checks

Overall: **PASS**

Platform: Windows; Python 3.12.16; 2026-12-01T08:18:19.876620+00:00

Pytest counters: `{"errors": "0", "failures": "0", "skipped": "1", "tests": "210", "time": "9.490"}`

| Check | Outcome | Seconds |
|---|---|---:|
| lint | PASS | 0.082 |
| offline_tests | PASS | 11.158 |
| package_build | PASS | 1.923 |
| docs | PASS | 1.215 |
| hygiene | PASS | 0.238 |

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
