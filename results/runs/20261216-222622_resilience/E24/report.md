# E24 — Outage recovery: backlog draining time vs utilisation, and elastic catch-up

`level 4` · scale `full` · seeds `10` · commit `d91fbb3f7b96` · simulator v0.1.0

## Hypothesis

After a consumer outage of length T the backlog λT drains at rate (μ−λ): drain time = λT/(μ−λ) blows up as ρ→1; temporarily doubling consumers shortens it dramatically.

## Expected outcome

Simulated drain time within ~25% of λT/(μ−λ) for ρ=0.5/0.7/0.9; the 2× catch-up variant drains >2× faster than ρ=0.9 baseline.

## Results (mean ± 95% CI across seeds)

| variant | drain_s | theory_drain_s | max_queue | ok_pct | rejected_pct | timeout_pct | attempts_per_req |
|---|---|---|---|---|---|---|---|
| `rho_0.5` | 29.2 ± 0.6 | 30.0 | 7472.5 ± 60.6 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 |
| `rho_0.7` | 69.6 ± 1.4 | 70.0 | 10.4k ± 80.2 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 |
| `rho_0.9` | 267.4 ± 4.2 | 270.0 | 13.5k ± 86.1 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 |
| `rho_0.9_catchup_2x` | 23.8 ± 0.3 | 270.0 | 13.5k ± 85.8 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | drain time within 25% of theory (ρ=0.7) | 70s vs 70s |
| ✅ | drain time explodes toward ρ→1 |  |
| ✅ | 2× catch-up drains >2× faster |  |

## Plots

![queue](ts_queue.svg)
![bar_drain_s.svg](bar_drain_s.svg)
![bar_theory_drain_s.svg](bar_theory_drain_s.svg)
![bar_max_queue.svg](bar_max_queue.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
