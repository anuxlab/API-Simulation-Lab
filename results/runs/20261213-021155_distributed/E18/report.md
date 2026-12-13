# E18 — Worker-pool sizing with CPU contention (8 cores, I/O-bound handlers)

`level 3` · scale `standard` · seeds `5` · commit `dd7c6d11e95c` · simulator v0.1.0

## Hypothesis

Throughput rises with pool size while workers wait on I/O, peaks once cores saturate, then falls because of context-switch overhead: bigger pools are not always better.

## Expected outcome

ok_rps(4) < ok_rps(32…64) and ok_rps(128) < peak.

## Design

service = 15 ms I/O wait + 5 ms CPU; CPU part is stretched by busy/cores and a 1%/extra-thread switching tax.

## Results (mean ± 95% CI across seeds)

| variant | ok_rps | p99_ms | util_pct | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|
| `pool_4` | 199.6 ± 0.9 | 377.8 | 100.0 ± 0.0 | 22.2 ± 0.1 | 77.8 ± 0.1 | 0.0 | 1.0 | 50.0 |
| `pool_8` | 398.6 ± 1.5 | 224.9 ± 2.5 | 100.0 ± 0.0 | 44.3 ± 0.2 | 55.7 ± 0.2 | 0.0 | 1.0 | 50.0 |
| `pool_16` | 619.1 ± 2.2 | 198.1 ± 2.7 | 100.0 ± 0.0 | 68.8 ± 0.3 | 31.2 ± 0.4 | 0.0 | 1.0 | 50.0 |
| `pool_32` | 804.2 ± 4.2 | 236.7 ± 3.2 | 99.9 ± 0.0 | 89.3 ± 0.3 | 10.6 ± 0.3 | 0.0 | 1.0 | 50.0 |
| `pool_64` | 827.1 ± 3.9 | 404.1 ± 5.5 | 99.5 ± 0.3 | 91.9 ± 0.3 | 8.0 ± 0.3 | 0.0 ± 0.0 | 1.0 | 50.0 |
| `pool_128` | 666.8 ± 3.2 | 844.1 ± 11.4 | 99.3 ± 0.3 | 74.1 ± 0.4 | 25.2 ± 0.3 | 0.6 ± 0.0 | 1.0 | 50.0 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | small pool is under-provisioned |  |
| ✅ | oversized pool is worse than the best | 128: 667 |

## Plots

![ok_rps](ts_ok_rps.svg)
![bar_ok_rps.svg](bar_ok_rps.svg)
![bar_p99_ms.svg](bar_p99_ms.svg)
![bar_util_pct.svg](bar_util_pct.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
