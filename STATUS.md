# Status — Draft 3

## Verified on GitHub-hosted runners (from the uploaded artifacts)
| Item | Evidence |
|---|---|
| Workflow 12 — all 49 experiments at `full` scale, 10 seeds | 150/153 checks; 3 failures = fault-window dilution (fixed: `win_*` metrics) |
| Workflow 13 — E21 × 30 seeds | metastable failure in 30/30 seeds for 4 retry policies; budget+breaker 0.5 ± 0.24 s |
| Workflows 04/05/09 | consistent with workflow 12 |
| Workflow 08 — probe | vulnerable 7/8, secure 0/8 |
| Workflow 10 — real load | stdlib & k6 agree; Locust diverges (phase-locked arrivals) → generator de-synchronised |
| Workflow 11 — scale | jobs marked failed by a `tee` path bug (fixed); data valid: 10 M requests = 115.7 s, 17.8 MB |
| Runner speed | ≈ same as the dev sandbox for single-thread CPU work (earlier "several times faster" claim retracted) |

## Verified locally only (first GitHub execution pending)
* X03 (arrival burstiness), E37 (USL growth/cost), workflow 14, de-synchronised `locustfile.py`, arrival-aware E34, `usl_fit`, `examples/patterns.py` (12 tests).
* Regression gate: 27 unit tests + full quick smoke = **164 checks, 0 failures**.

## New in Draft 3
Wiki: Case-Studies (10 incidents from primary sources), Design-Patterns, Visual-Gallery (24 figures), Scaling-Economics-and-Research-Problems, Validation-Report-Run-2, Results-Full-Scale (auto-generated); Findings pages refreshed with authoritative numbers.
Code: window metrics, X03, E37, patterns + tests, USL fit, figure & results-page generators, workflow 14, workflow 11 fix.

## Please run next
Workflows **01** (X03), **14** (E37), **10** (Locust re-test), **11** (verify the fix), then send results.
