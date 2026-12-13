# A04 — Streaming/ETL pipeline: poison messages (in-place retry vs re-queue vs DLQ), sink slowdown, elastic consumers

`level 8` · scale `full` · seeds `10` · commit `cdc049a031e6` · simulator v0.1.0

## Hypothesis

Retrying a poison message IN PLACE pins a consumer: a handful of them stall the whole pipeline. Re-queueing forever does not stall FIFO flow but burns spare capacity and inflates latency. A dead-letter queue (DLQ) after N attempts restores flow; elastic consumers shrink the backlog after a sink slowdown.

## Expected outcome

blocking in-place retry: processed share collapses; re-queue forever: ~100% processed but latency/attempts inflated; DLQ: ≈99.5% processed (0.5% parked) with normal latency; +elastic: smaller backlog peak.

## Design

Events 300/s; consumers 10 × 20 ms (500/s). 0.5% poison messages always fail. Sink slows to 30% speed during t∈[60,120).

## Results (mean ± 95% CI across seeds)

| variant | processed_pct | dlq_pct | attempts_per_req | p99_ms | max_queue | ok_pct | rejected_pct | timeout_pct |
|---|---|---|---|---|---|---|---|---|
| `blocking_retry_in_place` | 2.0 ± 0.4 | 0.0 | 1.0 ± 0.0 | 328.2k ± 126.7k | 141.2k ± 608.3 | 2.0 ± 0.4 | 0.0 | 0.0 |
| `requeue_forever` | 98.8 ± 0.0 | 0.0 | 1.5 ± 0.0 | 30.5k ± 341.7 | 9734.6 ± 114.1 | 98.8 ± 0.0 | 0.0 | 0.0 |
| `dlq_after_3` | 99.5 ± 0.0 | 0.5 ± 0.0 | 1.0 ± 0.0 | 28.7k ± 344.3 | 9089.9 ± 110.0 | 99.5 ± 0.0 | 0.0 | 0.0 |
| `dlq+elastic_by_arrival_rate` | 99.5 ± 0.0 | 0.5 ± 0.0 | 1.0 ± 0.0 | 28.7k ± 344.3 | 9089.9 ± 110.0 | 99.5 ± 0.0 | 0.0 | 0.0 |
| `dlq+elastic_backlog_aware` | 99.5 ± 0.0 | 0.5 ± 0.0 | 1.0 ± 0.0 | 6648.4 ± 149.8 | 2250.1 ± 56.3 | 99.5 ± 0.0 | 0.0 | 0.0 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | in-place retry stalls the pipeline (processed <40%) | 2% |
| ✅ | re-queue forever wastes ≥20% of server work on poison | 1.53 attempts/msg |
| ✅ | re-queue forever still inflates p99 vs DLQ (>3%, on top of 28% wasted work) | 30534 vs 28659 ms |
| ✅ | DLQ restores flow (>95% processed, ≈0.5% parked) | dlq 0.49% |
| ✅ | rate-based autoscaler is BLIND to a degraded sink (backlog peak within 5% of static) | 9090 vs 9090 |
| ✅ | backlog-aware autoscaler cuts backlog peak ≥50% | 2250 vs 9090 |

## Plots

![queue](ts_queue.svg)
![p99_ms](ts_p99_ms.svg)
![bar_processed_pct.svg](bar_processed_pct.svg)
![bar_dlq_pct.svg](bar_dlq_pct.svg)
![bar_attempts_per_req.svg](bar_attempts_per_req.svg)
![bar_p99_ms.svg](bar_p99_ms.svg)
![bar_max_queue.svg](bar_max_queue.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
