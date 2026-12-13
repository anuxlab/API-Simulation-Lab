# X01 — Open-loop vs closed-loop load generation under overload

`level 1` · scale `full` · seeds `10` · commit `8d416ba9809f` · simulator v0.1.0

## Hypothesis

A closed-loop generator self-throttles (coordinated omission) and hides overload; an open-loop generator keeps arriving and exposes it.

## Expected outcome

At the same nominal demand (750 rps), open-loop shows unbounded queue growth and SLO collapse; closed-loop plateaus at capacity with bounded latency.

## Results (mean ± 95% CI across seeds)

| variant | p99_ms | good_pct | max_queue | ok_pct | rejected_pct | timeout_pct | attempts_per_req |
|---|---|---|---|---|---|---|---|
| `open_750rps` | 79.0k ± 468.5 | 0.4 ± 0.0 | 59.9k ± 255.7 | 66.7 ± 0.1 | 0.0 | 0.0 | 1.0 |
| `closed_750users_think1s` | 650.0 ± 6.4 | 51.5 ± 2.6 | 431.0 ± 14.7 | 99.8 ± 0.0 | 0.0 | 0.0 | 1.0 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | open-loop p99 ≫ closed-loop p99 |  |
| ✅ | closed-loop queue bounded by #users |  |
| ✅ | coordinated omission: throughput looks identical (±2%) although latency differs 100× | a throughput-only dashboard cannot tell the two apart |

## Plots

![p99_ms](ts_p99_ms.svg)
![queue](ts_queue.svg)
![bar_p99_ms.svg](bar_p99_ms.svg)
![bar_good_pct.svg](bar_good_pct.svg)
![bar_max_queue.svg](bar_max_queue.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
