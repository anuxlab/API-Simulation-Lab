# E10 — Queue discipline under overload: FIFO vs LIFO vs priority vs FIFO-with-queue-timeout

`level 2` · scale `full` · seeds `10` · commit `2c7e03e9db64` · simulator v0.1.0

## Hypothesis

Under sustained overload the discipline decides *who* suffers: priority queues protect critical traffic, LIFO protects the freshest requests, FIFO is the worst of both worlds.

## Expected outcome

priority gives critical ≈100% success (and starves batch); FIFO collapses for everyone (<2%); LIFO and a queue-delay cap both rescue ~2/3 of ALL traffic without any notion of priority, because they stop serving requests whose clients have already given up.

## Results (mean ± 95% CI across seeds)

| variant | critical_p99_ms | critical_ok_pct | batch_ok_pct | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|
| `fifo` | 983.2 ± 9.4 | 0.8 ± 0.1 | 0.8 ± 0.0 | 0.8 ± 0.0 | 0.0 | 98.8 ± 0.0 | 1.0 | 59.9k ± 255.7 |
| `lifo` | 102.5 ± 1.4 | 66.6 ± 0.3 | 66.8 ± 0.3 | 66.7 ± 0.1 | 0.0 | 33.1 ± 0.1 | 1.0 | 59.9k ± 255.7 |
| `prio` | 94.8 ± 0.8 | 100.0 ± 0.0 | 0.0 ± 0.0 | 14.7 ± 1.1 | 0.0 | 84.9 ± 1.1 | 1.0 | 59.9k ± 255.7 |
| `fifo_queue_timeout_200ms` | 288.6 ± 2.1 | 66.7 ± 0.3 | 66.8 ± 0.1 | 66.7 ± 0.1 | 0.0 | 0.0 | 1.0 | 201.8 ± 1.8 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | priority protects critical (success) vs FIFO | 100% vs 1% |
| ✅ | priority sacrifices batch/normal (starvation) |  |
| ✅ | LIFO and queue-timeout rescue ≥50% of all classes with no priority logic |  |
| ✅ | plain FIFO collapses (<5%) |  |

## Plots

![p99_ms](ts_p99_ms.svg)
![bar_critical_p99_ms.svg](bar_critical_p99_ms.svg)
![bar_critical_ok_pct.svg](bar_critical_ok_pct.svg)
![bar_batch_ok_pct.svg](bar_batch_ok_pct.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
