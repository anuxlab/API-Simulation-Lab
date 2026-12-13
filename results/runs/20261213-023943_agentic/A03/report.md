# A03 — Agent tool fan-out (20 parallel tool calls, heavy-tailed + 5% failing): wait-all vs quorum vs hedging

`level 8` · scale `full` · seeds `10` · commit `cdc049a031e6` · simulator v0.1.0

## Hypothesis

Strict wait-all makes agent success ≈ 0.95²⁰ ≈ 36% and latency the max of 20 heavy tails. Returning at a quorum with a deadline trades completeness for success and tail latency along a smooth curve; hedging trims the tail further.

## Expected outcome

success rises and p99 falls as the quorum is relaxed (20→18→16→14 of 20); q16 gives >90% success with p99 >3× lower than wait-all; completeness ≈ quorum/20.

## Results (mean ± 95% CI across seeds)

| variant | ok_pct | p99_ms | completeness_pct | p50_ms | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|
| `wait_all_20` | 33.0 ± 0.4 | 13.9k ± 224.7 | 94.7 ± 0.0 | 4290.5 ± 50.2 | 0.0 | 0.0 | 1.0 | 0.0 |
| `quorum_18_of_20` | 79.7 ± 0.4 | 4850.4 ± 21.5 | 88.6 ± 0.0 | 2179.5 ± 16.3 | 0.0 | 0.0 | 1.0 | 0.0 |
| `quorum_16_of_20` | 97.8 ± 0.1 | 4207.5 ± 88.3 | 79.9 ± 0.0 | 1365.7 ± 6.1 | 0.0 | 0.0 | 1.0 | 0.0 |
| `quorum_14_of_20` | 99.5 ± 0.1 | 2564.6 ± 54.3 | 70.0 ± 0.0 | 901.2 ± 9.4 | 0.0 | 0.0 | 1.0 | 0.0 |
| `wait_all_20+hedge_2s` | 35.5 ± 0.5 | 6530.1 ± 125.6 | 95.0 ± 0.0 | 2615.0 ± 17.8 | 0.0 | 0.0 | 1.0 | 0.0 |
| `quorum_16+hedge_2s` | 99.2 ± 0.1 | 2742.3 ± 22.0 | 80.0 ± 0.0 | 1374.0 ± 12.3 | 0.0 | 0.0 | 1.0 | 0.0 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | wait-all is brittle (success <50%) | 33% |
| ✅ | success increases monotonically as quorum is relaxed |  |
| ✅ | q16: >90% success and p99 ≥3× lower than wait-all | 98% / 13885 vs 4207 ms |
| ✅ | hedging lowers wait-all p99 |  |

## Plots

![p99_ms](ts_p99_ms.svg)
![bar_ok_pct.svg](bar_ok_pct.svg)
![bar_p99_ms.svg](bar_p99_ms.svg)
![bar_completeness_pct.svg](bar_completeness_pct.svg)
![bar_p50_ms.svg](bar_p50_ms.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
