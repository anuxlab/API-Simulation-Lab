# E12 — Backpressure: unbounded buffer vs drop-on-full vs blocking the producer

`level 2` · scale `full` · seeds `10` · commit `2c7e03e9db64` · simulator v0.1.0

## Hypothesis

Backpressure converts silent loss/latency inside the system into explicit lag at the source: nothing is lost, buffer memory stays bounded.

## Expected outcome

unbounded: queue (memory) grows without bound; drop: loses ≈ (λ−μ)/λ of items; block: 0 loss, bounded buffer, producer lag grows.

## Design

A pipeline stage with buffer cap 100. Latency is measured end-to-end from the moment the item was *produced*.

## Results (mean ± 95% CI across seeds)

| variant | lost_pct | max_queue | max_source_backlog | p99_ms | ok_pct | rejected_pct | timeout_pct | attempts_per_req |
|---|---|---|---|---|---|---|---|---|
| `unbounded_buffer` | 0.0 | 59.9k ± 255.7 | 0.0 | 79.0k ± 468.5 | 66.7 ± 0.1 | 0.0 | 0.0 | 1.0 |
| `drop_on_full` | 33.2 ± 0.1 | 100.0 | 0.0 | 299.0 ± 1.8 | 66.7 ± 0.1 | 33.2 ± 0.1 | 0.0 | 1.0 |
| `block_producer` | 0.0 | 100.0 | 59.8k ± 255.8 | 79.0k ± 468.5 | 99.9 ± 0.0 | 0.0 | 0.0 | 1.0 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | blocking loses nothing |  |
| ✅ | dropping loses >20% at 1.5× overload | 33% |
| ✅ | blocking bounds the buffer |  |
| ✅ | unbounded buffer grows ≫ cap |  |
| ✅ | backpressure moves the queue upstream — it does NOT reduce end-to-end latency (p99 within 5%) |  |

## Plots

![queue](ts_queue.svg)
![p99_ms](ts_p99_ms.svg)
![bar_lost_pct.svg](bar_lost_pct.svg)
![bar_max_queue.svg](bar_max_queue.svg)
![bar_max_source_backlog.svg](bar_max_source_backlog.svg)
![bar_p99_ms.svg](bar_p99_ms.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
