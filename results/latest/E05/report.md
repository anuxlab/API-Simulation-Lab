# E05 — Request-size variation and head-of-line blocking

`level 1` · scale `full` · seeds `10` · commit `8d416ba9809f` · simulator v0.1.0

## Hypothesis

At equal mean service demand, a size mix with rare very large requests inflates tail latency (head-of-line blocking); shortest-job-first lowers median latency but starves large jobs.

## Expected outcome

bimodal/pareto p99 ≫ uniform p99 at ρ=0.8; SJF cuts MEAN latency by ~25% (the large jobs wait) but leaves p99 essentially unchanged.

## Results (mean ± 95% CI across seeds)

| variant | p50_ms | p99_ms | mean_ms | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|
| `uniform_fifo` | 18.2 ± 0.2 | 98.7 ± 0.9 | 24.0 ± 0.2 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 33.4 ± 2.9 |
| `bimodal_fifo` | 13.5 ± 0.6 | 347.8 ± 9.7 | 36.1 ± 2.7 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 121.6 ± 16.9 |
| `bimodal_sjf` | 11.8 ± 0.5 | 369.4 ± 14.6 | 26.5 ± 1.1 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 62.4 ± 7.4 |
| `pareto_fifo` | 15.7 ± 0.4 | 215.7 ± 53.6 | 29.1 ± 2.7 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 103.7 ± 36.7 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | bimodal p99 > uniform p99 |  |
| ✅ | SJF lowers MEAN latency ≥15% vs FIFO | 27 vs 36 ms |
| ✅ | …but SJF does not fix the tail (p99 within ±15% of FIFO) |  |

## Plots

![p99_ms](ts_p99_ms.svg)
![bar_p50_ms.svg](bar_p50_ms.svg)
![bar_p99_ms.svg](bar_p99_ms.svg)
![bar_mean_ms.svg](bar_mean_ms.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
