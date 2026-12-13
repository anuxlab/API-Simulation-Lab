# E02 — Concurrent burst: 1,000 requests arrive at t=0

`level 1` · scale `full` · seeds `10` · commit `8d416ba9809f` · simulator v0.1.0

## Hypothesis

Makespan and tail latency of a simultaneous burst fall ~linearly with worker count until the burst fits in the pool; the last request waits ≈ N·S/c.

## Expected outcome

makespan ≈ 1000×20ms/c for small c (20 s, 2 s) but the naive formula UNDER-estimates it increasingly as c grows (straggler effect: c=200 → ≈2× theory, since the last of ~5 random service rounds per worker decides the finish).

## Results (mean ± 95% CI across seeds)

| variant | makespan_s | makespan_theory_s | straggler_factor | p99_ms | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|---|
| `workers_1` | 20.0 ± 0.4 | 20.0 | 1.0 ± 0.0 | 19.8k ± 406.9 | 100.0 | 0.0 | 0.0 | 1.0 | 999.0 |
| `workers_10` | 2.0 ± 0.0 | 2.0 | 1.0 ± 0.0 | 1978.5 ± 40.4 | 100.0 | 0.0 | 0.0 | 1.0 | 990.0 |
| `workers_50` | 0.5 ± 0.0 | 0.4 | 1.2 ± 0.0 | 411.5 ± 9.1 | 100.0 | 0.0 | 0.0 | 1.0 | 950.0 |
| `workers_200` | 0.2 ± 0.0 | 0.1 | 2.0 ± 0.1 | 137.9 ± 3.4 | 100.0 | 0.0 | 0.0 | 1.0 | 800.0 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | more workers → shorter makespan |  |
| ✅ | makespan(c=10) within 25% of N·S/c = 2 s | 2.03s |
| ✅ | straggler effect: naive N·S/c under-estimates makespan by ≥1.5× at c=200 | 1.97× |

## Plots

![ok_rps](ts_ok_rps.svg)
![queue](ts_queue.svg)
![bar_makespan_s.svg](bar_makespan_s.svg)
![bar_makespan_theory_s.svg](bar_makespan_theory_s.svg)
![bar_straggler_factor.svg](bar_straggler_factor.svg)
![bar_p99_ms.svg](bar_p99_ms.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
