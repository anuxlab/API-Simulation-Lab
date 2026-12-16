# E23 — Cascading failure across gateway → service A → database B, and mitigations

`level 4` · scale `full` · seeds `10` · commit `d91fbb3f7b96` · simulator v0.1.0

## Hypothesis

A slow leaf (B) blocks A's workers, A's queue grows, callers time out and retry: a local slowdown becomes a system-wide outage. The *outer* retry layer (gateway → A, unbounded queue) dominates the collapse; A's finite worker pool acts as a bulkhead for B. Budgets, breakers and load-shedding at A contain the blast radius.

## Expected outcome

baseline: ~3.5× attempts per request and no recovery after B heals; inner retries are second-order (|Δgood%|<5 pts vs no-inner-retry); budget+breaker or shedding at A recover in seconds with good%>75.

## Design

Note (finding): A's 40 blocked workers cap concurrent calls into B, so B's queue stays short and a *generous* inner timeout
    (1 s) never fires — a worker pool is an implicit bulkhead. Layered retries bite when the inner timeout (here 80 ms, 4× B's healthy latency)
    is tight relative to B's stressed latency, which is common in real configs.

## Results (mean ± 95% CI across seeds)

| variant | attempts_per_req | b_load_multiplier | recovery_s | good_pct | ok_pct | rejected_pct | timeout_pct | max_queue |
|---|---|---|---|---|---|---|---|---|
| `baseline_retries_both_layers` | 3.8 ± 0.0 | 1.4 ± 0.0 | ∞ (never) | 4.2 ± 0.0 | 4.2 ± 0.0 | 0.0 | 94.1 ± 0.0 | 867.2k ± 1510.8 |
| `no_inner_retry` | 3.9 ± 0.0 | 1.4 ± 0.0 | ∞ (never) | 4.2 ± 0.0 | 4.2 ± 0.0 | 0.0 | 94.1 ± 0.0 | 836.3k ± 1531.8 |
| `backoff_budget_both` | 1.0 ± 0.0 | 1.0 ± 0.0 | 60.0 ± 1.3 | 81.7 ± 0.3 | 82.5 ± 0.3 | 0.0 | 17.1 ± 0.3 | 12.0k ± 130.5 |
| `breaker_at_A+budget` | 1.0 ± 0.0 | 1.0 ± 0.0 | 1.9 ± 0.2 | 93.5 ± 0.0 | 93.5 ± 0.0 | 0.0 | 0.0 | 128.8 ± 39.2 |
| `shed_at_A+short_timeouts` | 1.2 ± 0.0 | 1.0 ± 0.0 | 3.5 ± 0.4 | 93.0 ± 0.1 | 93.0 ± 0.1 | 5.5 ± 0.0 | 0.0 | 60.0 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | outer retries amplify load into A (>2×) | 3.85× |
| ✅ | baseline never recovers after B heals (metastable) |  |
| ✅ | inner retries are second-order (|Δgood%| < 5 pts) | 4.2 vs 4.2 |
| ✅ | breaker+budget recovers (finite) with good% > 75 |  |
| ✅ | shedding at A recovers with good% > 75 |  |

## Plots

![attempts_rps](ts_attempts_rps.svg)
![ok_rps](ts_ok_rps.svg)
![p99_ms](ts_p99_ms.svg)
![bar_attempts_per_req.svg](bar_attempts_per_req.svg)
![bar_b_load_multiplier.svg](bar_b_load_multiplier.svg)
![bar_recovery_s.svg](bar_recovery_s.svg)
![bar_good_pct.svg](bar_good_pct.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
