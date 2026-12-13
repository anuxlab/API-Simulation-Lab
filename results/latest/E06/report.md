# E06 — Service-time distributions at identical mean

`level 1` · scale `full` · seeds `10` · commit `8d416ba9809f` · simulator v0.1.0

## Hypothesis

Same mean service time and utilisation, different variability: p99 latency is dominated by the service-time tail (Pollaczek–Khinchine).

## Expected outcome

p99: const < uniform < exp < {lognormal cv=2, pareto α=1.8} at ρ=0.8. Pareto's signature is not p99 but its huge seed-to-seed variance (infinite variance ⇒ wide CI) and its extreme p99.9.

## Results (mean ± 95% CI across seeds)

| variant | p50_ms | p99_ms | p999_ms | mean_ms | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|---|
| `const` | 20.2 | 38.1 ± 0.6 | 48.7 ± 1.6 | 22.2 ± 0.1 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 20.6 ± 1.4 |
| `uniform` | 22.2 ± 0.1 | 42.5 ± 0.4 | 53.6 ± 1.1 | 22.4 ± 0.1 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 21.0 ± 1.6 |
| `exp` | 18.2 ± 0.2 | 98.7 ± 0.9 | 143.2 ± 2.1 | 24.0 ± 0.2 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 33.4 ± 2.9 |
| `lognormal_cv2` | 14.9 ± 0.2 | 186.0 ± 3.2 | 466.1 ± 7.7 | 27.7 ± 0.4 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 68.7 ± 10.6 |
| `pareto_a1.8` | 16.3 ± 0.2 | 148.4 ± 40.9 | 413.9 ± 21.4 | 25.2 ± 1.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 73.6 ± 28.8 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | p99 ordering const < exp < lognormal |  |
| ✅ | pareto tail worse than exp |  |

## Plots

![p99_ms](ts_p99_ms.svg)
![bar_p50_ms.svg](bar_p50_ms.svg)
![bar_p99_ms.svg](bar_p99_ms.svg)
![bar_p999_ms.svg](bar_p999_ms.svg)
![bar_mean_ms.svg](bar_mean_ms.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
