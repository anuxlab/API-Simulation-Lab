# E22 — Circuit breakers during a 30 s hard outage and a cold-start restart

`level 4` · scale `full` · seeds `10` · commit `d91fbb3f7b96` · simulator v0.1.0

## Hypothesis

A breaker fails fast (protecting clients and the backend) and its half-open probing re-admits traffic gradually; its open-duration is a trade-off between protection and recovery speed.

## Expected outcome

With a breaker: far fewer calls reach the dead backend, failures return in ~0 ms; an overly long open window delays recovery after the backend is healthy again.

## Results (mean ± 95% CI across seeds)

| variant | backend_calls_in_outage | fail_p50_ms | recovery_s | good_pct | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|---|
| `no_breaker_retry3` | 35.8k ± 235.2 | 167.4 ± 0.7 | 1.9 ± 0.2 | 89.2 ± 0.1 | 89.3 ± 0.1 | 1.9 ± 0.1 | 0.6 ± 0.0 | 1.2 ± 0.0 | 200.0 |
| `breaker_open1s` | 66.9 ± 2.2 | 0.0 | 0.0 | 90.4 ± 0.1 | 90.4 ± 0.1 | 0.0 ± 0.0 | 0.0 ± 0.0 | 0.9 ± 0.0 | 200.0 |
| `breaker_open5s` | 33.0 ± 1.0 | 0.0 | 3.4 ± 0.4 | 88.6 ± 0.1 | 88.6 ± 0.1 | 0.0 ± 0.0 | 0.0 ± 0.0 | 0.9 ± 0.0 | 200.0 |
| `breaker_open30s` | 26.0 ± 0.8 | 0.0 | 21.5 ± 0.4 | 83.2 ± 0.1 | 83.2 ± 0.1 | 0.0 ± 0.0 | 0.0 ± 0.0 | 0.8 ± 0.0 | 199.9 ± 0.2 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | breaker cuts calls to the dead backend ≥3× | 35758 vs 33 |
| ✅ | breaker fails faster (p50 failure latency) |  |
| ✅ | too-long open window slows recovery | 22s vs 3s |

## Plots

![attempts_rps](ts_attempts_rps.svg)
![ok_rps](ts_ok_rps.svg)
![p99_ms](ts_p99_ms.svg)
![bar_backend_calls_in_outage.svg](bar_backend_calls_in_outage.svg)
![bar_fail_p50_ms.svg](bar_fail_p50_ms.svg)
![bar_recovery_s.svg](bar_recovery_s.svg)
![bar_good_pct.svg](bar_good_pct.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
