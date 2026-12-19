# Actual delivery checks

Overall: **PASS**

Platform: Windows; Python 3.12.16; 2026-12-01T07:36:06.915486+00:00

Pytest counters: `{"errors": "0", "failures": "0", "skipped": "1", "tests": "186", "time": "7.471"}`

| Check | Outcome | Seconds |
|---|---|---:|
| lint | PASS | 0.081 |
| offline_tests | PASS | 8.937 |
| package_build | PASS | 1.753 |
| docs | PASS | 1.163 |
| hygiene | PASS | 0.188 |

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
