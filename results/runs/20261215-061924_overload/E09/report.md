# E09 — Queue saturation: bounded vs unbounded queue size at sustained 1.3× overload

`level 2` · scale `full` · seeds `10` · commit `89732b9260b2` · simulator v0.1.0

## Hypothesis

Small queues reject early but keep latency inside the SLO; large queues convert rejections into timeouts and wasted work (bufferbloat).

## Expected outcome

good_pct peaks at small/moderate caps (≈ capacity/offered = 77%), a cliff appears when queue_cap/μ reaches the client timeout (Little's law), and unbounded is the worst; p99 rises with cap.

## Results (mean ± 95% CI across seeds)

| variant | good_pct | p99_ms | timeout_pct | rejected_pct | ok_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|
| `q_0` | 65.9 ± 0.1 | 91.9 ± 0.7 | 0.0 | 34.1 ± 0.1 | 65.9 ± 0.1 | 1.0 | 0.0 |
| `q_10` | 76.5 ± 0.1 | 107.6 ± 0.8 | 0.0 | 23.5 ± 0.1 | 76.5 ± 0.1 | 1.0 | 10.0 |
| `q_50` | 77.0 ± 0.1 | 191.9 ± 1.1 | 0.0 | 22.9 ± 0.1 | 77.0 ± 0.1 | 1.0 | 50.0 |
| `q_200` | 75.9 ± 0.2 | 507.4 ± 2.3 | 0.0 | 22.8 ± 0.1 | 77.0 ± 0.1 | 1.0 | 200.0 |
| `q_1000` | 0.7 ± 0.1 | 1993.5 ± 0.0 | 41.3 ± 2.2 | 22.3 ± 0.1 | 35.7 ± 2.3 | 1.0 | 1000.0 |
| `q_None` | 0.7 ± 0.1 | 1974.0 ± 14.7 | 96.4 ± 0.1 | 0.0 | 2.8 ± 0.1 | 1.0 | 35.8k ± 236.1 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | bufferbloat cliff: qcap/μ ≥ timeout (q=1000 → 2 s wait ≥ 2 s timeout) collapses goodput (<5%) | 0.7% |
| ✅ | a tiny buffer beats none (statistical multiplexing: q_10 > q_0 by ≥5 pts) |  |
| ✅ | p99 non-decreasing with queue size |  |
| ✅ | unbounded queue has the lowest goodput share |  |

## Plots

![queue](ts_queue.svg)
![p99_ms](ts_p99_ms.svg)
![bar_good_pct.svg](bar_good_pct.svg)
![bar_p99_ms.svg](bar_p99_ms.svg)
![bar_timeout_pct.svg](bar_timeout_pct.svg)
![bar_rejected_pct.svg](bar_rejected_pct.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
