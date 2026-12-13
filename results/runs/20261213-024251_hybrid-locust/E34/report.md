# E34 — Digital-twin validation: calibrated simulator vs a real mock API under real load (k6 / Locust / stdlib generator)

`level 6` · scale `standard` · seeds `5` · commit `4d64777d6c4e` · simulator v0.1.0

## Hypothesis

A queueing model with calibrated service time, worker count and queue bound predicts the latency/throughput curve of a real service within engineering tolerance — until the real system's unmodelled effects (GIL, scheduler, network) dominate.

## Expected outcome

Throughput within ~12% everywhere; p50 within ~35% below 85% utilisation; larger errors near saturation are expected and are themselves a result.

## Results (mean ± 95% CI across seeds)

| variant | p50_ms | meas_p50_ms | p50_err_pct | ok_rps_err_pct | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|---|
| `rps_20` | 41.6 ± 0.8 | 18.0 | 131.3 ± 4.3 | 0.6 ± 2.2 | 100.0 ± 0.1 | 0.0 | 0.0 | 1.0 | 0.0 |
| `rps_100` | 41.6 ± 0.4 | 51.0 | -18.4 ± 0.7 | 1.4 ± 1.8 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 2.4 ± 1.1 |
| `rps_200` | 42.0 ± 0.2 | 42.0 | 0.0 ± 0.4 | 46.9 ± 1.1 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 8.4 ± 1.4 |
| `rps_300` | 45.7 ± 0.4 | 50.0 | -8.7 ± 0.7 | 78.0 ± 1.1 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 22.0 ± 4.4 |
| `rps_360` | 58.9 ± 0.8 | 60.0 | -1.9 ± 1.4 | 81.4 ± 1.1 | 99.9 ± 0.0 | 0.0 | 0.0 | 1.0 | 51.8 ± 9.2 |
| `rps_400` | 124.0 ± 8.6 | 68.0 | 82.3 ± 12.6 | 107.4 ± 1.0 | 98.2 ± 0.3 | 1.6 ± 0.4 | 0.0 | 1.0 | 64.0 |
| `rps_460` | 189.7 ± 1.8 | 78.0 | 143.2 ± 2.3 | 86.7 ± 0.9 | 86.7 ± 0.3 | 13.0 ± 0.4 | 0.0 | 1.0 | 64.0 |
| `rps_600` | 199.6 ± 1.9 | 110.0 | 81.5 ± 1.7 | 67.1 ± 0.8 | 66.4 ± 0.3 | 33.4 ± 0.3 | 0.0 | 1.0 | 64.0 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | median |p50 error| ≤ 35% below 85% utilisation (calibrated twin) | 18.4% |
| ❌ | throughput error ≤ 12% at every load point | max 107.4% |

## Plots

![bar_p50_ms.svg](bar_p50_ms.svg)
![bar_meas_p50_ms.svg](bar_meas_p50_ms.svg)
![bar_p50_err_pct.svg](bar_p50_err_pct.svg)
![bar_ok_rps_err_pct.svg](bar_ok_rps_err_pct.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
