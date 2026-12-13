# E11 — Admission control: 429 rate limiting vs 503 load-shedding vs priority-aware shedding

`level 2` · scale `full` · seeds `10` · commit `2c7e03e9db64` · simulator v0.1.0

## Hypothesis

Rejecting excess work early (cheaply) preserves goodput; priority-aware shedding additionally protects critical requests.

## Expected outcome

All admission policies beat 'accept everything'; priority-aware shedding gives the best critical success rate.

## Results (mean ± 95% CI across seeds)

| variant | good_pct | critical_ok_pct | rejected_pct | ok_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|
| `accept_all` | 0.4 ± 0.0 | 0.8 ± 0.1 | 0.0 | 0.8 ± 0.0 | 98.8 ± 0.0 | 1.0 | 59.9k ± 255.7 |
| `token_bucket_450rps_429` | 60.0 ± 0.1 | 60.2 ± 0.3 | 40.0 ± 0.1 | 60.0 ± 0.1 | 0.0 | 1.0 | 44.3 ± 6.5 |
| `queue_len_shed_503` | 66.7 ± 0.1 | 66.6 ± 0.2 | 33.2 ± 0.1 | 66.7 ± 0.1 | 0.0 | 1.0 | 60.0 |
| `priority_shed` | 66.7 ± 0.1 | 99.9 ± 0.0 | 33.2 ± 0.1 | 66.7 ± 0.1 | 0.0 | 1.0 | 64.1 ± 0.5 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | any admission control beats accept-all on goodput |  |
| ✅ | priority shedding best for critical | 100% vs 67% |

## Plots

![good_rps](ts_good_rps.svg)
![p99_ms](ts_p99_ms.svg)
![bar_good_pct.svg](bar_good_pct.svg)
![bar_critical_ok_pct.svg](bar_critical_ok_pct.svg)
![bar_rejected_pct.svg](bar_rejected_pct.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
