# E20 — Client timeouts vs server behaviour: false failures, zombie work and deadline propagation

`level 4` · scale `full` · seeds `10` · commit `d91fbb3f7b96` · simulator v0.1.0

## Hypothesis

Too-short timeouts create false failures *and* wasted server work; long timeouts hold resources. Deadline propagation (server drops expired work) only helps when zombies come from queue wait, i.e. under overload — not when they come from slow in-service tails.

## Expected outcome

(a) at ρ=0.85 timeout_pct falls monotonically as the timeout grows; deadline propagation barely helps (zombies are mid-service). (b) at ρ=1.05 deadline propagation prevents congestive collapse: goodput stays near capacity instead of ~0.

## Results (mean ± 95% CI across seeds)

| variant | timeout_pct | wasted_responses | good_rps | good_pct | ok_pct | rejected_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|
| `t40ms` | 24.0 ± 0.6 | 24.4k ± 610.3 | 323.1 ± 2.5 | 76.0 ± 0.6 | 76.0 ± 0.6 | 0.0 | 1.0 | 67.6 ± 10.3 |
| `t80ms` | 6.6 ± 0.3 | 6778.4 ± 270.4 | 396.7 ± 1.0 | 93.3 ± 0.3 | 93.3 ± 0.3 | 0.0 | 1.0 | 67.6 ± 10.3 |
| `t160ms` | 1.0 ± 0.0 | 981.2 ± 50.5 | 420.8 ± 0.7 | 99.0 ± 0.0 | 99.0 ± 0.0 | 0.0 | 1.0 | 67.6 ± 10.3 |
| `t640ms` | 0.0 ± 0.0 | 10.7 ± 2.9 | 424.8 ± 0.9 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.0 | 1.0 | 67.6 ± 10.3 |
| `t2000ms` | 0.0 | 0.0 | 424.8 ± 0.9 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.0 | 1.0 | 67.6 ± 10.3 |
| `overload_t500ms_no_deadline_prop` | 94.7 ± 1.5 | 113.8k ± 2064.2 | 26.6 ± 8.0 | 5.1 ± 1.5 | 5.1 ± 1.5 | 0.0 | 1.0 | 5880.1 ± 306.4 |
| `overload_t500ms_deadline_prop` | 27.3 ± 1.3 | 28.8k ± 1408.1 | 380.8 ± 6.8 | 72.5 ± 1.3 | 72.5 ± 1.3 | 0.0 | 1.0 | 314.0 ± 3.5 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | timeouts fall as timeout grows (ρ=0.85) |  |
| ✅ | zombie work is highest for the shortest timeout |  |
| ✅ | overload: deadline propagation prevents collapse (≥2× goodput) | 381 vs 27 rps |

## Plots

![p99_ms](ts_p99_ms.svg)
![good_rps](ts_good_rps.svg)
![bar_timeout_pct.svg](bar_timeout_pct.svg)
![bar_wasted_responses.svg](bar_wasted_responses.svg)
![bar_good_rps.svg](bar_good_rps.svg)
![bar_good_pct.svg](bar_good_pct.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
