# Status — Draft 4 (project renamed: **API Simulation Lab**)

## Verified on GitHub-hosted runners
| Item | Evidence |
|---|---|
| Workflow 12 — 49 experiments, `full`, 10 seeds | 150/153 checks; 3 misses = fault-window dilution (fixed with `win_*` metrics) |
| Workflow 13 — E21 × 30 seeds | metastable failure in 30/30 seeds for 4 retry policies; budget + breaker 0.5 ± 0.24 s |
| Workflow 01 re-run incl. **X03** | X03 4/4 (shed 0 / 0 / 0 / 11.5 / 43.2 / 62.7 %); E01–E06, X01 reproduce Run 1 |
| Workflow 02 re-run | E10 queue-timeout variant 66.7 / 66.7 / 66.8 % per class |
| Workflow 14 — **E37** | 6/6; ceilings: shared-state 1 % good at ×32, sharded 78.6 %, shared-nothing 99.9 % |
| Workflow 10 re-run | de-synchronised Locust: 0 % shed at 300 rps (was 42.5 %); twin validates for all 3 tools (throughput ≤ 1.7 %) |
| Workflow 11 re-run | `tee` fix verified; 10 M = 119.5 s, 18 MB (1 M varies 6.05–8.79 s by runner) |
| Workflow 08 (×2 runs) | vulnerable 7/8, secure 0/8 both times |
| Reproducibility | 1,109 / 1,111 metric means bit-identical across independent runs |

## Fixed in this draft
* E34 calibrates to the **delivered** load (Locust under-delivers 11 % at 460–600 rps); Locust arrivals labelled Poisson.
* Trace sampling gets its own RNG: logging can no longer change results (E08 knee back to 504.8125) + regression test.
* Project renamed to **API Simulation Lab** (workflow 04 file renamed: **delete** the old `04-resilience-chaos.yml` from your repo).

## Verified locally only
* Regression gate: 28 unit/statistical/pattern tests + full quick smoke.

## Please run next
Workflow **04** under its new file name, then optionally **12** to refresh everything on the final commit.
