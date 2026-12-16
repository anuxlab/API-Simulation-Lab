# E19 — Random server failures: success rate with and without client retries

`level 4` · scale `full` · seeds `10` · commit `d91fbb3f7b96` · simulator v0.1.0

## Hypothesis

Independent retries convert a per-attempt failure probability p into an end-to-end failure probability p^k — as long as the extra load does not push the server into overload.

## Expected outcome

ok% ≈ 100·(1−p) without retries and ≈ 100·(1−p³) with 3 attempts (≤1 pt error at ρ=0.5).

## Results (mean ± 95% CI across seeds)

| variant | ok_pct | theory_ok_pct | attempts_per_req | rejected_pct | timeout_pct | max_queue |
|---|---|---|---|---|---|---|
| `p1_none` | 99.0 ± 0.0 | 99.0 | 1.0 | 0.0 | 0.0 | 10.3 ± 1.5 |
| `p1_retry3` | 100.0 ± 0.0 | 100.0 | 1.0 ± 0.0 | 0.0 | 0.0 | 10.5 ± 1.4 |
| `p5_none` | 95.0 ± 0.0 | 95.0 | 1.0 | 0.0 | 0.0 | 10.3 ± 1.5 |
| `p5_retry3` | 100.0 ± 0.0 | 100.0 | 1.1 ± 0.0 | 0.0 | 0.0 | 11.2 ± 1.4 |
| `p20_none` | 80.0 ± 0.1 | 80.0 | 1.0 | 0.0 | 0.0 | 10.3 ± 1.5 |
| `p20_retry3` | 99.2 ± 0.0 | 99.2 | 1.2 ± 0.0 | 0.0 | 0.0 | 15.4 ± 1.4 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | no-retry success ≈ 1−p (p=20%) | 80.0% |
| ✅ | 3 attempts ≈ 1−p³ (p=20%) within 1 pt | 99.19 vs 99.20 |
| ✅ | retries cost extra attempts ≈ 1+p+p² |  |

## Plots

![ok_rps](ts_ok_rps.svg)
![bar_ok_pct.svg](bar_ok_pct.svg)
![bar_theory_ok_pct.svg](bar_theory_ok_pct.svg)
![bar_attempts_per_req.svg](bar_attempts_per_req.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
