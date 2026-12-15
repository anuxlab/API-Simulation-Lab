# E08 — Gradual overload (ramp 50 → 1,000 rps): find the knee, observe goodput collapse

`level 2` · scale `full` · seeds `10` · commit `89732b9260b2` · simulator v0.1.0

## Hypothesis

Throughput saturates at capacity but *goodput* (responses inside the SLO) collapses beyond the knee if queues are unbounded; bounding queueing delay preserves goodput at the cost of explicit rejections.

## Expected outcome

Knee ≈ 500 rps for all; unbounded goodput → ~0 at the end of the ramp; bounded/shedding keeps ≈ capacity.

## Results (mean ± 95% CI across seeds)

| variant | knee_rps | good_rps | rejected_pct | ok_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|
| `unbounded` | 504.6 ± 10.2 | 148.4 ± 2.3 | 0.0 | 75.0 ± 0.1 | 0.0 | 1.0 | 62.7k ± 283.4 |
| `bounded_q100` | 504.6 ± 10.2 | 393.2 ± 0.5 | 24.9 ± 0.1 | 75.0 ± 0.1 | 0.0 | 1.0 | 100.0 |
| `shed_wait_200ms` | 505.0 ± 10.1 | 393.2 ± 0.5 | 0.0 | 75.0 ± 0.1 | 0.0 | 1.0 | 249.7 ± 5.4 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | knee within 350–650 rps | 505 |
| ✅ | bounded keeps goodput ≥ 70% of capacity in the final third | 500 rps |
| ✅ | unbounded goodput collapses in the final third (<150 rps) | 0 rps |

## Plots

![offered_rps](ts_offered_rps.svg)
![good_rps](ts_good_rps.svg)
![p99_ms](ts_p99_ms.svg)
![bar_knee_rps.svg](bar_knee_rps.svg)
![bar_good_rps.svg](bar_good_rps.svg)
![bar_rejected_pct.svg](bar_rejected_pct.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
