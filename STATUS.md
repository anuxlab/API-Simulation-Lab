# Status — Draft 2

## Verified
| Item | Evidence |
|---|---|
| Engine fidelity | E03 vs Erlang-C ratio 0.998–1.015 (10 seeds, **GitHub runner**); M/M/1 unit test; E24 drain time = theory |
| Workflows 00, 01, 02 | **Executed on GitHub** (user-supplied logs/artifacts): CI green, 13 experiments, 31/31 checks at `full` scale; audited → see wiki *Validation-Report-Run-1* |
| Levels 3–8 | Implemented; all checks pass at `standard` scale (3 seeds) and in the 50-experiment `quick` smoke (153 checks) in a dev sandbox |
| Mock API + stdlib load generator + twin (E34) | Run locally: throughput ≤2 % error, p50 ≤11.5 %, p95 ≤8.1 % |
| Security probe | Local: 7/8 weaknesses found in vulnerable mode, 0/8 in secure mode |
| Scale bench | 1 M requests ≈ 9 s, 16 MB RSS, mean −0.2 % vs theory (sandbox) |
| Report/README updater + audit tool | Tested on the user's real artifacts |

## NOT yet verified on GitHub (please run and send results)
* Workflows **03–07, 09, 12, 13** (simulation matrices) — expected to behave like 01/02.
* Workflow **08** (probe) and **10** (hybrid): the **k6** and **Locust** legs have never executed (parsing code is defensive; stdlib leg is validated).
* Workflow **11** (10 M requests) wall time on a runner.
* Wiki "Findings" pages for Levels 3–8 quote *development-run* numbers (3 seeds) until replaced by workflow outputs.

## Changes since Draft 1
Audit-driven fixes (E02, E05, E06, E07, E09, E10, E12, X01), reservoir trace sampling, gzip artefacts, plot fixes, p99.9, Levels 3–8, security & agentic packs, hybrid bench, scale bench, workflows 03–13, README, 30-page wiki, catalogue generator, audit tool.
Later corrections found by *reading the numbers*: X02 (backend latency shape), E18 (queue confound), S01 (accounting point), E31 (seasonal baseline), A-series modelling floors.
