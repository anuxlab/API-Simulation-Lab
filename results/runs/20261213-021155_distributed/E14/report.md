# E14 — Heterogeneous instances (2/4/8/16 workers): capacity-blind vs capacity-aware routing

`level 3` · scale `standard` · seeds `5` · commit `dd7c6d11e95c` · simulator v0.1.0

## Hypothesis

Capacity-blind round-robin overloads the smallest instance; weighted/least-load/EWMA routing uses the fleet's full capacity.

## Expected outcome

rr goodput ≪ wrr/lc/ewma at 80% of total capacity.

## Results (mean ± 95% CI across seeds)

| variant | good_pct | p99_ms | timeout_pct | ok_pct | rejected_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|
| `rr` | 50.2 ± 0.0 | 131.8 ± 4.2 | 49.1 ± 0.0 | 50.5 ± 0.0 | 0.0 | 1.0 | 24.0k ± 129.9 |
| `wrr` | 100.0 ± 0.0 | 102.6 ± 1.1 | 0.0 | 100.0 ± 0.0 | 0.0 | 1.0 | 15.8 ± 2.2 |
| `lc` | 100.0 ± 0.0 | 93.3 ± 1.3 | 0.0 | 100.0 ± 0.0 | 0.0 | 1.0 | 2.6 ± 1.1 |
| `ewma` | 100.0 ± 0.0 | 96.0 ± 1.1 | 0.0 | 100.0 ± 0.0 | 0.0 | 1.0 | 5.8 ± 1.6 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | capacity-blind rr has ≥2× worse good% loss than wrr | rr 50% vs wrr 100% |
| ✅ | wrr / lc / ewma all serve >90% |  |

## Plots

![good_rps](ts_good_rps.svg)
![p99_ms](ts_p99_ms.svg)
![bar_good_pct.svg](bar_good_pct.svg)
![bar_p99_ms.svg](bar_p99_ms.svg)
![bar_timeout_pct.svg](bar_timeout_pct.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
