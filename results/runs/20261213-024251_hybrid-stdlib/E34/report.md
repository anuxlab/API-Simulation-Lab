# E34 — Digital-twin validation: calibrated simulator vs a real mock API under real load (k6 / Locust / stdlib generator)

`level 6` · scale `standard` · seeds `5` · commit `4d64777d6c4e` · simulator v0.1.0

## Hypothesis

A queueing model with calibrated service time, worker count and queue bound predicts the latency/throughput curve of a real service within engineering tolerance — until the real system's unmodelled effects (GIL, scheduler, network) dominate.

## Expected outcome

Throughput within ~12% everywhere; p50 within ~35% below 85% utilisation; larger errors near saturation are expected and are themselves a result.

## Results (mean ± 95% CI across seeds)

| variant | p50_ms | meas_p50_ms | p50_err_pct | ok_rps_err_pct | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|---|
| `rps_20` | 15.4 ± 0.8 | 15.4 | -0.4 ± 5.0 | -2.0 ± 2.1 | 100.0 ± 0.1 | 0.0 | 0.0 | 1.0 | 0.0 |
| `rps_100` | 15.4 ± 0.4 | 14.1 | 8.5 ± 2.6 | 1.2 ± 1.8 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 2.4 ± 1.1 |
| `rps_200` | 15.7 ± 0.2 | 15.0 | 4.7 ± 1.0 | 0.5 ± 0.8 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 8.4 ± 1.4 |
| `rps_300` | 19.4 ± 0.4 | 16.5 | 17.7 ± 2.2 | 0.3 ± 0.6 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 22.0 ± 4.4 |
| `rps_360` | 32.6 ± 0.8 | 27.2 | 20.0 ± 3.1 | 0.7 ± 0.6 | 99.9 ± 0.0 | 0.0 | 0.0 | 1.0 | 51.8 ± 9.2 |
| `rps_400` | 97.7 ± 8.6 | 95.4 | 2.4 ± 9.0 | -0.6 ± 0.5 | 98.2 ± 0.3 | 1.6 ± 0.4 | 0.0 | 1.0 | 64.0 |
| `rps_460` | 163.4 ± 1.8 | 158.2 | 3.3 ± 1.1 | -1.2 ± 0.5 | 86.7 ± 0.3 | 13.0 ± 0.4 | 0.0 | 1.0 | 64.0 |
| `rps_600` | 173.3 ± 1.9 | 171.8 | 0.9 ± 1.1 | -1.3 ± 0.4 | 66.4 ± 0.3 | 33.4 ± 0.3 | 0.0 | 1.0 | 64.0 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | median |p50 error| ≤ 35% below 85% utilisation (calibrated twin) | 8.5% |
| ✅ | throughput error ≤ 12% at every load point | max 2.0% |

## Plots

![bar_p50_ms.svg](bar_p50_ms.svg)
![bar_meas_p50_ms.svg](bar_meas_p50_ms.svg)
![bar_p50_err_pct.svg](bar_p50_err_pct.svg)
![bar_ok_rps_err_pct.svg](bar_ok_rps_err_pct.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
