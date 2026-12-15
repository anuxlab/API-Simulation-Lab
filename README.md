<p align="center">
  <img src="assets/logo.svg" alt="API Simulation Lab" width="640"/>
</p>

<p align="center">
  <a href="https://github.com/anuxlab/API-Simulation-Lab/actions/workflows/00-ci-validate.yml"><img alt="CI" src="https://github.com/anuxlab/API-Simulation-Lab/actions/workflows/00-ci-validate.yml/badge.svg"></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.9%2B-3776AB?logo=python&logoColor=white">
  <img alt="Dependencies" src="https://img.shields.io/badge/runtime%20deps-0-brightgreen">
  <img alt="Experiments" src="https://img.shields.io/badge/experiments-52-0072B2">
  <img alt="Workflows" src="https://img.shields.io/badge/workflows-14%20manual%20%2B%20CI-2088FF?logo=githubactions&logoColor=white">
  <img alt="Case studies" src="https://img.shields.io/badge/real%20incident%20case%20studies-10-D55E00">
  <img alt="Runner" src="https://img.shields.io/badge/runs%20on-free%20GitHub%20runners-181717?logo=github">
  <img alt="k6" src="https://img.shields.io/badge/k6-open%20model-7D64FF?logo=k6&logoColor=white">
  <img alt="Locust" src="https://img.shields.io/badge/Locust-supported-1B7F3A">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-blue">
</p>

<h3 align="center">Simulate API overload. Break it safely. Learn how to fix it.</h3>

<p align="center">
A zero-dependency <b>discrete-event simulator</b> plus a <b>hybrid real-load test-bench</b> for studying overload, retry storms,
cascading failure, abuse, <b>AI-agent</b> and <b>data-pipeline</b> workloads — built to run <b>entirely on free GitHub Actions runners</b>,
with every run committing its raw logs, CSVs, plots and summaries back to the repository.
</p>

---

## Table of contents
[Why](#why-this-exists) · [Gallery](#gallery) · [Case studies](#real-world-case-studies) · [At a glance](#at-a-glance) · [Quick start](#quick-start) · [Architecture](#architecture) · [Experiment catalogue](#experiment-catalogue) · [Workflows](#github-actions-workflows) · [Results](#latest-results) · [Key findings](#key-findings) · [Validation](#validation-does-the-simulator-match-reality) · [Benchmarks](#scale-and-speed) · [Commands](#command-reference) · [Repo layout](#repository-layout) · [Methodology](#methodology) · [Limitations](#limitations-and-safe-use) · [Roadmap](#roadmap) · [References](#references) · [License](#license)

## Why this exists

Traffic is increasingly produced by **machines**: cron fleets, ETL pipelines, webhooks and **AI agents** that loop, fan out to dozens of tools and retry aggressively. The failure modes — goodput collapse, retry amplification, metastable failure, quota exhaustion, abuse — are well documented but hard to *feel* until you cause one. This lab lets you cause them deliberately, cheaply and reproducibly, then compare the **policies** (queueing, admission, retries, breakers, routing, scaling, shedding) that prevent them.

> The goal is **not** "we simulated 10 million requests". It is: *under this workload, policy A gives p99 = X and goodput = Y while policy B collapses — here is why, here is the evidence, here is the config.*

## At a glance

| | |
|---|---|
| **Experiments** | **52** in 9 levels (beginner → research), each with hypothesis, variants, seeds, 95 % CIs and **executable hypothesis checks** — **150/153** passed at `full` scale (10 seeds) on GitHub runners; the 3 misses exposed a design flaw we then fixed |
| **Engine** | Stdlib-only DES · **10 M logical requests in 116 s, 17.8 MB RAM** (GitHub runner) · deterministic by seed |
| **Fidelity** | Matches Erlang-C (M/M/c) mean latency within **0.2–1.5 %** (ρ 0.2–0.95, 10 seeds, GitHub runner) |
| **Sim-to-real** | Calibrated twin predicted a real mock API's throughput within **0.8–2.0 %**, p50 within 3.5–8.5 % (k6 / stdlib on GitHub runners) — and showed that **Locust, not the server, changed** the load |
| **Real-load tools** | stdlib open-loop generator · **k6** (`constant-arrival-rate`) · **Locust** against a mock API with 429 / 503 / 500 / lockout |
| **Case studies** | 10 publicly documented incidents (AWS, Cloudflare, Google, GitHub, Slack, OpenAI, Stripe) mapped to experiments and prevention patterns |
| **Patterns** | 12 overload-safety patterns as **tested** stdlib code (`examples/patterns.py`, 12 tests) + an API-contract checklist |
| **Security** | 7 abuse/DoS scenarios + a defensive OWASP-API-Top-10-mapped probe (7 planted weaknesses found, 0 in secure mode — confirmed on GitHub) |
| **Agentic / pipelines** | LLM RPM/TPM quotas · runaway loops · tool fan-out · poison messages & DLQ · bulk fetching |
| **Scaling & cost** | USL growth ceilings, cost per *good* request (compute + egress) |
| **Automation** | 14 manual workflows + CI; matrix-parallel; raw logs + data **committed back** |
| **Tests** | 27 unit/statistical/pattern tests |

## Gallery

<p align="center"><img src="docs/images/F06c_retry_summary.png" width="49%"> <img src="docs/images/F03_bufferbloat_cliff.png" width="49%"></p>
<p align="center"><img src="docs/images/F09_failover.png" width="49%"> <img src="docs/images/F18_generator_burstiness.png" width="49%"></p>
<p align="center"><img src="docs/images/F20_scaling_usl.png" width="98%"></p>

*Retry storms never recover without a budget + breaker (30/30 seeds) · the bufferbloat cliff is Little's law · failover without headroom spreads the outage · the same server sheds 10 % or 47 % depending on the load generator · every architecture has a growth ceiling.* All 24 figures: [Wiki → Visual Gallery](../../wiki/Visual-Gallery).

## Real-world case studies

From the companies' own post-incident reports; each is mapped to an experiment that reproduces the mechanism and to the pattern that prevents it ([full chapter](../../wiki/Case-Studies)):

| Incident | Mechanism | Lab experiment | Prevention |
|---|---|---|---|
| AWS S3 (2017) | mistyped input removed too much capacity | E24, E23 | capacity floors, rate-limited admin actions, cells |
| Cloudflare (2019) | backtracking regex exhausted CPU globally | S02, E18 | cost budgets, staged rollout |
| GitHub (2018) | 43 s partition → automated failover diverged data | E35, E36 | guard failover automation |
| Slack (2021) | surge + scaler hit managed-gateway and provisioning limits | E29, E37, A04 | load-test the scaler |
| AWS us-east-1 (2021) | clients failed to back off → persistent congestion | **E21**, A01 | jitter + **budget + breaker** |
| OpenAI (2024) | telemetry rollout overloaded the control plane | E23 | phased rollout, decouple planes |
| Google Cloud (2025) | null-pointer crash loop + restart herd without jitter | E21, S06, S07 | feature flags, randomised backoff |
| AWS DynamoDB (2025) | DNS-automation race → long recovery backlog | E24, E21 | automation guard-rails |
| Cloudflare (2025) | generated config exceeded a preallocated limit | S07, E36 | treat config as untrusted input |
| Stripe (design) | four layered limiters and load shedders | E11, E27, S02 | cost-aware limits, priority shedding |

## Quick start

### A) On GitHub (no install)
1. **Fork** this repo → *Settings → Actions → General → Workflow permissions → Read and write*.
2. *Actions → `01 · Beginner …` → **Run workflow*** (try `scale = quick` first).
3. A minute later a commit appears under `results/runs/<stamp>_<tag>/`; open `results/latest/E07/report.md`.

### B) Locally (Python ≥ 3.9, nothing to install)
```bash
git clone https://github.com/anuxlab/API-Simulation-Lab && cd API-Simulation-Lab
export PYTHONPATH=src
python -m apisim list
python -m apisim run E21 --scale quick --seeds 2     # retry storm / metastable failure
python -m apisim run L2  --scale standard             # a whole level
open results/runs/local/E21/report.md                 # tables, ✅/❌ checks, SVG plots
```

### C) Real load against the mock API
```bash
python mock_api/server.py --port 8080 --workers 8 --service-ms 20 --max-queue 64 &
python loadgen/run_sweep.py --tool stdlib --rates 20,200,360,600 --duration 10 --out data/hybrid_measurements.json
APISIM_HYBRID_DATA=data/hybrid_measurements.json python -m apisim run E34   # digital-twin check
k6 run -e RPS=200 loadgen/k6_script.js                                       # or Locust: see wiki
```

## Architecture

```mermaid
flowchart LR
  subgraph W[Workload]
    OL[Open-loop · Poisson/profiles]
    CL[Closed-loop users]
    RF[classes · tenants · sizes]
  end
  subgraph C[Client policies]
    T[Timeout] --> R[Retry: fixed·exp·jitter] --> B[Budget] --> BR[Breaker] --> H[Hedge]
  end
  subgraph G[Gateway / control]
    A[Admission: token bucket·AIMD·shed]
    LB[Balancer: rr·lc·p2c·ewma]
    AS[Autoscaler: reactive·predictive·backlog]
  end
  subgraph S[Services]
    Q[Queue: fifo·lifo·prio·sjf·edf·DRR] --> P[Worker pool]
    P --> D[(DB · cache · fan-out · LLM)]
  end
  W --> C --> G --> S --> M[(Metrics → CSV · JSON · SVG · logs)]
```

Hybrid path: `k6 / Locust / stdlib → mock_api (127.0.0.1) → measurements.json → E34 digital twin`. Details: see the **[Wiki → Architecture](../../wiki/Architecture)**.

## Experiment catalogue

| Level | IDs | Theme | Questions answered |
|---|---|---|---|
| **1 Fundamentals** | E01–E06, X01, X03 | Lifecycle, arrivals, distributions | Where is the knee? Why do tails ≠ means? Open vs closed loop? Does arrival *shape* matter? |
| **2 Overload** | E07–E12 | Spikes, queues, admission, backpressure | Why does a 6 s spike cost 38 s? What size queue? Who should fail? |
| **3 Distributed** | E13–E18, X02 | LB, heterogeneity, fan-out, shared DB, cache, stampede, pools | Does adding replicas help? How does fan-out amplify tails? |
| **4 Resilience** | E19–E24 | Failures, timeouts, retries, breakers, cascades, recovery | Which retry policy is safe? What stops a cascade? How long to drain? |
| **5 Research** | E25–E30 | Adaptive limits, gray failure, EDF, fairness, autoscaling, Pareto | Can limits adapt? Is predictive scaling worth it? |
| **6 Frontier** | E31–E36 | Forecasting, Q-learning, digital twin, multi-region, self-healing | Does RL beat heuristics (honestly)? Is failover safe? |
| **7 Security** | S01–S07 | Credential stuffing, complexity DoS, slowloris, cache-busting, enumeration, retry herd, fail-open | Which defence stops the abuse *without* hurting users? |
| **8 Agentic & pipelines** | A01–A05 | LLM quotas, runaway loops, tool fan-out, poison messages, bulk fetch | How do agents break APIs — and how do we protect both sides? |
| **9 Scaling & economics** | E37 · B-100k/1M/10M | USL growth ceilings, cost per good request; speed/memory/accuracy | When does "add servers" stop working? What does a good request cost? |
| **10 Probe** | P01 | Real mock API, vulnerable vs secure | Does the probe catch planted weaknesses? |

Full per-experiment hypotheses, designs and expected outcomes: **[Wiki → Experiment catalogue](../../wiki)** (generated from the code by `tools/gen_catalog.py`).

## GitHub Actions workflows

All manual (`workflow_dispatch`); CI also runs on pull requests. Every simulation workflow takes `scale` (quick / standard / full), `seeds`, `commit`.

| # | Workflow | Runs | Matrix |
|---|---|---|---|
| 00 | `00-ci-validate` | tests + smoke of every experiment | – |
| 01 | `01-fundamentals` | E01–E06, X01, X03 | 8 |
| 02 | `02-overload-queues` | E07–E12 | 6 |
| 03 | `03-distributed-architecture` | E13–E18, X02 | 7 |
| 04 | `04-resilience-chaos` | E19–E24 | 6 |
| 05 | `05-research-optimization` | E25–E30 | 6 |
| 06 | `06-intelligent-systems` | E31–E33, E35, E36 | 5 |
| 07 | `07-security-abuse-simulation` | S01–S07 | 7 |
| 08 | `08-security-probe-real` | real mock API, vulnerable vs secure | 2 |
| 09 | `09-agentic-and-pipelines` | A01–A05 | 5 |
| 10 | `10-hybrid-real-load` | **stdlib / k6 / Locust** → digital twin E34 | 3 |
| 11 | `11-scale-benchmark` | 100 k / 1 M / 10 M logical requests | 3 |
| 12 | `12-full-suite` | all 51 simulation experiments | 51 |
| 14 | `14-scaling-economics` | E37 growth ceilings & cost | 1 |
| 13 | `13-custom-experiments` | your IDs / levels / seeds | n |

Each run commits `report.md`, `summary.json/csv`, `raw_per_seed.csv`, gzipped time-series and traces, `run.log`/`console.log` and SVG plots to `results/runs/<UTC stamp>_<tag>/<EXP>/`, refreshes `results/latest/`, and updates the table below.

## Latest results

<!-- RESULTS:START -->
| ID | Level | Experiment | Hypothesis checks | Scale / seeds | Latest run | Report |
|---|---|---|---|---|---|---|
| A01 | L8 | Fleet of 60 agents vs an LLM API with RPM + TPM limits: naive retries, backoff, Retry-After, client-side pacing | ✅ 5/5 | full / 10 | `20261213-023943_agentic` | [report](results/latest/A01/report.md) |
| A02 | L8 | Runaway agent loops and denial-of-wallet: step caps, token budgets, loop detection | ✅ 4/4 | full / 10 | `20261213-023943_agentic` | [report](results/latest/A02/report.md) |
| A03 | L8 | Agent tool fan-out (20 parallel tool calls, heavy-tailed + 5% failing): wait-all vs quorum vs hedging | ✅ 4/4 | full / 10 | `20261213-023943_agentic` | [report](results/latest/A03/report.md) |
| A04 | L8 | Streaming/ETL pipeline: poison messages (in-place retry vs re-queue vs DLQ), sink slowdown, elastic consumers | ✅ 6/6 | full / 10 | `20261213-023943_agentic` | [report](results/latest/A04/report.md) |
| A05 | L8 | Bulk data fetching under an API quota: page size × parallelism × retry discipline | ✅ 5/5 | full / 10 | `20261213-023943_agentic` | [report](results/latest/A05/report.md) |
| B-100k | L9 | Scale benchmark: 100,000 logical requests (M/M/c, ρ=0.8) | ✅ 2/2 | bench / 1 | `20261213-024719_scale-benchmark` | [report](results/latest/B-100k/report.md) |
| B-10M | L9 | Scale benchmark: 10,000,000 logical requests (M/M/c, ρ=0.8) | ✅ 2/2 | bench / 1 | `20261213-024719_scale-benchmark` | [report](results/latest/B-10M/report.md) |
| B-1M | L9 | Scale benchmark: 1,000,000 logical requests (M/M/c, ρ=0.8) | ✅ 2/2 | bench / 1 | `20261213-024719_scale-benchmark` | [report](results/latest/B-1M/report.md) |
| E01 | L1 | Sequential requests (closed loop, 1 client) | ✅ 3/3 | full / 10 | `20261213-015819_fundamentals` | [report](results/latest/E01/report.md) |
| E02 | L1 | Concurrent burst: 1,000 requests arrive at t=0 | ✅ 3/3 | full / 10 | `20261213-015819_fundamentals` | [report](results/latest/E02/report.md) |
| E03 | L1 | Fixed-rate traffic sweep vs capacity (ρ = 0.2 … 1.2) | ✅ 3/3 | full / 10 | `20261213-015819_fundamentals` | [report](results/latest/E03/report.md) |
| E04 | L1 | Variable-rate traffic: ramp, sine wave, triangle | ✅ 2/2 | full / 10 | `20261213-015819_fundamentals` | [report](results/latest/E04/report.md) |
| E05 | L1 | Request-size variation and head-of-line blocking | ✅ 3/3 | full / 10 | `20261213-015819_fundamentals` | [report](results/latest/E05/report.md) |
| E06 | L1 | Service-time distributions at identical mean | ✅ 2/2 | full / 10 | `20261213-015819_fundamentals` | [report](results/latest/E06/report.md) |
| E07 | L2 | Sudden traffic spike (100 → 3,000 rps for 6 s) — queue policy comparison | ✅ 3/3 | full / 10 | `20261215-061924_overload` | [report](results/latest/E07/report.md) |
| E08 | L2 | Gradual overload (ramp 50 → 1,000 rps): find the knee, observe goodput collapse | ✅ 3/3 | full / 10 | `20261215-061924_overload` | [report](results/latest/E08/report.md) |
| E09 | L2 | Queue saturation: bounded vs unbounded queue size at sustained 1.3× overload | ✅ 4/4 | full / 10 | `20261215-061924_overload` | [report](results/latest/E09/report.md) |
| E10 | L2 | Queue discipline under overload: FIFO vs LIFO vs priority vs FIFO-with-queue-timeout | ✅ 4/4 | full / 10 | `20261215-061924_overload` | [report](results/latest/E10/report.md) |
| E11 | L2 | Admission control: 429 rate limiting vs 503 load-shedding vs priority-aware shedding | ✅ 2/2 | full / 10 | `20261215-061924_overload` | [report](results/latest/E11/report.md) |
| E12 | L2 | Backpressure: unbounded buffer vs drop-on-full vs blocking the producer | ✅ 5/5 | full / 10 | `20261215-061924_overload` | [report](results/latest/E12/report.md) |
| E13 | L3 | Load-balancing algorithms on 4 identical replicas (high service-time variance) | ✅ 2/2 | standard / 5 | `20261213-021155_distributed` | [report](results/latest/E13/report.md) |
| E14 | L3 | Heterogeneous instances (2/4/8/16 workers): capacity-blind vs capacity-aware routing | ✅ 2/2 | standard / 5 | `20261213-021155_distributed` | [report](results/latest/E14/report.md) |
| E15 | L3 | Microservice fan-out: tail-latency amplification and hedged requests | ✅ 2/2 | standard / 5 | `20261213-021155_distributed` | [report](results/latest/E15/report.md) |
| E16 | L3 | Shared-database bottleneck: scaling app replicas does not scale throughput | ✅ 3/3 | standard / 5 | `20261213-021155_distributed` | [report](results/latest/E16/report.md) |
| E17 | L3 | Cache simulation: hit ratio, DB offload and latency (Zipf popularity, LRU) | ✅ 3/3 | standard / 5 | `20261213-021155_distributed` | [report](results/latest/E17/report.md) |
| E18 | L3 | Worker-pool sizing with CPU contention (8 cores, I/O-bound handlers) | ✅ 2/2 | standard / 5 | `20261213-021155_distributed` | [report](results/latest/E18/report.md) |
| E34 | L6 | Digital-twin validation: calibrated simulator vs a real mock API under real load (k6 / Locust / stdlib generator) | ✅ 2/2 | standard / 5 | `20261213-024251_hybrid-stdlib` | [report](results/latest/E34/report.md) |
| E37 | L9 | Scaling with user growth: USL coordination overhead and the cost per GOOD request (compute + egress) | ✅ 6/6 | full / 10 | `20261215-054939_scaling-economics` | [report](results/latest/E37/report.md) |
| P01-secure | L10 | Defensive security probe of the mock API (secure mode) | ✅ 1/1 | probe / 1 | `20261215-054720_security-probe` | [report](results/latest/P01-secure/report.md) |
| P01-vulnerable | L10 | Defensive security probe of the mock API (vulnerable mode) | ✅ 1/1 | probe / 1 | `20261215-054720_security-probe` | [report](results/latest/P01-vulnerable/report.md) |
| X01 | L1 | Open-loop vs closed-loop load generation under overload | ✅ 3/3 | full / 10 | `20261213-015819_fundamentals` | [report](results/latest/X01/report.md) |
| X02 | L3 | Cache stampede (thundering herd) on a hot key: none vs single-flight vs stale-while-revalidate | ✅ 3/3 | standard / 5 | `20261213-021155_distributed` | [report](results/latest/X02/report.md) |
<!-- RESULTS:END -->

## Key findings

*All validated on GitHub-hosted runners (`full` scale, 10 seeds; E21 also with 30 seeds) — see [Validation reports](../../wiki/Validation-Report-Run-2).*

| # | Finding | Evidence |
|---|---|---|
| 1 | A **6-second spike** leaves an unbounded-queue service with **zero goodput for ~38 s**; a bounded queue recovers in 0.5 s | E07: 37.7 ± 0.5 s vs 0.5 s; 20,984 zombie responses |
| 2 | The queue **cliff = queue size ÷ service rate ≥ client timeout** (Little's law) | E09: q=200 → 75.9 % good; q=1000 → **0.7 %** |
| 3 | **Retries need a budget *and* a breaker.** Four retry policies — including exponential backoff with full jitter — **never recovered in 30/30 seeds** | E21: budget + breaker **0.5 ± 0.24 s**; budget alone 92.5 s; none 42 s |
| 4 | Under overload, **LIFO or a 200 ms queue timeout rescue ~2/3 of traffic**; FIFO delivers < 2 % | E10 |
| 5 | **Failover without headroom** takes healthy regions from **100 % → 24 % good** inside the outage | E35 |
| 6 | **Same server, same mean load, three generators: 10 % / 11 % / 47 % shed** — arrival *shape* matters | workflow 10 + X03 (43 % simulated) |
| 7 | **Every architecture has a growth ceiling**; at 20 KB payloads **egress is 12× compute** | E37 |
| 8 | An **arrival-rate autoscaler is blind to a degraded dependency**; backlog-aware cuts backlog 75 % | A04 |
| 9 | **Semantic loop detection** removes ~90 % of agent token waste with no success loss; blunt caps kill legitimate long tasks | A02 |
| 10 | Naive agents spend **28.5 calls per task (98 % are 429s)**; without backoff a client finishes *sooner* by burning 42 attempts/page — individually rational, collectively harmful | A01, A05 |
| 11 | A **static limit** protects only one capacity; **AIMD** tracks it (57.8 % vs 45.7 % good inside a capacity dip) | E25 |
| 12 | Learned controllers **improve with training but still trail tuned heuristics** (Q-learning 60.7 % vs 72–75 %) | E32, E33 |

More: **[Wiki → Innovative learnings](../../wiki/Innovative-Learnings)**.

## Validation: does the simulator match reality?

| Check | Result |
|---|---|
| M/M/c mean latency vs Erlang-C (E03, 10 seeds, GitHub runner) | ratio **0.998 – 1.015** for ρ = 0.2…0.95 |
| M/M/1 (unit test) | 101.3 ms vs 100.0 ms analytic |
| Request conservation (13 experiments × all seeds) | error **0.0000** |
| Backlog drain time (E24) | simulated 70 s = theory λT/(μ−λ) |
| Digital twin vs real mock API (local, stdlib generator) | p50 ≤ 11.5 %, p95 ≤ 8.1 %, throughput ≤ 2 % off |

The first-run audit also **caught eight issues in our own experiments** (e.g. a variant that was bit-identical to another; a biased trace sampler) — all fixed and turned into regression checks.

## Scale and speed

![Scale benchmark](docs/images/F19_scale_benchmark.png)

| Logical requests | Wall time (GitHub runner) | Events/s | Peak RSS | Mean latency vs theory |
|---|---|---|---|---|
| 100,000 | 0.94 s | 214 k | 17.0 MB | +1.5 % |
| 1,000,000 | **8.8 s** | 228 k | 17.7 MB | −0.2 % |
| 10,000,000 | **115.7 s** | 173 k | **17.8 MB** | −0.1 % |

The runner executes this single-thread CPU-bound engine at about the same speed as a 1-vCPU laptop-class sandbox (an early claim that it was "several times faster" was wrong and has been retracted). A full 49-experiment `full`-scale suite costs ≈ 1.9 runner-hours.

## Command reference

```bash
python -m apisim list                      # experiments
python -m apisim run <IDs|L1..L8|all> [--scale quick|standard|full] [--seeds N] [--out DIR]
python -m apisim bench --requests 10000000 # scale benchmark
python -m apisim report                    # rebuild results/INDEX.md + README table
python -m unittest discover -s tests -v    # 27 tests
python tools/audit_results.py results/runs # integrity audit of committed results
python tools/make_figures.py --src '…/{E}' --out docs/images   # regenerate the figures
python tools/gen_catalog.py docs/catalog   # regenerate the catalogue
python tools/gen_results_page.py --src '…/{E}' --out Results.md
python mock_api/server.py --secure 1       # real mock API (secure|vulnerable)
python loadgen/run_sweep.py --tool stdlib|k6|locust --out data/hybrid_measurements.json
python security/probe.py --mode vulnerable|secure --out DIR
```

## Repository layout

```
.github/workflows/  00 CI · 01–07 · 08 probe · 09 agentic · 10 hybrid · 11 scale · 12 all · 13 custom · _run-sim (reusable)
src/apisim/         engine · core · resilience · workload · policies · metrics · kit · runner · report · bench · experiments/
mock_api/ loadgen/ security/   real HTTP mock · k6 · Locust · stdlib generator · defensive probe
examples/           tested reference implementations of the 12 overload-safety patterns
docs/               wiki copy · catalogue · images
results/            runs/<stamp>_<tag>/<EXP>/…  ·  latest/  ·  INDEX.md
tests/ tools/ docs/ assets/
```

## Methodology

Hypothesis-driven, multi-seed (95 % CIs), common random numbers across variants, p50/p95/p99/**p99.9** + **goodput** (not just throughput), and **executable checks** that encode each hypothesis so a regression or a wrong belief fails loudly. See **[Wiki → Methodology](../../wiki/Experiment-Design-Methodology)** and **[Assumptions & limitations](../../wiki/Assumptions-and-Limitations)**.

## Limitations and safe use

* Request-level model: no packet loss, TLS, DNS, kernel/GC effects. Calibrate with E34 before trusting absolute numbers.
* Learned controllers are *baselines* (tabular Q-learning currently trails tuned heuristics — reported, not hidden).
* **Security scenarios are defensive and simulated;** the probe and load tools target only the bundled mock on `127.0.0.1`. **Never** point them at systems you do not own or lack written permission to test. See **[Security, ethics and safe use](../../wiki/Security-Ethics-and-Safe-Use)**.

## Roadmap

First GitHub runs of workflow 14 and the de-synchronised Locust file · trace-driven workloads · retention tooling · stronger RL controllers · metastability early-warning · dollar-cost Pareto search. Details: **[Wiki → Roadmap](../../wiki/Roadmap-and-Research-Directions)**.

## References

1. Beyer et al., *Site Reliability Engineering* (O'Reilly, 2016) — ch. 21 *Handling Overload*, ch. 22 *Addressing Cascading Failures*.
2. Bronson et al., "Metastable Failures in Distributed Systems," HotOS 2021; Huang et al., "Metastable Failures in the Wild," OSDI 2022.
3. Maurer, "Fail at Scale," ACM Queue 2015; Nichols & Jacobson, "Controlling Queue Delay," ACM Queue 2012.
4. Dean & Barroso, "The Tail at Scale," CACM 2013.
5. Brooker, "Timeouts, retries, and backoff with jitter," Amazon Builders' Library.
6. Schroeder, Wierman, Harchol-Balter, "Open Versus Closed: A Cautionary Tale," NSDI 2006.
7. Little (1961); Kleinrock, *Queueing Systems* (1975); Harchol-Balter, *Performance Modeling and Design of Computer Systems* (2013).
8. Jain, Chiu, Hawe, DEC-TR-301 (1984) — fairness index.
9. OWASP, *API Security Top 10 — 2023*.
10. Grafana k6 docs (constant-arrival-rate) · Locust docs · SimPy docs · GitHub Actions docs.

Full list with notes: **[Wiki → References](../../wiki/References)**.

## License
MIT — see [LICENSE](LICENSE). Contributions welcome: [Wiki → Contributing](../../wiki/Contributing).
