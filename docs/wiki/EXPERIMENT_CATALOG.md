# Experiment catalogue

52 experiments · generated from the registry by `tools/gen_catalog.py`.

## Level 1 — Fundamentals

Request lifecycle, arrival processes, distributions, queueing theory.

Run it: GitHub **Actions → `01-fundamentals.yml` → Run workflow**, or locally `PYTHONPATH=src python -m apisim run L1 --scale quick`.

## E01 — Sequential requests (closed loop, 1 client)

*kind:* `sim` · *variants (3):* `const_20ms`, `exp_20ms`, `lognormal_20ms`

**Hypothesis.** A single client issuing back-to-back requests experiences latency equal to service time and throughput equal to 1/service-time; no queueing occurs.

**Expected outcome.** ok_rps ≈ 1/mean_service (50 rps for 20 ms); p50≈service time; max_queue = 0.

**Design / assumptions.** Closed loop with N=1 and zero think time; the server has 1 worker.

**Primary metrics:** `ok_rps`, `p50_ms`, `p99_ms`

## E02 — Concurrent burst: 1,000 requests arrive at t=0

*kind:* `sim` · *variants (4):* `workers_1`, `workers_10`, `workers_50`, `workers_200`

**Hypothesis.** Makespan and tail latency of a simultaneous burst fall ~linearly with worker count until the burst fits in the pool; the last request waits ≈ N·S/c.

**Expected outcome.** makespan ≈ 1000×20ms/c for small c (20 s, 2 s) but the naive formula UNDER-estimates it increasingly as c grows (straggler effect: c=200 → ≈2× theory, since the last of ~5 random service rounds per worker decides the finish).

**Primary metrics:** `makespan_s`, `makespan_theory_s`, `straggler_factor`, `p99_ms`

## E03 — Fixed-rate traffic sweep vs capacity (ρ = 0.2 … 1.2)

*kind:* `sim` · *variants (7):* `rho_0.20`, `rho_0.50`, `rho_0.80`, `rho_0.90`, `rho_0.95`, `rho_1.00`, `rho_1.20`

**Hypothesis.** Mean latency follows the M/M/c curve: flat at low utilisation, hockey-stick near ρ→1, unbounded for ρ>1.

**Expected outcome.** Simulated mean latency within ~15% of the Erlang-C prediction for ρ ≤ 0.8; goodput saturates at ~500 rps; p99 explodes beyond ρ=1.

**Primary metrics:** `p99_ms`, `good_rps`, `mean_ms`

## E04 — Variable-rate traffic: ramp, sine wave, triangle

*kind:* `sim` · *variants (3):* `ramp_up`, `sine`, `triangle`

**Hypothesis.** Latency tracks instantaneous load with hysteresis: the queue built while ρ>1 drains only after load falls below capacity.

**Expected outcome.** Ramp and triangle profiles produce a queue peak that lags the load peak; a sine wave with mean utilisation 70% still breaks the SLO for a sizeable share of requests because each crest (>500 rps) leaves a backlog that drains slowly (hysteresis).

**Primary metrics:** `p99_ms`, `max_queue`, `good_pct`

## E05 — Request-size variation and head-of-line blocking

*kind:* `sim` · *variants (4):* `uniform_fifo`, `bimodal_fifo`, `bimodal_sjf`, `pareto_fifo`

**Hypothesis.** At equal mean service demand, a size mix with rare very large requests inflates tail latency (head-of-line blocking); shortest-job-first lowers median latency but starves large jobs.

**Expected outcome.** bimodal/pareto p99 ≫ uniform p99 at ρ=0.8; SJF cuts MEAN latency by ~25% (the large jobs wait) but leaves p99 essentially unchanged.

**Primary metrics:** `p50_ms`, `p99_ms`, `mean_ms`

## E06 — Service-time distributions at identical mean

*kind:* `sim` · *variants (5):* `const`, `uniform`, `exp`, `lognormal_cv2`, `pareto_a1.8`

**Hypothesis.** Same mean service time and utilisation, different variability: p99 latency is dominated by the service-time tail (Pollaczek–Khinchine).

**Expected outcome.** p99: const < uniform < exp < {lognormal cv=2, pareto α=1.8} at ρ=0.8. Pareto's signature is not p99 but its huge seed-to-seed variance (infinite variance ⇒ wide CI) and its extreme p99.9.

**Primary metrics:** `p50_ms`, `p99_ms`, `p999_ms`, `mean_ms`

## X01 — Open-loop vs closed-loop load generation under overload

*kind:* `sim` · *variants (2):* `open_750rps`, `closed_750users_think1s`

**Hypothesis.** A closed-loop generator self-throttles (coordinated omission) and hides overload; an open-loop generator keeps arriving and exposes it.

**Expected outcome.** At the same nominal demand (750 rps), open-loop shows unbounded queue growth and SLO collapse; closed-loop plateaus at capacity with bounded latency.

**Primary metrics:** `p99_ms`, `good_pct`, `max_queue`

## X03 — Arrival burstiness at EQUAL mean rate: evenly spaced (k6) vs Poisson vs phase-locked users (Locust-like)

*kind:* `sim` · *variants (6):* `constant_evenly_spaced`, `poisson`, `phase_locked_window_1.0s`, `phase_locked_window_0.5s`, `phase_locked_window_0.25s`, `phase_locked_window_0.1s`

**Hypothesis.** With a bounded queue, shedding is driven by the *shape* of arrivals, not only their mean: evenly spaced arrivals never overflow a queue that Poisson arrivals occasionally do, and phase-locked virtual users — N requests landing in a short window every second — overflow it massively, at exactly the same average rate.

**Expected outcome.** at 300 rps on 8 workers × 20 ms (capacity 400) with a 64-slot queue: constant ≈ 0 % shed < Poisson (small) < clustered(window 0.25 s) ≈ 40 %; shedding falls monotonically as the clustering window widens to 1 s (evenly spread).

**Design / assumptions.** Server = the real mock API's capacity model (E34): 8 workers, Exp(20 ms), 64-slot queue. Mean offered rate 300 rps in every variant.

**Primary metrics:** `rejected_pct`, `p99_ms`, `ok_rps`


## Level 2 — Overload & queue management

Spikes, goodput collapse, bufferbloat, disciplines, admission control, backpressure.

Run it: GitHub **Actions → `02-overload-queues.yml` → Run workflow**, or locally `PYTHONPATH=src python -m apisim run L2 --scale quick`.

## E07 — Sudden traffic spike (100 → 3,000 rps for 6 s) — queue policy comparison

*kind:* `sim` · *variants (4):* `unbounded`, `bounded_q200`, `bounded_q200_drop_expired`, `unbounded_drop_expired`

**Hypothesis.** Without bounds, a short spike leaves a backlog of zombie work (requests whose clients already timed out) that extends the outage long after the spike; bounding the queue and dropping expired work shortens recovery.

**Expected outcome.** unbounded recovery ≫ bounded; drop-expired recovers fastest; token-bucket gateway keeps goodput highest during the spike.

**Design / assumptions.** Clients time out after 1 s. 'Zombie work' = server still processes a request after its client gave up.

**Primary metrics:** `recovery_s`, `good_pct`, `wasted_responses`

## E08 — Gradual overload (ramp 50 → 1,000 rps): find the knee, observe goodput collapse

*kind:* `sim` · *variants (3):* `unbounded`, `bounded_q100`, `shed_wait_200ms`

**Hypothesis.** Throughput saturates at capacity but *goodput* (responses inside the SLO) collapses beyond the knee if queues are unbounded; bounding queueing delay preserves goodput at the cost of explicit rejections.

**Expected outcome.** Knee ≈ 500 rps for all; unbounded goodput → ~0 at the end of the ramp; bounded/shedding keeps ≈ capacity.

**Primary metrics:** `knee_rps`, `good_rps`, `rejected_pct`

## E09 — Queue saturation: bounded vs unbounded queue size at sustained 1.3× overload

*kind:* `sim` · *variants (6):* `q_0`, `q_10`, `q_50`, `q_200`, `q_1000`, `q_None`

**Hypothesis.** Small queues reject early but keep latency inside the SLO; large queues convert rejections into timeouts and wasted work (bufferbloat).

**Expected outcome.** good_pct peaks at small/moderate caps (≈ capacity/offered = 77%), a cliff appears when queue_cap/μ reaches the client timeout (Little's law), and unbounded is the worst; p99 rises with cap.

**Primary metrics:** `good_pct`, `p99_ms`, `timeout_pct`, `rejected_pct`

## E10 — Queue discipline under overload: FIFO vs LIFO vs priority vs FIFO-with-queue-timeout

*kind:* `sim` · *variants (4):* `fifo`, `lifo`, `prio`, `fifo_queue_timeout_200ms`

**Hypothesis.** Under sustained overload the discipline decides *who* suffers: priority queues protect critical traffic, LIFO protects the freshest requests, FIFO is the worst of both worlds.

**Expected outcome.** priority gives critical ≈100% success (and starves batch); FIFO collapses for everyone (<2%); LIFO and a queue-delay cap both rescue ~2/3 of ALL traffic without any notion of priority, because they stop serving requests whose clients have already given up.

**Primary metrics:** `critical_p99_ms`, `critical_ok_pct`, `batch_ok_pct`

## E11 — Admission control: 429 rate limiting vs 503 load-shedding vs priority-aware shedding

*kind:* `sim` · *variants (4):* `accept_all`, `token_bucket_450rps_429`, `queue_len_shed_503`, `priority_shed`

**Hypothesis.** Rejecting excess work early (cheaply) preserves goodput; priority-aware shedding additionally protects critical requests.

**Expected outcome.** All admission policies beat 'accept everything'; priority-aware shedding gives the best critical success rate.

**Primary metrics:** `good_pct`, `critical_ok_pct`, `rejected_pct`

## E12 — Backpressure: unbounded buffer vs drop-on-full vs blocking the producer

*kind:* `sim` · *variants (3):* `unbounded_buffer`, `drop_on_full`, `block_producer`

**Hypothesis.** Backpressure converts silent loss/latency inside the system into explicit lag at the source: nothing is lost, buffer memory stays bounded.

**Expected outcome.** unbounded: queue (memory) grows without bound; drop: loses ≈ (λ−μ)/λ of items; block: 0 loss, bounded buffer, producer lag grows.

**Design / assumptions.** A pipeline stage with buffer cap 100. Latency is measured end-to-end from the moment the item was *produced*.

**Primary metrics:** `lost_pct`, `max_queue`, `max_source_backlog`, `p99_ms`


## Level 3 — Distributed architecture

Load balancing, fan-out, shared database, caching, stampede, pool sizing.

Run it: GitHub **Actions → `03-distributed-architecture.yml` → Run workflow**, or locally `PYTHONPATH=src python -m apisim run L3 --scale quick`.

## E13 — Load-balancing algorithms on 4 identical replicas (high service-time variance)

*kind:* `sim` · *variants (4):* `random`, `rr`, `p2c`, `lc`

**Hypothesis.** State-aware balancing (least-connections, power-of-two-choices) cuts tail latency vs oblivious round-robin/random because it avoids queueing behind long jobs.

**Expected outcome.** p99: lc ≈ p2c < rr < random at ρ=0.85 with lognormal(cv=2) service times.

**Primary metrics:** `p99_ms`, `p50_ms`, `good_pct`

## E14 — Heterogeneous instances (2/4/8/16 workers): capacity-blind vs capacity-aware routing

*kind:* `sim` · *variants (4):* `rr`, `wrr`, `lc`, `ewma`

**Hypothesis.** Capacity-blind round-robin overloads the smallest instance; weighted/least-load/EWMA routing uses the fleet's full capacity.

**Expected outcome.** rr goodput ≪ wrr/lc/ewma at 80% of total capacity.

**Primary metrics:** `good_pct`, `p99_ms`, `timeout_pct`

## E15 — Microservice fan-out: tail-latency amplification and hedged requests

*kind:* `sim` · *variants (5):* `n1`, `n5`, `n20`, `n50`, `n20_hedged_30ms`

**Hypothesis.** A request that waits for N parallel sub-calls inherits the max of N latencies; p99 grows with N even when every leaf is healthy. Hedging the slowest calls recovers most of the loss at small extra load.

**Expected outcome.** p99(N=50) ≫ p99(N=1); hedged N=20 p99 < unhedged N=20 p99.

**Primary metrics:** `p99_ms`, `p50_ms`, `leaf_calls_per_req`

## E16 — Shared-database bottleneck: scaling app replicas does not scale throughput

*kind:* `sim` · *variants (5):* `app_x1`, `app_x2`, `app_x4`, `app_x8`, `app_x8_db2x`

**Hypothesis.** When app instances share a fixed-capacity database, throughput rises with replicas only until the DB saturates; beyond that more replicas add queueing, not capacity.

**Expected outcome.** ok_rps plateaus near DB capacity (500 rps) for 4 and 8 replicas; doubling DB capacity lifts the plateau.

**Primary metrics:** `ok_rps`, `good_rps`, `p99_ms`

## E17 — Cache simulation: hit ratio, DB offload and latency (Zipf popularity, LRU)

*kind:* `sim` · *variants (4):* `cache_0`, `cache_200`, `cache_2000`, `cache_8000`

**Hypothesis.** With skewed (Zipf) key popularity a small LRU cache absorbs most traffic, moving the system from DB-bound to cache-bound.

**Expected outcome.** hit ratio rises with cache size (≈0 → ≈85%); DB load falls proportionally; good% jumps once DB load < DB capacity (500 rps).

**Primary metrics:** `hit_ratio_pct`, `db_rps`, `good_pct`, `p99_ms`

## E18 — Worker-pool sizing with CPU contention (8 cores, I/O-bound handlers)

*kind:* `sim` · *variants (6):* `pool_4`, `pool_8`, `pool_16`, `pool_32`, `pool_64`, `pool_128`

**Hypothesis.** Throughput rises with pool size while workers wait on I/O, peaks once cores saturate, then falls because of context-switch overhead: bigger pools are not always better.

**Expected outcome.** ok_rps(4) < ok_rps(32…64) and ok_rps(128) < peak.

**Design / assumptions.** service = 15 ms I/O wait + 5 ms CPU; CPU part is stretched by busy/cores and a 1%/extra-thread switching tax.

**Primary metrics:** `ok_rps`, `p99_ms`, `util_pct`

## X02 — Cache stampede (thundering herd) on a hot key: none vs single-flight vs stale-while-revalidate

*kind:* `sim` · *variants (3):* `no_protection`, `single_flight`, `stale_while_revalidate`

**Hypothesis.** When a hot key expires, every concurrent request misses and hits the expensive backend at once; coalescing or serving stale data removes the spike.

**Expected outcome.** DB peak load: none (≈80 identical queries per expiry) ≫ single-flight = SWR (1 query); p99: none ≈ several backend calls queued, single-flight ≈ ONE backend call, SWR ≈ cache latency (the refresh is hidden).

**Primary metrics:** `db_peak_rps`, `p99_ms`, `good_pct`


## Level 4 — Resilience & failure simulation

Failures, timeouts, retry storms, circuit breakers, cascades, recovery.

Run it: GitHub **Actions → `04-resilience-failure-simulation.yml` → Run workflow**, or locally `PYTHONPATH=src python -m apisim run L4 --scale quick`.

## E19 — Random server failures: success rate with and without client retries

*kind:* `sim` · *variants (6):* `p1_none`, `p1_retry3`, `p5_none`, `p5_retry3`, `p20_none`, `p20_retry3`

**Hypothesis.** Independent retries convert a per-attempt failure probability p into an end-to-end failure probability p^k — as long as the extra load does not push the server into overload.

**Expected outcome.** ok% ≈ 100·(1−p) without retries and ≈ 100·(1−p³) with 3 attempts (≤1 pt error at ρ=0.5).

**Primary metrics:** `ok_pct`, `theory_ok_pct`, `attempts_per_req`

## E20 — Client timeouts vs server behaviour: false failures, zombie work and deadline propagation

*kind:* `sim` · *variants (7):* `t40ms`, `t80ms`, `t160ms`, `t640ms`, `t2000ms`, `overload_t500ms_no_deadline_prop`, `overload_t500ms_deadline_prop`

**Hypothesis.** Too-short timeouts create false failures *and* wasted server work; long timeouts hold resources. Deadline propagation (server drops expired work) only helps when zombies come from queue wait, i.e. under overload — not when they come from slow in-service tails.

**Expected outcome.** (a) at ρ=0.85 timeout_pct falls monotonically as the timeout grows; deadline propagation barely helps (zombies are mid-service). (b) at ρ=1.05 deadline propagation prevents congestive collapse: goodput stays near capacity instead of ~0.

**Primary metrics:** `timeout_pct`, `wasted_responses`, `good_rps`, `good_pct`

## E21 — Retry amplification & metastable failure: 30 s capacity dip at ρ=0.8 (headline experiment)

*kind:* `sim` · *variants (7):* `none`, `immediate_x3`, `fixed100ms_x3`, `exp_x4`, `expjitter_x4`, `expjitter_x4+budget10%`, `expjitter+budget+breaker`

**Hypothesis.** Aggressive retries during a transient capacity dip multiply offered load, create zombie work and can leave the system overloaded *after* the trigger is gone (metastable failure). Backoff + jitter helps; retry budgets and circuit breakers prevent amplification.

**Expected outcome.** immediate retries: highest attempts/request and worst (possibly infinite) recovery; no-retry recovers by draining; budget(+breaker) variants bound amplification (≤≈1.1×) and recover quickest.

**Design / assumptions.** Naive server: unbounded FIFO queue, no deadline propagation (worst realistic case). Capacity 500→250 rps for t∈[20,50).

**Primary metrics:** `attempts_per_req`, `peak_attempts_rps`, `recovery_s`, `good_pct`

## E22 — Circuit breakers during a 30 s hard outage and a cold-start restart

*kind:* `sim` · *variants (4):* `no_breaker_retry3`, `breaker_open1s`, `breaker_open5s`, `breaker_open30s`

**Hypothesis.** A breaker fails fast (protecting clients and the backend) and its half-open probing re-admits traffic gradually; its open-duration is a trade-off between protection and recovery speed.

**Expected outcome.** With a breaker: far fewer calls reach the dead backend, failures return in ~0 ms; an overly long open window delays recovery after the backend is healthy again.

**Primary metrics:** `backend_calls_in_outage`, `fail_p50_ms`, `recovery_s`, `good_pct`

## E23 — Cascading failure across gateway → service A → database B, and mitigations

*kind:* `sim` · *variants (5):* `baseline_retries_both_layers`, `no_inner_retry`, `backoff_budget_both`, `breaker_at_A+budget`, `shed_at_A+short_timeouts`

**Hypothesis.** A slow leaf (B) blocks A's workers, A's queue grows, callers time out and retry: a local slowdown becomes a system-wide outage. The *outer* retry layer (gateway → A, unbounded queue) dominates the collapse; A's finite worker pool acts as a bulkhead for B. Budgets, breakers and load-shedding at A contain the blast radius.

**Expected outcome.** baseline: ~3.5× attempts per request and no recovery after B heals; inner retries are second-order (|Δgood%|<5 pts vs no-inner-retry); budget+breaker or shedding at A recover in seconds with good%>75.

**Design / assumptions.** Note (finding): A's 40 blocked workers cap concurrent calls into B, so B's queue stays short and a *generous* inner timeout
    (1 s) never fires — a worker pool is an implicit bulkhead. Layered retries bite when the inner timeout (here 80 ms, 4× B's healthy latency)
    is tight relative to B's stressed latency, which is common in real configs.

**Primary metrics:** `attempts_per_req`, `b_load_multiplier`, `recovery_s`, `good_pct`

## E24 — Outage recovery: backlog draining time vs utilisation, and elastic catch-up

*kind:* `sim` · *variants (4):* `rho_0.5`, `rho_0.7`, `rho_0.9`, `rho_0.9_catchup_2x`

**Hypothesis.** After a consumer outage of length T the backlog λT drains at rate (μ−λ): drain time = λT/(μ−λ) blows up as ρ→1; temporarily doubling consumers shortens it dramatically.

**Expected outcome.** Simulated drain time within ~25% of λT/(μ−λ) for ρ=0.5/0.7/0.9; the 2× catch-up variant drains >2× faster than ρ=0.9 baseline.

**Primary metrics:** `drain_s`, `theory_drain_s`, `max_queue`


## Level 5 — Research: adaptive control & optimisation

Adaptive limits, gray failure, EDF, fairness, autoscaling, Pareto search.

Run it: GitHub **Actions → `05-research-optimization.yml` → Run workflow**, or locally `PYTHONPATH=src python -m apisim run L5 --scale quick`.

## E25 — Adaptive rate limiting (AIMD concurrency limit) vs static limits when capacity changes

*kind:* `sim` · *variants (4):* `no_limit`, `static_450rps`, `static_250rps`, `adaptive_aimd`

**Hypothesis.** A static limit is right for only one capacity: tuned for the healthy state it fails to protect during degradation; tuned for the degraded state it wastes capacity. An AIMD limiter driven by observed latency tracks capacity without being told.

**Expected outcome.** adaptive: highest good% over the whole run; static_450 collapses in the dip; static_250 rejects ~half of the healthy-period traffic.

**Primary metrics:** `good_pct`, `win_good_pct`, `rejected_pct`, `p99_ms`

## E26 — Gray failure: latency-aware routing when one replica silently degrades (4× slower, still 'healthy')

*kind:* `sim` · *variants (5):* `rr`, `random`, `p2c`, `lc`, `ewma`

**Hypothesis.** Health checks do not see a replica that answers slowly; round-robin keeps sending it 25% of traffic. Routing on observed load or latency (least-connections, EWMA) steers around it.

**Expected outcome.** rr loses a large share of requests; lc/p2c/ewma stay >95% good.

**Primary metrics:** `win_good_pct`, `good_pct`, `p99_ms`, `timeout_pct`

## E27 — Deadline-aware scheduling: FIFO vs priority vs EDF (earliest-deadline-first) at 1.15× load

*kind:* `sim` · *variants (4):* `fifo`, `priority`, `edf`, `edf+drop_expired`

**Hypothesis.** When classes have different deadlines, scheduling by deadline (EDF) wastes the least work; priority protects the critical class but starves others; FIFO misses deadlines for everyone.

**Expected outcome.** EDF (+ expired-work dropping) achieves the highest overall success; priority has the best critical success.

**Primary metrics:** `ok_pct`, `critical_ok_pct`, `normal_ok_pct`, `batch_ok_pct`

## E28 — Multi-tenant fairness: noisy neighbour vs FIFO, DRR fair queueing and per-tenant quotas

*kind:* `sim` · *variants (3):* `fifo`, `drr_fair_queue`, `per_tenant_quota_60rps`

**Hypothesis.** Under FIFO a heavy tenant takes service in proportion to its arrival rate and degrades everyone; deficit-round-robin with per-tenant queue bounds (or quotas) approaches max-min fairness.

**Expected outcome.** Jain index of throughput relative to max-min fair share: drr/quota ≫ fifo; light tenants keep >90% success under drr.

**Primary metrics:** `maxmin_jain`, `light_ok_pct`, `heavy_ok_pct`, `ok_rps`

## E29 — Predictive vs reactive autoscaling (15 s provisioning delay, oscillating demand)

*kind:* `sim` · *variants (4):* `static_low_10`, `static_peak_30`, `reactive`, `predictive_holt`

**Hypothesis.** Because capacity arrives late, reactive scaling is always one step behind a rising load; trend-aware (Holt) prediction scales early, trading a little cost for fewer SLO violations.

**Expected outcome.** predictive good% ≥ reactive good%; both far cheaper than static peak provisioning; static_low violates the SLO at every crest.

**Primary metrics:** `good_pct`, `worker_seconds`, `p99_ms`

## E30 — Multi-objective configuration search: p99 latency × failure rate × cost (Pareto front)

*kind:* `sim` · *variants (16):* `w8_q20_t250`, `w8_q20_t1000`, `w8_q200_t250`, `w8_q200_t1000`, `w10_q20_t250`, `w10_q20_t1000`, `w10_q200_t250`, `w10_q200_t1000`, `w14_q20_t250`, `w14_q20_t1000`, `w14_q200_t250`, `w14_q200_t1000`, `w20_q20_t250`, `w20_q20_t1000`, `w20_q200_t250`, `w20_q200_t1000`

**Hypothesis.** No single (workers, queue cap, timeout) setting is best on all objectives; the set of non-dominated configurations is the real answer and many 'reasonable' settings are strictly dominated.

**Expected outcome.** A Pareto front with ≥2 configurations spanning a cost range; several configurations are dominated.

**Primary metrics:** `p99_ms`, `fail_pct`, `worker_seconds`


## Level 6 — Frontier: intelligent systems

Forecasting, Q-learning controllers, digital twin, multi-region, self-healing.

Run it: GitHub **Actions → `06-intelligent-systems.yml` → Run workflow**, or locally `PYTHONPATH=src python -m apisim run L6 --scale quick`.

## E31 — Workload forecasting: which predictor for a seasonal + trending + bursty request rate?

*kind:* `analytic` · *variants (7):* `naive`, `moving_avg_10`, `ewma`, `holt`, `seasonal_naive`, `seasonal+residual`, `seasonal_median3`

**Hypothesis.** On workloads with strong seasonality, seasonal predictors dominate at long horizons while simple smoothers win at h=1; ignoring seasonality is costly exactly when the horizon is comparable to the provisioning delay.

**Expected outcome.** MAPE(h=30): all seasonal predictors ≈2× better than non-seasonal; trend extrapolation (Holt) is WORSE than naive at long horizons; a robust median over the last 3 cycles beats a single-cycle copy because it does not echo past bursts; at h=1 simple smoothing is competitive.

**Primary metrics:** `mape_h1`, `mape_h30`, `under_pred_pct_h30`

## E32 — Learned admission control (tabular Q-learning) vs hand-tuned policies on random spike workloads

*kind:* `learning` · *variants (5):* `accept_all`, `queue_threshold_60`, `token_bucket_450`, `aimd_concurrency`, `q_learning`

**Hypothesis.** A tiny RL agent observing (queue length, arrival rate) can learn to shed load before queues blow up, approaching hand-tuned heuristics without being told the capacity.

**Expected outcome.** Q-learning ≫ accept-all and reaches ≥60% of the best tuned heuristic's goodput on held-out spike schedules. Honest expectation: a tiny tabular agent does NOT yet match a well-tuned threshold/AIMD (open research item: reward design, function approximation, more training).

**Primary metrics:** `good_pct`, `rejected_pct`, `p99_ms`

## E33 — Learned autoscaling (tabular Q-learning) vs reactive / predictive / static provisioning

*kind:* `learning` · *variants (5):* `static_8`, `static_24`, `reactive`, `predictive_holt`, `q_learning`

**Hypothesis.** A learned scaler can trade SLO attainment against cost from experience; it should beat under-provisioning and cost less than peak provisioning.

**Expected outcome.** RL good% > static_8 and RL cost < static_24; compared with reactive/predictive it is competitive but not guaranteed better (reported honestly).

**Primary metrics:** `good_pct`, `worker_seconds`, `p99_ms`

## E34 — Digital-twin validation: calibrated simulator vs a real mock API under real load (k6 / Locust / stdlib generator)

*kind:* `hybrid` · *variants (1):* `no_data_skipped`

**Hypothesis.** A queueing model with calibrated service time, worker count and queue bound predicts the latency/throughput curve of a real service within engineering tolerance — until the real system's unmodelled effects (GIL, scheduler, network) dominate.

**Expected outcome.** Throughput within ~12% everywhere; p50 within ~35% below 85% utilisation; larger errors near saturation are expected and are themselves a result.

**Primary metrics:** `p50_ms`, `meas_p50_ms`, `p50_err_pct`, `ok_rps_err_pct`, `achieved_load_pct`

## E35 — Multi-region failover: regional outage, spill-over cascades and headroom

*kind:* `sim` · *variants (4):* `no_failover`, `failover_no_headroom`, `failover_headroom_+40%`, `failover_load_shed`

**Hypothesis.** Counter-intuitive: naive failover without headroom is WORSE overall than no failover (survivors run at 105% load, queues grow, everything times out); headroom (+40%) or shedding rescues region-1 users while protecting the others. Metrics are taken inside the outage window so results do not depend on run length.

**Expected outcome.** inside the outage window: no_failover → region-1 users ≈0–25% good, others 100%; naive failover → region-1 AND survivors degrade together; headroom/shed → region-1 >85% with survivors >95%.

**Primary metrics:** `win_r1_good_pct`, `win_other_good_pct`, `win_good_pct`, `p99_ms`

## E36 — Self-healing: random instance crashes with health-check ejection, auto-restart and N+1 redundancy

*kind:* `sim` · *variants (4):* `manual_recovery_60s`, `auto_restart_no_retry`, `auto_restart+retry+ejection`, `auto+retry+ejection+spare(N+1)`

**Hypothesis.** Availability depends on detection delay, restart time and spare capacity; automation (health checks + restart + retries) beats manual recovery, and one spare replica is what keeps the SLO when an instance is down.

**Expected outcome.** good%: manual < auto-restart without retries < auto+retries+ejection < auto+retries+N+1.

**Primary metrics:** `good_pct`, `ok_pct`, `p99_ms`


## Level 7 — Security & abuse scenarios

Credential stuffing, complexity DoS, slowloris, cache-busting, enumeration, retry herds, fail-open.

Run it: GitHub **Actions → `07-security-abuse-simulation.yml` → Run workflow**, or locally `PYTHONPATH=src python -m apisim run L7 --scale quick`.

## S01 — Credential stuffing on /login: per-IP limits vs account lockout vs layered defence

*kind:* `sim` · *variants (5):* `none`, `per_ip_1rps`, `account_lockout`, `global_90rps`, `layered`

**Hypothesis.** A botnet that rotates >300 IPs at <1 req/s each slips under per-IP limits; account lockout stops the attack but locks out *legitimate* users (lockout-DoS); layered defence (IP reputation + soft lockout that spares trusted devices) protects both availability and accounts.

**Expected outcome.** none/per_ip: legit users starved by the flood; lockout: attack blocked but legit lockouts high; layered: lowest compromised accounts AND highest legit success.

**Design / assumptions.** Login = 100 ms hashing, 8 workers (80 rps). Legit 30 rps (8% typos, from 100 trusted IPs). Bot 300 rps over 400 IPs (0.75 rps/IP), hit-rate 0.3%.

**Primary metrics:** `legit_ok_pct`, `bot_processed_rps`, `compromised_accounts`, `legit_locked_pct`

## S02 — Algorithmic-complexity DoS (expensive GraphQL-style queries): request-count vs cost-based limiting

*kind:* `sim` · *variants (4):* `none`, `rps_limit_25_per_client`, `cost_limit_40_units_per_client`, `cost_limit+max_complexity_10`

**Hypothesis.** A client sending few but very expensive requests is invisible to request-rate limits; limiting by *cost units* (and rejecting over-complex queries) protects other tenants.

**Expected outcome.** request-count limit: legit still starved; cost-based limit + max-complexity cap: legit ≈100%.

**Design / assumptions.** Capacity 500 cost-units/s. 20 legit clients × 20 rps × cost 1 = 400 u/s. Attacker: 8 rps × cost 40 = 320 u/s (only 2% of requests, 44% of load).

**Primary metrics:** `legit_ok_pct`, `legit_p99_ms`, `attacker_cost_share_pct`

## S03 — Slowloris-style connection exhaustion: header timeouts, per-IP caps, async front-ends

*kind:* `sim` · *variants (5):* `no_defence`, `read_timeout_5s`, `read_timeout_1s`, `per_ip_conn_cap_5`, `async_frontend_10k_slots`

**Hypothesis.** A handful of slow clients can pin a fixed pool of connection slots; short server-side read timeouts, per-IP connection caps or an event-driven front-end with a large slot budget neutralise it.

**Expected outcome.** no defence: legit starved; each defence restores legit >95%; timeout shortens attacker slot occupancy.

**Design / assumptions.** 200 connection slots. Legit: 100 rps × 20 ms. Attacker: 20 new conns/s from 30 IPs, each held ~30 s.

**Primary metrics:** `legit_ok_pct`, `legit_p99_ms`, `util_pct`

## S04 — Cache-busting attack (random query params): cache-key normalisation and miss-rate limiting

*kind:* `sim` · *variants (4):* `no_protection`, `normalise_cache_keys`, `limit_misses_per_client_20rps`, `both`

**Hypothesis.** Appending unique junk parameters defeats the cache and routes attacker traffic to the database; canonicalising cache keys (ignore unknown params) or limiting uncached requests per client removes the amplification.

**Expected outcome.** none: DB saturated, legit hit hard; normalise_keys: attacker collapses to one cached key; miss-limit: bounds DB load.

**Primary metrics:** `legit_ok_pct`, `db_rps`, `legit_p99_ms`

## S05 — Object-ID enumeration (BOLA/IDOR) — defence-in-depth vs root-cause fix

*kind:* `analytic` · *variants (4):* `no_controls`, `rate_limit_20rps_per_token`, `sequential_id_detector_blocks_after_25`, `object_level_authz`

**Hypothesis.** Rate limits and anomaly detection only *slow* an enumeration attack (records leak until detection); only the root-cause authorisation check reduces leakage to zero.

**Expected outcome.** exposed records: none ≫ rate_limit > sequential_detector ≫ object_authz (=0).

**Design / assumptions.** Attacker holds one valid token and walks /api/items/{id} sequentially at 200 req/s for 120 s. 80% of ids exist, none belong to the attacker.

**Primary metrics:** `records_exposed`, `attacker_requests`, `detect_time_s`

## S06 — Rate-limit window herd: naive Retry-After alignment vs jittered Retry-After

*kind:* `sim` · *variants (3):* `retry_aligned_to_window`, `retry_aligned+jitter`, `retry_expjit`

**Hypothesis.** When every throttled client retries exactly at the next window boundary, rejected load re-arrives as a synchronized burst, wasting the new window's quota on stale requests; adding jitter to Retry-After spreads it out.

**Expected outcome.** aligned retries: higher peak-to-mean attempt rate and lower success than jittered; both worse than ideal.

**Design / assumptions.** Fixed-window limiter: 300 requests per 1 s window. Offered 420 rps Poisson; clients retry up to 6 times.

**Primary metrics:** `ok_pct`, `peak_to_mean_attempts`, `p99_ms`

## S07 — AuthN dependency outage: fail-closed vs fail-open vs local token verification

*kind:* `sim` · *variants (3):* `fail_closed`, `fail_open`, `local_jwt_verification`

**Hypothesis.** When the identity provider degrades, fail-closed protects security but destroys availability; fail-open keeps the lights on but accepts unauthenticated calls; verifying signed tokens locally (cached keys) gives both — at the cost of revocation lag.

**Expected outcome.** fail_closed: legit availability collapses during the IdP incident; fail_open: unauthorised requests accepted; local_jwt: ≈100% availability and only revoked-token leakage.

**Primary metrics:** `win_ok_pct`, `legit_ok_pct`, `unauthorised_accepted`, `p99_ms`


## Level 8 — Agentic AI & data pipelines

LLM rate limits, runaway loops, tool fan-out, poison messages, bulk fetching.

Run it: GitHub **Actions → `09-agentic-and-pipelines.yml` → Run workflow**, or locally `PYTHONPATH=src python -m apisim run L8 --scale quick`.

## A01 — Fleet of 60 agents vs an LLM API with RPM + TPM limits: naive retries, backoff, Retry-After, client-side pacing

*kind:* `sim` · *variants (4):* `naive_immediate_retry`, `exp_backoff_jitter`, `retry_after_1s`, `shared_pacer_to_limits`

**Hypothesis.** The provider's limit — not the retry strategy — bounds useful throughput; the strategies differ in how many calls (cost, abuse-detection risk, quota burn) they waste and in the latency tail they pay. Naive retries hit the limit with ~28 calls per task; backoff cuts calls ≥5× but stretches the tail; a shared pacer wastes none.

**Expected outcome.** all strategies complete within ~30% of the same throughput; naive: >90% of calls are 429s; pacer: ~0%; backoff p99 > naive p99 (politeness is paid in latency).

**Design / assumptions.** Provider limits: 10 requests/s and 20k tokens/s (TPM 1.2M). A call uses ~2k tokens × size; generation takes ~3 s × size. 60 agents loop: think 0.2 s → call.

**Primary metrics:** `completed_per_min`, `rate_limited_pct`, `calls_per_task`, `p99_ms`

## A02 — Runaway agent loops and denial-of-wallet: step caps, token budgets, loop detection

*kind:* `analytic` · *variants (5):* `no_guard`, `max_steps_25`, `token_budget_40k`, `loop_detection_8_repeats`, `all_guards`

**Hypothesis.** A small fraction of tasks that never terminate (tool-error loops) can dominate spend. Blunt caps bound the worst case but also kill legitimately long tasks; semantic loop detection removes almost all waste without hurting success.

**Expected outcome.** no guard: ~30% of tokens wasted, worst task ≈ 870k tokens; caps: max cost bounded (~40k) but waste stays ≈17% and success −2.6 pts; loop detection: waste ≈3% with no success loss.

**Design / assumptions.** 5,000 tasks. 97% healthy: steps ~ 3+Geom(p=0.25) (mean ≈ 6.0), success. 3% stuck: agent repeats the same failing tool call with prob 0.99 per step (mean ≈ 100 steps) and never succeeds.
    Each step costs ~1.5k tokens (lognormal). 2% of healthy tasks are legitimately long (≈ 30–60 steps).

**Primary metrics:** `wasted_token_pct`, `cost_per_success_ktok`, `max_task_ktok`, `success_pct`

## A03 — Agent tool fan-out (20 parallel tool calls, heavy-tailed + 5% failing): wait-all vs quorum vs hedging

*kind:* `sim` · *variants (6):* `wait_all_20`, `quorum_18_of_20`, `quorum_16_of_20`, `quorum_14_of_20`, `wait_all_20+hedge_2s`, `quorum_16+hedge_2s`

**Hypothesis.** Strict wait-all makes agent success ≈ 0.95²⁰ ≈ 36% and latency the max of 20 heavy tails. Returning at a quorum with a deadline trades completeness for success and tail latency along a smooth curve; hedging trims the tail further.

**Expected outcome.** success rises and p99 falls as the quorum is relaxed (20→18→16→14 of 20); q16 gives >90% success with p99 >3× lower than wait-all; completeness ≈ quorum/20.

**Primary metrics:** `ok_pct`, `p99_ms`, `completeness_pct`, `p50_ms`

## A04 — Streaming/ETL pipeline: poison messages (in-place retry vs re-queue vs DLQ), sink slowdown, elastic consumers

*kind:* `sim` · *variants (5):* `blocking_retry_in_place`, `requeue_forever`, `dlq_after_3`, `dlq+elastic_by_arrival_rate`, `dlq+elastic_backlog_aware`

**Hypothesis.** Retrying a poison message IN PLACE pins a consumer: a handful of them stall the whole pipeline. Re-queueing forever does not stall FIFO flow but burns spare capacity and inflates latency. A dead-letter queue (DLQ) after N attempts restores flow; elastic consumers shrink the backlog after a sink slowdown.

**Expected outcome.** blocking in-place retry: processed share collapses; re-queue forever: ~100% processed but latency/attempts inflated; DLQ: ≈99.5% processed (0.5% parked) with normal latency; +elastic: smaller backlog peak.

**Design / assumptions.** Events 300/s; consumers 10 × 20 ms (500/s). 0.5% poison messages always fail. Sink slows to 30% speed during t∈[60,120).

**Primary metrics:** `processed_pct`, `dlq_pct`, `attempts_per_req`, `p99_ms`, `max_queue`

## A05 — Bulk data fetching under an API quota: page size × parallelism × retry discipline

*kind:* `sim` · *variants (6):* `page100_c1`, `page100_c8`, `page100_c64`, `page1000_c8`, `page1000_c64`, `page100_c64_no_backoff`

**Hypothesis.** Under a request-rate quota, throughput is bought with page size, not parallelism: bigger pages cut the number of requests; excess parallelism just buys 429s; retry discipline decides whether the quota is wasted.

**Expected outcome.** 100k records: (100/page, 1 worker) slowest; (1000/page, 8) fastest; (100, 64) hits the quota and wastes calls; no-backoff retries inflate attempts.

**Design / assumptions.** API quota 50 req/s (burst 50). Latency = 30 ms + 0.2 ms/record. 100,000 records to fetch.

**Primary metrics:** `completion_s`, `records_per_s`, `rate_limited_pct`, `attempts_per_page`


## Level 9 — Scaling & economics

User growth, coordination overhead (USL), cost per good request.

Run it: GitHub **Actions → `12-full-suite.yml` → Run workflow**, or locally `PYTHONPATH=src python -m apisim run L9 --scale quick`.

## E37 — Scaling with user growth: USL coordination overhead and the cost per GOOD request (compute + egress)

*kind:* `sim` · *variants (18):* `shared_state_x1`, `shared_state_x2`, `shared_state_x4`, `shared_state_x8`, `shared_state_x16`, `shared_state_x32`, `sharded_x1`, `sharded_x2`, `sharded_x4`, `sharded_x8`, `sharded_x16`, `sharded_x32`, `shared_nothing_cached_x1`, `shared_nothing_cached_x2`, `shared_nothing_cached_x4`, `shared_nothing_cached_x8`, `shared_nothing_cached_x16`, `shared_nothing_cached_x32`

**Hypothesis.** Provisioning replicas linearly with users (target ρ=0.7 from NOMINAL capacity) works only if capacity is linear. With coordination overhead the effective capacity per replica falls as the fleet grows (USL), so every architecture has a growth ceiling — shared-state hits it near 16× and collapses at 32× even though the autoscaler did exactly what it was told; sharding moves the ceiling out; shared-nothing moves it beyond the range tested. Cost per *good* request explodes where goodput collapses; at typical payload sizes egress dominates compute.

**Expected outcome.** ceilings ordered shared_state (16×–32×) < sharded (32×) < shared-nothing (>32×); USL efficiency ≈97% → ≈32% for shared-state; compute per good request explodes where goodput collapses; egress/compute ratio ≫ 1 at 20 KB.

**Design / assumptions.** N = ceil(load / (0.7 × 500)) replicas of 10 workers × Exp(20 ms). Service time on every replica is stretched by the USL factor for fleet size N.
    Cost = replica-hours + egress. Payload 20 KB (also reported at 2 KB and 200 KB).

**Primary metrics:** `good_pct`, `usl_efficiency_pct`, `replicas`, `compute_per_M_good_usd`

