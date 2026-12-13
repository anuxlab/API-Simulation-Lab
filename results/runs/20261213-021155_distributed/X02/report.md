# X02 — Cache stampede (thundering herd) on a hot key: none vs single-flight vs stale-while-revalidate

`level 3` · scale `standard` · seeds `5` · commit `dd7c6d11e95c` · simulator v0.1.0

## Hypothesis

When a hot key expires, every concurrent request misses and hits the expensive backend at once; coalescing or serving stale data removes the spike.

## Expected outcome

DB peak load: none (≈80 identical queries per expiry) ≫ single-flight = SWR (1 query); p99: none ≈ several backend calls queued, single-flight ≈ ONE backend call, SWR ≈ cache latency (the refresh is hidden).

## Results (mean ± 95% CI across seeds)

| variant | db_peak_rps | p99_ms | good_pct | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|
| `no_protection` | 95.6 ± 2.1 | 389.7 ± 68.9 | 99.2 ± 0.1 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 0.0 |
| `single_flight` | 1.0 | 102.8 ± 7.2 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 0.0 |
| `stale_while_revalidate` | 1.0 | 1.0 ± 0.0 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 0.0 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | single-flight slashes DB peak (≥5×) | 96 vs 1 rps |
| ✅ | single-flight bounds p99 to ≈ one backend call; none is worse (≥1.5×) | 390 vs 103 ms |
| ✅ | SWR hides the refresh entirely (p99 ≤ 25% of single-flight) | 1.0 ms |

## Plots

![p99_ms](ts_p99_ms.svg)
![bar_db_peak_rps.svg](bar_db_peak_rps.svg)
![bar_p99_ms.svg](bar_p99_ms.svg)
![bar_good_pct.svg](bar_good_pct.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
