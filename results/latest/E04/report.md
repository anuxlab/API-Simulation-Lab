# E04 — Variable-rate traffic: ramp, sine wave, triangle

`level 1` · scale `full` · seeds `10` · commit `8d416ba9809f` · simulator v0.1.0

## Hypothesis

Latency tracks instantaneous load with hysteresis: the queue built while ρ>1 drains only after load falls below capacity.

## Expected outcome

Ramp and triangle profiles produce a queue peak that lags the load peak; a sine wave with mean utilisation 70% still breaks the SLO for a sizeable share of requests because each crest (>500 rps) leaves a backlog that drains slowly (hysteresis).

## Results (mean ± 95% CI across seeds)

| variant | p99_ms | max_queue | good_pct | ok_pct | rejected_pct | timeout_pct | attempts_per_req |
|---|---|---|---|---|---|---|---|
| `ramp_up` | 26.8k ± 298.3 | 21.3k ± 207.3 | 44.0 ± 1.0 | 86.1 ± 0.1 | 0.0 | 0.0 | 1.0 |
| `sine` | 2708.2 ± 109.0 | 1391.0 ± 56.4 | 48.8 ± 1.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 |
| `triangle` | 46.3k ± 274.5 | 23.2k ± 147.0 | 21.9 ± 0.7 | 98.3 ± 0.1 | 0.0 | 0.0 | 1.0 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | every profile builds a queue |  |
| ✅ | hysteresis: sine with only 70% mean utilisation still violates SLO for >10% of requests | 49% within SLO |

## Plots

![offered_rps](ts_offered_rps.svg)
![queue](ts_queue.svg)
![p99_ms](ts_p99_ms.svg)
![bar_p99_ms.svg](bar_p99_ms.svg)
![bar_max_queue.svg](bar_max_queue.svg)
![bar_good_pct.svg](bar_good_pct.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
