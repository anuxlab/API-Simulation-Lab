# A01 — Fleet of 60 agents vs an LLM API with RPM + TPM limits: naive retries, backoff, Retry-After, client-side pacing

`level 8` · scale `full` · seeds `10` · commit `cdc049a031e6` · simulator v0.1.0

## Hypothesis

The provider's limit — not the retry strategy — bounds useful throughput; the strategies differ in how many calls (cost, abuse-detection risk, quota burn) they waste and in the latency tail they pay. Naive retries hit the limit with ~28 calls per task; backoff cuts calls ≥5× but stretches the tail; a shared pacer wastes none.

## Expected outcome

all strategies complete within ~30% of the same throughput; naive: >90% of calls are 429s; pacer: ~0%; backoff p99 > naive p99 (politeness is paid in latency).

## Design

Provider limits: 10 requests/s and 20k tokens/s (TPM 1.2M). A call uses ~2k tokens × size; generation takes ~3 s × size. 60 agents loop: think 0.2 s → call.

## Results (mean ± 95% CI across seeds)

| variant | completed_per_min | rate_limited_pct | calls_per_task | p99_ms | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|---|
| `naive_immediate_retry` | 586.2 ± 2.5 | 98.2 ± 0.0 | 28.3 ± 0.1 | 12.8k ± 576.7 | 49.8 ± 0.4 | 49.0 ± 0.4 | 0.0 | 28.3 ± 0.1 | 0.0 |
| `exp_backoff_jitter` | 586.1 ± 1.9 | 64.0 ± 0.4 | 2.7 ± 0.0 | 48.9k ± 2454.5 | 97.6 ± 0.0 | 0.0 | 0.0 | 2.7 ± 0.0 | 0.0 |
| `retry_after_1s` | 587.2 ± 2.1 | 79.6 ± 0.2 | 4.8 ± 0.0 | 19.7k ± 322.5 | 97.6 ± 0.0 | 0.0 | 0.0 | 4.8 ± 0.0 | 0.0 |
| `shared_pacer_to_limits` | 448.9 ± 2.3 | 0.0 | 1.0 ± 0.0 | 17.0k ± 344.8 | 96.8 ± 0.1 | 0.0 | 0.0 | 1.0 | 0.0 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | pacer wastes <2% of calls on 429s | 0.0% |
| ✅ | naive retries: >90% of calls are 429s and ≥10 calls/task | 98% / 28.3 calls per task |
| ✅ | backoff/Retry-After cut calls per task ≥5× |  |
| ✅ | throughput is bounded by the provider limit, not the strategy (all within 30%) |  |
| ✅ | politeness is paid in tail latency (backoff p99 > naive p99) |  |

## Plots

![ok_rps](ts_ok_rps.svg)
![attempts_rps](ts_attempts_rps.svg)
![bar_completed_per_min.svg](bar_completed_per_min.svg)
![bar_rate_limited_pct.svg](bar_rate_limited_pct.svg)
![bar_calls_per_task.svg](bar_calls_per_task.svg)
![bar_p99_ms.svg](bar_p99_ms.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
