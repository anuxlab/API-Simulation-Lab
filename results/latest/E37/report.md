# E37 — Scaling with user growth: USL coordination overhead and the cost per GOOD request (compute + egress)

`level 9` · scale `full` · seeds `10` · commit `c8f3fef493ef` · simulator v0.1.0

## Hypothesis

Provisioning replicas linearly with users (target ρ=0.7 from NOMINAL capacity) works only if capacity is linear. With coordination overhead the effective capacity per replica falls as the fleet grows (USL), so every architecture has a growth ceiling — shared-state hits it near 16× and collapses at 32× even though the autoscaler did exactly what it was told; sharding moves the ceiling out; shared-nothing moves it beyond the range tested. Cost per *good* request explodes where goodput collapses; at typical payload sizes egress dominates compute.

## Expected outcome

ceilings ordered shared_state (16×–32×) < sharded (32×) < shared-nothing (>32×); USL efficiency ≈97% → ≈32% for shared-state; compute per good request explodes where goodput collapses; egress/compute ratio ≫ 1 at 20 KB.

## Design

N = ceil(load / (0.7 × 500)) replicas of 10 workers × Exp(20 ms). Service time on every replica is stretched by the USL factor for fleet size N.
    Cost = replica-hours + egress. Payload 20 KB (also reported at 2 KB and 200 KB).

## Results (mean ± 95% CI across seeds)

| variant | good_pct | usl_efficiency_pct | replicas | compute_per_M_good_usd | ok_pct | rejected_pct | timeout_pct | attempts_per_req | max_queue |
|---|---|---|---|---|---|---|---|---|---|
| `shared_state_x1` | 100.0 ± 0.0 | 96.9 | 2.0 | 0.2 ± 0.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 1.3 ± 0.8 |
| `shared_state_x2` | 100.0 ± 0.0 | 93.9 | 3.0 | 0.2 ± 0.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 2.8 ± 0.5 |
| `shared_state_x4` | 100.0 ± 0.0 | 88.0 | 5.0 | 0.1 ± 0.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 4.6 ± 0.4 |
| `shared_state_x8` | 99.9 ± 0.0 | 74.5 | 10.0 | 0.1 ± 0.0 | 99.9 ± 0.0 | 0.0 | 0.0 | 1.0 | 6.2 ± 0.7 |
| `shared_state_x16` | 79.2 ± 0.1 | 55.1 | 19.0 | 0.2 ± 0.0 | 81.9 ± 0.1 | 17.5 ± 0.1 | 0.0 | 1.0 | 100.0 |
| `shared_state_x32` | 1.0 ± 0.0 | 31.8 | 37.0 | 13.8 ± 0.3 | 45.7 ± 0.1 | 53.4 ± 0.1 | 0.2 ± 0.0 | 1.0 | 100.0 |
| `sharded_x1` | 100.0 ± 0.0 | 98.0 | 2.0 | 0.2 ± 0.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 1.3 ± 0.8 |
| `sharded_x2` | 100.0 ± 0.0 | 96.1 | 3.0 | 0.2 ± 0.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 2.4 ± 0.6 |
| `sharded_x4` | 100.0 ± 0.0 | 92.5 | 5.0 | 0.1 ± 0.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 3.6 ± 0.6 |
| `sharded_x8` | 100.0 ± 0.0 | 84.4 | 10.0 | 0.1 ± 0.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 3.4 ± 0.4 |
| `sharded_x16` | 99.9 ± 0.0 | 72.6 | 19.0 | 0.1 ± 0.0 | 99.9 ± 0.0 | 0.0 | 0.0 | 1.0 | 8.1 ± 2.1 |
| `sharded_x32` | 78.6 ± 0.1 | 56.0 ± 0.0 | 37.0 | 0.2 ± 0.0 | 80.8 ± 0.1 | 18.5 ± 0.1 | 0.0 | 1.0 | 100.0 |
| `shared_nothing_cached_x1` | 100.0 ± 0.0 | 99.0 | 2.0 | 0.2 ± 0.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 1.0 ± 0.6 |
| `shared_nothing_cached_x2` | 100.0 ± 0.0 | 98.0 | 3.0 | 0.2 ± 0.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 2.0 ± 0.5 |
| `shared_nothing_cached_x4` | 100.0 ± 0.0 | 96.2 | 5.0 | 0.1 ± 0.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 2.9 ± 0.4 |
| `shared_nothing_cached_x8` | 100.0 ± 0.0 | 91.7 | 10.0 | 0.1 ± 0.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 2.4 ± 0.5 |
| `shared_nothing_cached_x16` | 100.0 ± 0.0 | 84.7 | 19.0 | 0.1 ± 0.0 | 100.0 ± 0.0 | 0.0 | 0.0 | 1.0 | 3.2 ± 0.3 |
| `shared_nothing_cached_x32` | 99.9 ± 0.0 | 73.5 | 37.0 | 0.1 ± 0.0 | 99.9 ± 0.0 | 0.0 | 0.0 | 1.0 | 6.4 ± 0.4 |

## Hypothesis checks (automatic)

| | check | evidence |
|---|---|---|
| ✅ | shared-state hits its ceiling first: degraded at 16× (<90% good) and collapsed at 32× (<10%) | 79% → 1% |
| ✅ | sharded holds through 16× (>95%) but also hits a ceiling by 32× (<95%) | 100% → 79% |
| ✅ | shared-nothing (serial fraction only) is still healthy at 32× (>95%) | 100% |
| ✅ | USL efficiency of shared-state falls below 40% at 32× (each replica delivers <40% of nominal capacity) | 32% |
| ✅ | compute per GOOD request at 32×: shared-state ≥ 10× shared-nothing (you pay for replicas that deliver little) | $13.77 vs $0.14 per M |
| ✅ | egress dominates the bill at 20 KB payloads (>5× compute) — shrink the payload before adding servers | 12× |

## Plots

![good_rps](ts_good_rps.svg)
![bar_good_pct.svg](bar_good_pct.svg)
![bar_usl_efficiency_pct.svg](bar_usl_efficiency_pct.svg)
![bar_replicas.svg](bar_replicas.svg)
![bar_compute_per_M_good_usd.svg](bar_compute_per_M_good_usd.svg)

## Files

`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`
