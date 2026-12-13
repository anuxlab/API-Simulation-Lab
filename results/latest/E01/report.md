# E01 — Sequential requests (closed loop, 1 client)

`level 1` · scale `full` · seeds `10` · commit `8d416ba9809f` · simulator v0.1.0

## Hypothesis

A single client issuing back-to-back requests experiences latency equal to service time and throughput equal to 1/service-time; no queueing occurs.

## Expected outcome

ok_rps ≈ 1/mean_service (50 rps for 20 ms); p50≈service time; max_queue = 0.

## Design

Closed loop with N=1 and zero think time; the server has 1 worker.

## Results (mean ± 95% CI across seeds)

| variant | ok_rps | p50_ms | p99_ms | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|
| `const_20ms` | 50.0 | 20.2 | 20.2 | 100.0 | 0.0 | 0.0 | 1.0 | 0.0 |
| `exp_20ms` | 50.1 ± 0.4 | 13.8 ± 0.2 | 91.9 ± 1.4 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 0.0 |
| `lognormal_20ms` | 50.7 ± 0.5 | 11.0 ± 0.1 | 134.3 ± 5.3 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 0.0 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | throughput ≈ 1/service time (50 rps ±8%) for const | 50.0 rps |
| ✅ | no queueing with 1 client | max_queue=0 |
| ✅ | heavier-tail dist has larger p99 than const |  |

## Plots

![ok_rps](ts_ok_rps.svg)
![p99_ms](ts_p99_ms.svg)
![bar_ok_rps.svg](bar_ok_rps.svg)
![bar_p50_ms.svg](bar_p50_ms.svg)
![bar_p99_ms.svg](bar_p99_ms.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
