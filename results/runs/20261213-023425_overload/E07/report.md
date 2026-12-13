# E07 — Sudden traffic spike (100 → 3,000 rps for 6 s) — queue policy comparison

`level 2` · scale `full` · seeds `10` · commit `2c7e03e9db64` · simulator v0.1.0

## Hypothesis

Without bounds, a short spike leaves a backlog of zombie work (requests whose clients already timed out) that extends the outage long after the spike; bounding the queue and dropping expired work shortens recovery.

## Expected outcome

unbounded recovery ≫ bounded; drop-expired recovers fastest; token-bucket gateway keeps goodput highest during the spike.

## Design

Clients time out after 1 s. 'Zombie work' = server still processes a request after its client gave up.

## Results (mean ± 95% CI across seeds)

| variant | recovery_s | good_pct | wasted_responses | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|
| `unbounded` | 37.7 ± 0.5 | 48.5 ± 0.3 | 21.0k ± 181.9 | 49.3 ± 0.4 | 0.0 | 50.7 ± 0.4 | 1.0 | 15.0k ± 130.4 |
| `bounded_q200` | 0.5 ± 0.4 | 64.2 ± 0.3 | 0.0 | 64.3 ± 0.3 | 35.6 ± 0.3 | 0.0 | 1.0 | 200.0 |
| `bounded_q200_drop_expired` | 0.5 ± 0.4 | 64.2 ± 0.3 | 0.0 | 64.3 ± 0.3 | 35.6 ± 0.3 | 0.0 | 1.0 | 200.0 |
| `unbounded_drop_expired` | 2.0 | 57.2 ± 0.2 | 2851.0 ± 36.5 | 58.2 ± 0.2 | 0.0 | 41.8 ± 0.2 | 1.0 | 3101.6 ± 27.3 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | unbounded queue recovers slower than bounded | 38s vs 0s |
| ✅ | drop-expired wastes less work than keeping zombies |  |
| ✅ | deadline propagation is redundant once the queue is bounded below the timeout (Δgood < 1 pt) | queue wait ≤ 0.4 s < 1 s timeout ⇒ nothing ever expires in the queue |

## Plots

![offered_rps](ts_offered_rps.svg)
![good_rps](ts_good_rps.svg)
![queue](ts_queue.svg)
![p99_ms](ts_p99_ms.svg)
![bar_recovery_s.svg](bar_recovery_s.svg)
![bar_good_pct.svg](bar_good_pct.svg)
![bar_wasted_responses.svg](bar_wasted_responses.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
