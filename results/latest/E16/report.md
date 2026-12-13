# E16 — Shared-database bottleneck: scaling app replicas does not scale throughput

`level 3` · scale `standard` · seeds `5` · commit `dd7c6d11e95c` · simulator v0.1.0

## Hypothesis

When app instances share a fixed-capacity database, throughput rises with replicas only until the DB saturates; beyond that more replicas add queueing, not capacity.

## Expected outcome

ok_rps plateaus near DB capacity (500 rps) for 4 and 8 replicas; doubling DB capacity lifts the plateau.

## Results (mean ± 95% CI across seeds)

| variant | ok_rps | good_rps | p99_ms | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|
| `app_x1` | 159.6 ± 0.3 | 159.5 ± 0.3 | 442.6 ± 0.0 | 20.0 ± 0.1 | 80.0 ± 0.1 | 0.0 | 1.0 | 50.0 |
| `app_x2` | 319.3 ± 1.2 | 319.2 ± 1.2 | 442.6 ± 0.0 | 39.9 ± 0.2 | 60.0 ± 0.2 | 0.0 | 1.0 | 50.0 |
| `app_x4` | 496.9 ± 1.3 | 463.9 ± 2.8 | 546.0 ± 7.3 | 62.2 ± 0.3 | 37.6 ± 0.3 | 0.0 | 1.0 | 50.0 |
| `app_x8` | 497.8 ± 1.4 | 5.4 ± 1.0 | 996.8 ± 0.0 | 62.3 ± 0.3 | 37.3 ± 0.3 | 0.0 | 1.0 | 50.0 |
| `app_x8_db2x` | 799.4 ± 2.7 | 799.4 ± 2.7 | 99.8 ± 1.1 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 6.8 ± 1.0 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | scaling stops helping: x8 within 15% of x4 |  |
| ✅ | plateau ≈ DB capacity (400–560 rps) | 498 rps |
| ✅ | bigger DB lifts the ceiling |  |

## Plots

![ok_rps](ts_ok_rps.svg)
![queue](ts_queue.svg)
![bar_ok_rps.svg](bar_ok_rps.svg)
![bar_good_rps.svg](bar_good_rps.svg)
![bar_p99_ms.svg](bar_p99_ms.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
