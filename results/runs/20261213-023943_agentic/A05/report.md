# A05 — Bulk data fetching under an API quota: page size × parallelism × retry discipline

`level 8` · scale `full` · seeds `10` · commit `cdc049a031e6` · simulator v0.1.0

## Hypothesis

Under a request-rate quota, throughput is bought with page size, not parallelism: bigger pages cut the number of requests; excess parallelism just buys 429s; retry discipline decides whether the quota is wasted.

## Expected outcome

100k records: (100/page, 1 worker) slowest; (1000/page, 8) fastest; (100, 64) hits the quota and wastes calls; no-backoff retries inflate attempts.

## Design

API quota 50 req/s (burst 50). Latency = 30 ms + 0.2 ms/record. 100,000 records to fetch.

## Results (mean ± 95% CI across seeds)

| variant | completion_s | records_per_s | rate_limited_pct | attempts_per_page | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|---|
| `page100_c1` | 50.0 | 2000.0 ± 0.0 | 0.0 | 1.0 | 100.0 | 0.0 | 0.0 | 1.0 | 0.0 |
| `page100_c8` | 20.2 ± 0.8 | 4963.6 ± 178.6 | 31.4 ± 0.7 | 1.5 ± 0.0 | 100.0 | 0.0 | 0.0 | 1.5 ± 0.0 | 0.0 |
| `page100_c64` | 22.2 ± 0.3 | 4516.2 ± 73.1 | 66.1 ± 0.4 | 3.0 ± 0.0 | 99.8 ± 0.0 | 0.2 ± 0.0 | 0.0 | 2.9 ± 0.0 | 0.0 |
| `page1000_c8` | 3.0 | 33.4k | 0.0 | 1.0 | 100.0 | 0.0 | 0.0 | 1.0 | 0.0 |
| `page1000_c64` | 1.9 ± 0.3 | 55.8k ± 7168.3 | 48.5 ± 0.7 | 1.9 ± 0.0 | 100.0 | 0.0 | 0.0 | 1.9 ± 0.0 | 0.0 |
| `page100_c64_no_backoff` | 19.1 | 5241.1 | 97.6 | 41.9 | 23.3 | 76.7 | 0.0 | 9.8 | 0.0 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | bigger pages beat parallelism (page1000_c8 faster than page100_c64) |  |
| ✅ | single worker slowest |  |
| ✅ | excess parallelism buys nothing (c64 not >10% faster than c8) but doubles 429s | 22.2s vs 20.2s |
| ✅ | selfish optimum: no-backoff finishes sooner than backoff but wastes >10× the calls | 42 attempts/page |
| ✅ | no-backoff retries inflate attempts ≥1.5× vs backoff |  |

## Plots

![bar_completion_s.svg](bar_completion_s.svg)
![bar_records_per_s.svg](bar_records_per_s.svg)
![bar_rate_limited_pct.svg](bar_rate_limited_pct.svg)
![bar_attempts_per_page.svg](bar_attempts_per_page.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
