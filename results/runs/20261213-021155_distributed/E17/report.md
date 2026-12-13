# E17 — Cache simulation: hit ratio, DB offload and latency (Zipf popularity, LRU)

`level 3` · scale `standard` · seeds `5` · commit `dd7c6d11e95c` · simulator v0.1.0

## Hypothesis

With skewed (Zipf) key popularity a small LRU cache absorbs most traffic, moving the system from DB-bound to cache-bound.

## Expected outcome

hit ratio rises with cache size (≈0 → ≈85%); DB load falls proportionally; good% jumps once DB load < DB capacity (500 rps).

## Results (mean ± 95% CI across seeds)

| variant | hit_ratio_pct | db_rps | good_pct | p99_ms | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|---|
| `cache_0` | 0.0 | 501.0 ± 2.7 | 0.7 ± 0.1 | 989.0 ± 13.3 | 1.4 ± 0.1 | 0.0 | 97.8 ± 0.2 | 1.0 | 35.8k ± 384.3 |
| `cache_200` | 42.6 ± 0.1 | 458.6 ± 2.1 | 100.0 ± 0.0 | 135.4 ± 16.3 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 0.0 |
| `cache_2000` | 69.3 ± 0.1 | 245.8 ± 1.5 | 100.0 ± 0.0 | 73.0 ± 1.3 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 0.0 |
| `cache_8000` | 84.0 ± 0.2 | 128.0 ± 1.5 | 100.0 ± 0.0 | 59.9 ± 2.8 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 0.0 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | hit ratio increases with size |  |
| ✅ | no cache → DB overloaded (<70% good) | 1% |
| ✅ | 2k cache restores SLO (>90% good) | 100% |

## Plots

![p99_ms](ts_p99_ms.svg)
![queue](ts_queue.svg)
![bar_hit_ratio_pct.svg](bar_hit_ratio_pct.svg)
![bar_db_rps.svg](bar_db_rps.svg)
![bar_good_pct.svg](bar_good_pct.svg)
![bar_p99_ms.svg](bar_p99_ms.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
