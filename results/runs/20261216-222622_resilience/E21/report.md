# E21 — Retry amplification & metastable failure: 30 s capacity dip at ρ=0.8 (headline experiment)

`level 4` · scale `full` · seeds `10` · commit `d91fbb3f7b96` · simulator v0.1.0

## Hypothesis

Aggressive retries during a transient capacity dip multiply offered load, create zombie work and can leave the system overloaded *after* the trigger is gone (metastable failure). Backoff + jitter helps; retry budgets and circuit breakers prevent amplification.

## Expected outcome

immediate retries: highest attempts/request and worst (possibly infinite) recovery; no-retry recovers by draining; budget(+breaker) variants bound amplification (≤≈1.1×) and recover quickest.

## Design

Naive server: unbounded FIFO queue, no deadline propagation (worst realistic case). Capacity 500→250 rps for t∈[20,50).

## Results (mean ± 95% CI across seeds)

| variant | attempts_per_req | peak_attempts_rps | recovery_s | good_pct | ok_pct | rejected_pct | timeout_pct | max_queue |
|---|---|---|---|---|---|---|---|---|
| `none` | 1.0 | 465.0 ± 7.1 | 42.3 ± 2.2 | 85.1 ± 0.5 | 85.1 ± 0.5 | 0.0 | 14.9 ± 0.5 | 4462.6 ± 123.5 |
| `immediate_x3` | 3.9 ± 0.0 | 1757.4 ± 16.9 | ∞ (never) | 4.3 ± 0.0 | 4.3 ± 0.0 | 0.0 | 95.2 ± 0.0 | 511.5k ± 906.5 |
| `fixed100ms_x3` | 3.9 ± 0.0 | 1748.8 ± 13.9 | ∞ (never) | 4.3 ± 0.0 | 4.3 ± 0.0 | 0.0 | 95.2 ± 0.0 | 511.3k ± 903.0 |
| `exp_x4` | 4.8 ± 0.0 | 2145.9 ± 17.2 | ∞ (never) | 4.3 ± 0.0 | 4.3 ± 0.0 | 0.0 | 94.8 ± 0.0 | 693.4k ± 1099.2 |
| `expjitter_x4` | 4.8 ± 0.0 | 2157.1 ± 18.5 | ∞ (never) | 4.3 ± 0.0 | 4.3 ± 0.0 | 0.0 | 95.0 ± 0.0 | 693.8k ± 972.5 |
| `expjitter_x4+budget10%` | 1.0 ± 0.0 | 503.3 ± 6.9 | 95.1 ± 4.3 | 74.5 ± 1.0 | 74.5 ± 1.0 | 0.0 | 25.5 ± 1.0 | 5666.1 ± 119.5 |
| `expjitter+budget+breaker` | 1.0 ± 0.0 | 464.7 ± 7.4 | 0.7 ± 0.5 | 94.8 ± 0.0 | 94.8 ± 0.0 | 0.0 | 0.6 ± 0.0 | 238.7 ± 5.9 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | immediate retries amplify load ≥1.5× | 3.86× |
| ✅ | retry budget caps amplification ≤1.15× | 1.03× |
| ✅ | budget(+breaker) recovers no slower than immediate retries | 1s vs infs |
| ✅ | budget raises good% vs unlimited immediate retries |  |

## Plots

![offered_rps](ts_offered_rps.svg)
![attempts_rps](ts_attempts_rps.svg)
![queue](ts_queue.svg)
![p99_ms](ts_p99_ms.svg)
![bar_attempts_per_req.svg](bar_attempts_per_req.svg)
![bar_peak_attempts_rps.svg](bar_peak_attempts_rps.svg)
![bar_recovery_s.svg](bar_recovery_s.svg)
![bar_good_pct.svg](bar_good_pct.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
