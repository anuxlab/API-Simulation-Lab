# E13 — Load-balancing algorithms on 4 identical replicas (high service-time variance)

`level 3` · scale `standard` · seeds `5` · commit `dd7c6d11e95c` · simulator v0.1.0

## Hypothesis

State-aware balancing (least-connections, power-of-two-choices) cuts tail latency vs oblivious round-robin/random because it avoids queueing behind long jobs.

## Expected outcome

p99: lc ≈ p2c < rr < random at ρ=0.85 with lognormal(cv=2) service times.

## Results (mean ± 95% CI across seeds)

| variant | p99_ms | p50_ms | good_pct | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|
| `random` | 354.7 ± 79.0 | 32.0 ± 2.6 | 99.7 ± 0.4 | 99.9 ± 0.1 | 0.0 | 0.0 ± 0.0 | 1.0 | 74.0 ± 12.1 |
| `rr` | 344.2 ± 31.2 | 25.4 ± 1.4 | 99.8 ± 0.1 | 99.9 ± 0.0 | 0.0 | 0.0 ± 0.0 | 1.0 | 73.4 ± 26.9 |
| `p2c` | 182.3 ± 4.9 | 14.3 ± 0.6 | 99.9 ± 0.0 | 100.0 ± 0.0 | 0.0 | 0.0 ± 0.0 | 1.0 | 25.4 ± 4.9 |
| `lc` | 177.4 ± 6.5 | 13.2 ± 0.4 | 99.9 ± 0.0 | 100.0 ± 0.0 | 0.0 | 0.0 ± 0.0 | 1.0 | 19.4 ± 2.3 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | least-connections beats random on p99 | 177 vs 355 ms |
| ✅ | p2c within 1.6× of lc (near-optimal with O(1) state) |  |

## Plots

![p99_ms](ts_p99_ms.svg)
![bar_p99_ms.svg](bar_p99_ms.svg)
![bar_p50_ms.svg](bar_p50_ms.svg)
![bar_good_pct.svg](bar_good_pct.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
