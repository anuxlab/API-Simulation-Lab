# E15 — Microservice fan-out: tail-latency amplification and hedged requests

`level 3` · scale `standard` · seeds `5` · commit `dd7c6d11e95c` · simulator v0.1.0

## Hypothesis

A request that waits for N parallel sub-calls inherits the max of N latencies; p99 grows with N even when every leaf is healthy. Hedging the slowest calls recovers most of the loss at small extra load.

## Expected outcome

p99(N=50) ≫ p99(N=1); hedged N=20 p99 < unhedged N=20 p99.

## Results (mean ± 95% CI across seeds)

| variant | p99_ms | p50_ms | leaf_calls_per_req | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|
| `n1` | 70.5 ± 4.0 | 7.5 ± 0.1 | 1.0 ± 0.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 0.0 |
| `n5` | 130.2 ± 3.5 | 20.9 ± 0.4 | 5.0 ± 0.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 0.0 |
| `n20` | 199.8 ± 9.4 | 41.8 ± 0.9 | 20.0 ± 0.0 | 99.9 ± 0.0 | 0.0 | 0.0 | 1.0 | 0.0 |
| `n50` | 259.5 ± 15.1 | 63.6 | 50.0 ± 0.0 | 99.9 ± 0.0 | 0.0 | 0.0 | 1.0 | 0.0 |
| `n20_hedged_30ms` | 68.3 ± 2.3 | 35.1 | 21.2 ± 0.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 0.0 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | p99 grows with fan-out |  |
| ✅ | hedging cuts p99 at N=20 | 68 vs 200 ms |

## Plots

![p99_ms](ts_p99_ms.svg)
![bar_p99_ms.svg](bar_p99_ms.svg)
![bar_p50_ms.svg](bar_p50_ms.svg)
![bar_leaf_calls_per_req.svg](bar_leaf_calls_per_req.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
