# E03 — Fixed-rate traffic sweep vs capacity (ρ = 0.2 … 1.2)

`level 1` · scale `full` · seeds `10` · commit `8d416ba9809f` · simulator v0.1.0

## Hypothesis

Mean latency follows the M/M/c curve: flat at low utilisation, hockey-stick near ρ→1, unbounded for ρ>1.

## Expected outcome

Simulated mean latency within ~15% of the Erlang-C prediction for ρ ≤ 0.8; goodput saturates at ~500 rps; p99 explodes beyond ρ=1.

## Results (mean ± 95% CI across seeds)

| variant | p99_ms | good_rps | mean_ms | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|
| `rho_0.20` | 92.2 ± 0.8 | 99.9 ± 0.5 | 20.0 ± 0.1 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 0.6 ± 0.6 |
| `rho_0.50` | 92.4 ± 0.4 | 250.2 ± 0.9 | 20.2 ± 0.1 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 9.4 ± 1.0 |
| `rho_0.80` | 98.7 ± 0.9 | 399.9 ± 0.8 | 24.0 ± 0.2 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 33.4 ± 2.9 |
| `rho_0.90` | 127.0 ± 7.9 | 450.0 ± 0.9 | 33.4 ± 1.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 73.7 ± 16.4 |
| `rho_0.95` | 217.7 ± 53.4 | 474.9 ± 0.7 | 53.8 ± 5.6 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 137.9 ± 38.4 |
| `rho_1.00` | 1032.5 ± 209.5 | 276.7 ± 100.1 | 483.2 ± 141.0 | 99.7 ± 0.1 | 0.0 | 0.0 | 1.0 | 552.5 ± 114.1 |
| `rho_1.20` | 39.4k ± 456.9 | 5.9 ± 0.6 | 20.0k ± 356.3 | 83.4 ± 0.1 | 0.0 | 0.0 | 1.0 | 23.9k ± 211.4 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | mean latency within 20% of Erlang-C at ρ=0.5 | sim 20.2 vs theory 20.1 ms |
| ✅ | p99 grows monotonically with ρ |  |
| ✅ | goodput collapses (SLO violated) once ρ>1 | 1% within SLO |

## Plots

![p99_ms](ts_p99_ms.svg)
![queue](ts_queue.svg)
![bar_p99_ms.svg](bar_p99_ms.svg)
![bar_good_rps.svg](bar_good_rps.svg)
![bar_mean_ms.svg](bar_mean_ms.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
