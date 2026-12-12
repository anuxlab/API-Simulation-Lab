# E10 — Queue discipline under overload: FIFO vs LIFO vs priority vs SJF vs fair

`level 2` · scale `full` · seeds `10` · commit `7da9aa075acf` · simulator v0.1.0

## Hypothesis

Under sustained overload the discipline decides *who* suffers: priority queues protect critical traffic, LIFO protects the freshest requests, FIFO is the worst of both worlds.

## Expected outcome

priority gives critical the lowest p99 and highest success; FIFO penalises everyone equally; LIFO serves new requests quickly while old ones starve.

## Results (mean ± 95% CI across seeds)

| variant | critical_p99_ms | critical_ok_pct | batch_ok_pct | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|
| `fifo` | 983.2 ± 9.4 | 0.8 ± 0.1 | 0.8 ± 0.0 | 0.8 ± 0.0 | 0.0 | 98.8 ± 0.0 | 1.0 | 59.9k ± 255.7 |
| `lifo` | 102.5 ± 1.4 | 66.6 ± 0.3 | 66.8 ± 0.3 | 66.7 ± 0.1 | 0.0 | 33.1 ± 0.1 | 1.0 | 59.9k ± 255.7 |
| `prio` | 94.8 ± 0.8 | 100.0 ± 0.0 | 0.0 ± 0.0 | 14.7 ± 1.1 | 0.0 | 84.9 ± 1.1 | 1.0 | 59.9k ± 255.7 |
| `sjf` | 983.2 ± 9.4 | 0.8 ± 0.1 | 0.8 ± 0.0 | 0.8 ± 0.0 | 0.0 | 98.8 ± 0.0 | 1.0 | 59.9k ± 255.7 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | priority protects critical (success) vs FIFO | 100% vs 1% |
| ✅ | priority sacrifices batch |  |

## Plots

![p99_ms](ts_p99_ms.svg)
![bar_critical_p99_ms.svg](bar_critical_p99_ms.svg)
![bar_critical_ok_pct.svg](bar_critical_ok_pct.svg)
![bar_batch_ok_pct.svg](bar_batch_ok_pct.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv` · `trace_sample.jsonl` · `run.log`
