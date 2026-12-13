# A02 — Runaway agent loops and denial-of-wallet: step caps, token budgets, loop detection

`level 8` · scale `full` · seeds `10` · commit `cdc049a031e6` · simulator v0.1.0

## Hypothesis

A small fraction of tasks that never terminate (tool-error loops) can dominate spend. Blunt caps bound the worst case but also kill legitimately long tasks; semantic loop detection removes almost all waste without hurting success.

## Expected outcome

no guard: ~30% of tokens wasted, worst task ≈ 870k tokens; caps: max cost bounded (~40k) but waste stays ≈17% and success −2.6 pts; loop detection: waste ≈3% with no success loss.

## Design

5,000 tasks. 97% healthy: steps ~ 3+Geom(p=0.25) (mean ≈ 6.0), success. 3% stuck: agent repeats the same failing tool call with prob 0.99 per step (mean ≈ 100 steps) and never succeeds.
    Each step costs ~1.5k tokens (lognormal). 2% of healthy tasks are legitimately long (≈ 30–60 steps).

## Results (mean ± 95% CI across seeds)

| variant | wasted_token_pct | cost_per_success_ktok | max_task_ktok | success_pct | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|---|
| `no_guard` | 30.9 ± 1.8 | 14.9 ± 0.4 | 788.8 ± 70.7 | 97.0 ± 0.2 | – | – | – | – | – |
| `max_steps_25` | 17.0 ± 0.4 | 10.9 ± 0.1 | 41.0 ± 0.7 | 94.7 ± 0.2 | – | – | – | – | – |
| `token_budget_40k` | 17.8 ± 0.5 | 11.1 ± 0.1 | 40.0 ± 0.0 | 94.9 ± 0.2 | – | – | – | – | – |
| `loop_detection_8_repeats` | 3.2 ± 0.2 | 10.6 ± 0.1 | 88.2 ± 1.2 | 97.0 ± 0.2 | – | – | – | – | – |
| `all_guards` | 11.7 ± 0.4 | 10.2 ± 0.1 | 39.6 ± 0.2 | 94.7 ± 0.2 | – | – | – | – | – |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | without guards stuck tasks waste >20% of tokens | 31% |
| ✅ | loop detection cuts waste ≥80% with no success loss | waste 3.2%, success 97.0% |
| ✅ | blunt caps bound max task cost (≥10× lower) but still waste >10% and lose >2 pts success |  |
| ✅ | all guards: bounded cost (<50k tokens/task) | 40k |

## Plots

![bar_wasted_token_pct.svg](bar_wasted_token_pct.svg)
![bar_cost_per_success_ktok.svg](bar_cost_per_success_ktok.svg)
![bar_max_task_ktok.svg](bar_max_task_ktok.svg)
![bar_success_pct.svg](bar_success_pct.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
