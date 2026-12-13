"""Agentic AI & data-pipeline scenarios: LLM rate limits, runaway loops (denial-of-wallet), fan-out with stragglers,
poison messages / ETL back-pressure, paginated bulk fetching under quotas."""
import random
from collections import deque
from ..registry import experiment, Result
from ..kit import World, api_world
from ..core import Req
from ..metrics import Metrics, mean_ci
from ..policies import TokenBucket, Pacer, Autoscaler
from ..resilience import Client, RetryPolicy, RetryBudget
from ..workload import constant, sine, ReqFactory, OpenLoop
from .common import *


# ================================================================ A01 LLM rate limits
@experiment("A01", 8, "Fleet of 60 agents vs an LLM API with RPM + TPM limits: naive retries, backoff, Retry-After, client-side pacing",
            "The provider's limit — not the retry strategy — bounds useful throughput; the strategies differ in how many calls (cost, abuse-detection risk, quota burn) they waste and in the latency tail they pay. Naive retries hit the limit with ~28 calls per task; backoff cuts calls ≥5× but stretches the tail; a shared pacer wastes none.",
            "all strategies complete within ~30% of the same throughput; naive: >90% of calls are 429s; pacer: ~0%; backoff p99 > naive p99 (politeness is paid in latency).",
            lambda c: [{"name": n, "m": n} for n in ("naive_immediate_retry", "exp_backoff_jitter", "retry_after_1s", "shared_pacer_to_limits")],
            primary=("completed_per_min", "rate_limited_pct", "calls_per_task", "p99_ms"), plots=("ok_rps", "attempts_rps"),
            verify=lambda a: [chk("pacer wastes <2% of calls on 429s", g(a, "shared_pacer_to_limits", "rate_limited_pct") < 2, f"{g(a,'shared_pacer_to_limits','rate_limited_pct'):.1f}%"),
                              chk("naive retries: >90% of calls are 429s and ≥10 calls/task", g(a, "naive_immediate_retry", "rate_limited_pct") > 90 and g(a, "naive_immediate_retry", "calls_per_task") >= 10,
                                  f"{g(a,'naive_immediate_retry','rate_limited_pct'):.0f}% / {g(a,'naive_immediate_retry','calls_per_task'):.1f} calls per task"),
                              chk("backoff/Retry-After cut calls per task ≥5×", max(g(a, "exp_backoff_jitter", "calls_per_task"), g(a, "retry_after_1s", "calls_per_task")) * 5 <= g(a, "naive_immediate_retry", "calls_per_task"), ""),
                              chk("throughput is bounded by the provider limit, not the strategy (all within 30%)", min(g(a, x, "completed_per_min") for x in a) > 0.7 * max(g(a, x, "completed_per_min") for x in a), ""),
                              chk("politeness is paid in tail latency (backoff p99 > naive p99)", g(a, "exp_backoff_jitter", "p99_ms") > g(a, "naive_immediate_retry", "p99_ms"), "")])
def a01(v, seed, ctx):
    """Provider limits: 10 requests/s and 20k tokens/s (TPM 1.2M). A call uses ~2k tokens × size; generation takes ~3 s × size. 60 agents loop: think 0.2 s → call."""
    D, m = ctx.d(120), v["m"]
    w = World(seed, D, slo=60.0)
    llm = w.service("llm", main=True, workers=2000, svc={"type": "lognormal", "mean": 3.0, "cv": 0.6})
    rpm, tpm = TokenBucket(10, 10), TokenBucket(20000, 20000)

    def admit(req, svc):                          # provider counts rejected calls against RPM (common behaviour)
        a = rpm.allow(w.sim.now)
        b = tpm.allow(w.sim.now, 2000 * req.cost) if a else False
        return a and b
    rpm.last = tpm.last = 0.0
    llm.admit = admit
    tgt = llm.submit
    pol = {"naive_immediate_retry": RetryPolicy("fixed", 50, base=0.05),   # 50 ms = one network RTT, i.e. "retry as fast as the network allows"
            "exp_backoff_jitter": RetryPolicy("expjit", 50, base=0.5, cap=20),
           "retry_after_1s": RetryPolicy("equaljit", 50, base=1.0, cap=1.0, mult=1.0), "shared_pacer_to_limits": RetryPolicy("expjit", 5, base=1.0, cap=20)}[m]
    if m == "shared_pacer_to_limits":
        tgt = Pacer(w.sim, llm.submit, rate=9.0, token_rate=18000.0).submit      # 90% of the limits: safety margin
    cl = w.client(tgt, timeout=120.0, retry=pol)
    w.closed(60, 0.2, cl, ReqFactory(size={"type": "lognormal", "mean": 1.0, "cv": 0.5}, seed=seed))
    w.run()
    r = w.result()
    t = w.m.tot
    r.scalars["completed_per_min"] = 60 * t["ok"] / D
    r.scalars["rate_limited_pct"] = 100 * t["llm.rej"] / max(1.0, t["llm.arr"])
    r.scalars["calls_per_task"] = t["llm.arr"] / max(1.0, t["offered"])
    return r


# ================================================================ A02 runaway agent loop
@experiment("A02", 8, "Runaway agent loops and denial-of-wallet: step caps, token budgets, loop detection",
            "A small fraction of tasks that never terminate (tool-error loops) can dominate spend. Blunt caps bound the worst case but also kill legitimately long tasks; semantic loop detection removes almost all waste without hurting success.",
            "no guard: ~30% of tokens wasted, worst task ≈ 870k tokens; caps: max cost bounded (~40k) but waste stays ≈17% and success −2.6 pts; loop detection: waste ≈3% with no success loss.",
            lambda c: [{"name": n, "m": n} for n in ("no_guard", "max_steps_25", "token_budget_40k", "loop_detection_8_repeats", "all_guards")],
            primary=("wasted_token_pct", "cost_per_success_ktok", "max_task_ktok", "success_pct"), plots=(), kind="analytic",
            verify=lambda a: [chk("without guards stuck tasks waste >20% of tokens", g(a, "no_guard", "wasted_token_pct") > 20, f"{g(a,'no_guard','wasted_token_pct'):.0f}%"),
                              chk("loop detection cuts waste ≥80% with no success loss", g(a, "loop_detection_8_repeats", "wasted_token_pct") < 0.2 * g(a, "no_guard", "wasted_token_pct") and g(a, "loop_detection_8_repeats", "success_pct") >= g(a, "no_guard", "success_pct") - 0.5,
                                  f"waste {g(a,'loop_detection_8_repeats','wasted_token_pct'):.1f}%, success {g(a,'loop_detection_8_repeats','success_pct'):.1f}%"),
                              chk("blunt caps bound max task cost (≥10× lower) but still waste >10% and lose >2 pts success", g(a, "max_steps_25", "max_task_ktok") * 10 < g(a, "no_guard", "max_task_ktok") and g(a, "max_steps_25", "wasted_token_pct") > 10 and g(a, "no_guard", "success_pct") - g(a, "max_steps_25", "success_pct") > 2, ""),
                              chk("all guards: bounded cost (<50k tokens/task)", g(a, "all_guards", "max_task_ktok") < 50, f"{g(a,'all_guards','max_task_ktok'):.0f}k")])
def a02(v, seed, ctx):
    """5,000 tasks. 97% healthy: steps ~ 3+Geom(p=0.25) (mean ≈ 6.0), success. 3% stuck: agent repeats the same failing tool call with prob 0.99 per step (mean ≈ 100 steps) and never succeeds.
    Each step costs ~1.5k tokens (lognormal). 2% of healthy tasks are legitimately long (≈ 30–60 steps)."""
    rng, m = random.Random(seed), v["m"]
    N = 5000 if not ctx.quick else 2000
    spent = wasted = succ = 0.0
    costs, ok_n = [], 0
    for _ in range(N):
        stuck = rng.random() < 0.03
        if stuck:
            steps = 1
            while rng.random() < 0.99 and steps < 5000:
                steps += 1
        else:
            steps = rng.randint(30, 60) if rng.random() < 0.02 else 3 + int(rng.expovariate(0.25))
        tok_per = [rng.lognormvariate(7.2, 0.3) for _ in range(min(steps, 5000))]
        cap = 10 ** 9
        if m in ("max_steps_25", "all_guards"):
            cap = min(cap, 25)
        used, n = 0.0, 0
        for i, t in enumerate(tok_per):
            if n >= cap:
                break
            if m in ("token_budget_40k", "all_guards") and used + t > 40000:
                break
            if stuck and m in ("loop_detection_8_repeats", "all_guards") and i >= 8:
                break
            used += t
            n += 1
        finished = (n >= steps) and not stuck
        if m in ("max_steps_25", "all_guards") and not stuck and steps > 25:
            finished = False
        if m in ("token_budget_40k", "all_guards") and not stuck and used >= 38000 and n < steps:
            finished = False
        spent += used
        costs.append(used)
        if finished:
            succ += used
            ok_n += 1
        else:
            wasted += used
    return Result({"wasted_token_pct": 100 * wasted / spent, "cost_per_success_ktok": spent / max(1, ok_n) / 1000,
                   "max_task_ktok": max(costs) / 1000, "success_pct": 100 * ok_n / N})


# ================================================================ A03 agent fan-out
def _quorum_fanout(sim, leaf_client, n, quorum, deadline, stats):
    def h(req, done):
        st = {"left": n, "ok": 0, "fin": False}

        def finish(ok):
            if st["fin"]:
                return
            st["fin"] = True
            stats[0] += st["ok"] / n
            stats[1] += 1
            done("ok" if ok else "error")

        def one(r, outcome, lat):
            st["left"] -= 1
            st["ok"] += outcome == "ok"
            if st["ok"] >= quorum:
                finish(True)
            elif st["left"] == 0:
                finish(False)
        for _ in range(n):
            leaf_client.call(Req(0, sim.now), one)
        if deadline:
            sim.after(deadline, lambda: finish(st["ok"] >= quorum))
    return h


@experiment("A03", 8, "Agent tool fan-out (20 parallel tool calls, heavy-tailed + 5% failing): wait-all vs quorum vs hedging",
            "Strict wait-all makes agent success ≈ 0.95²⁰ ≈ 36% and latency the max of 20 heavy tails. Returning at a quorum with a deadline trades completeness for success and tail latency along a smooth curve; hedging trims the tail further.",
            "success rises and p99 falls as the quorum is relaxed (20→18→16→14 of 20); q16 gives >90% success with p99 >3× lower than wait-all; completeness ≈ quorum/20.",
            lambda c: [{"name": "wait_all_20", "q": 20, "dl": None, "h": None}, {"name": "quorum_18_of_20", "q": 18, "dl": 5.0, "h": None},
                       {"name": "quorum_16_of_20", "q": 16, "dl": 5.0, "h": None}, {"name": "quorum_14_of_20", "q": 14, "dl": 5.0, "h": None},
                       {"name": "wait_all_20+hedge_2s", "q": 20, "dl": None, "h": 2.0}, {"name": "quorum_16+hedge_2s", "q": 16, "dl": 5.0, "h": 2.0}],
            primary=("ok_pct", "p99_ms", "completeness_pct", "p50_ms"), plots=("p99_ms",),
            verify=lambda a: [chk("wait-all is brittle (success <50%)", g(a, "wait_all_20", "ok_pct") < 50, f"{g(a,'wait_all_20','ok_pct'):.0f}%"),
                              chk("success increases monotonically as quorum is relaxed", g(a, "wait_all_20", "ok_pct") < g(a, "quorum_18_of_20", "ok_pct") < g(a, "quorum_16_of_20", "ok_pct") <= g(a, "quorum_14_of_20", "ok_pct") + 0.5, ""),
                              chk("q16: >90% success and p99 ≥3× lower than wait-all", g(a, "quorum_16_of_20", "ok_pct") > 90 and g(a, "wait_all_20", "p99_ms") > 3 * g(a, "quorum_16_of_20", "p99_ms"),
                                  f"{g(a,'quorum_16_of_20','ok_pct'):.0f}% / {g(a,'wait_all_20','p99_ms'):.0f} vs {g(a,'quorum_16_of_20','p99_ms'):.0f} ms"),
                              chk("hedging lowers wait-all p99", g(a, "wait_all_20+hedge_2s", "p99_ms") < g(a, "wait_all_20", "p99_ms"), "")])
def a03(v, seed, ctx):
    D = ctx.d(120)
    w = World(seed, D, slo=10.0)
    front = w.service("agent", main=True, workers=500, svc=0.01)
    tool = w.service("tool", workers=600, svc={"type": "lognormal", "mean": 1.0, "cv": 2.0}, fail_p=0.05)
    lc = Client(w.sim, Metrics(per_bin_latency=False), tool.submit, timeout=15.0, hedge_after=v["h"], retry=RetryPolicy("none", 1))
    stats = [0.0, 0]
    front.handler = _quorum_fanout(w.sim, lc, 20, v["q"], v["dl"], stats)
    w.open(constant(20), w.client(front.submit, timeout=30.0))
    w.run()
    return w.result(extra={"completeness_pct": 100 * stats[0] / max(1, stats[1])})


# ================================================================ A04 pipeline
@experiment("A04", 8, "Streaming/ETL pipeline: poison messages (in-place retry vs re-queue vs DLQ), sink slowdown, elastic consumers",
            "Retrying a poison message IN PLACE pins a consumer: a handful of them stall the whole pipeline. Re-queueing forever does not stall FIFO flow but burns spare capacity and inflates latency. A dead-letter queue (DLQ) after N attempts restores flow; elastic consumers shrink the backlog after a sink slowdown.",
            "blocking in-place retry: processed share collapses; re-queue forever: ~100% processed but latency/attempts inflated; DLQ: ≈99.5% processed (0.5% parked) with normal latency; +elastic: smaller backlog peak.",
            lambda c: [{"name": "blocking_retry_in_place", "m": "block"}, {"name": "requeue_forever", "m": "naive"}, {"name": "dlq_after_3", "m": "dlq"}, {"name": "dlq+elastic_by_arrival_rate", "m": "elastic"}, {"name": "dlq+elastic_backlog_aware", "m": "backlog"}],
            primary=("processed_pct", "dlq_pct", "attempts_per_req", "p99_ms", "max_queue"), plots=("queue", "p99_ms"),
            verify=lambda a: [chk("in-place retry stalls the pipeline (processed <40%)", g(a, "blocking_retry_in_place", "processed_pct") < 40, f"{g(a,'blocking_retry_in_place','processed_pct'):.0f}%"),
                              chk("re-queue forever wastes ≥20% of server work on poison", g(a, "requeue_forever", "attempts_per_req") > 1.25, f"{g(a,'requeue_forever','attempts_per_req'):.2f} attempts/msg"),
                              chk("re-queue forever still inflates p99 vs DLQ (>3%, on top of 28% wasted work)", g(a, "requeue_forever", "p99_ms") > 1.03 * g(a, "dlq_after_3", "p99_ms"), f"{g(a,'requeue_forever','p99_ms'):.0f} vs {g(a,'dlq_after_3','p99_ms'):.0f} ms"),
                              chk("DLQ restores flow (>95% processed, ≈0.5% parked)", g(a, "dlq_after_3", "processed_pct") > 95 and 0.2 < g(a, "dlq_after_3", "dlq_pct") < 1.0, f"dlq {g(a,'dlq_after_3','dlq_pct'):.2f}%"),
                              chk("rate-based autoscaler is BLIND to a degraded sink (backlog peak within 5% of static)", abs(g(a, "dlq+elastic_by_arrival_rate", "max_queue") / g(a, "dlq_after_3", "max_queue") - 1) < 0.05, f"{g(a,'dlq+elastic_by_arrival_rate','max_queue'):.0f} vs {g(a,'dlq_after_3','max_queue'):.0f}"),
                              chk("backlog-aware autoscaler cuts backlog peak ≥50%", g(a, "dlq+elastic_backlog_aware", "max_queue") < 0.5 * g(a, "dlq_after_3", "max_queue"), f"{g(a,'dlq+elastic_backlog_aware','max_queue'):.0f} vs {g(a,'dlq_after_3','max_queue'):.0f}")])
def a04(v, seed, ctx):
    """Events 300/s; consumers 10 × 20 ms (500/s). 0.5% poison messages always fail. Sink slows to 30% speed during t∈[60,120)."""
    D, t1, t2, m = ctx.d(240, lo=180), 60.0, 120.0, v["m"]
    w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist(), qcap=None, fail_fn=lambda r: r.meta == "poison", slo=30.0)
    w.sim.at(t1, setattr, s, "speed", 0.3)
    w.sim.at(t2, setattr, s, "speed", 1.0)
    if m in ("elastic", "backlog"):
        Autoscaler(w.sim, s, SVC_MEAN, kind="reactive" if m == "elastic" else "backlog", lo=10, hi=80, interval=5.0, delay=10.0, target_util=0.7)
    fac, rng = ReqFactory(seed=seed), random.Random(seed + 11)
    maxa = 1000000 if m in ("naive", "block") else 3
    cl = w.client(s.submit, retry=RetryPolicy("immediate", maxa))

    def fire():
        r = fac.make(w.sim.now)
        r.meta = "poison" if rng.random() < 0.005 else None
        if r.meta and m == "block":
            r.cost = 1e5                       # consumer is pinned on the message (in-place retry loop)
        cl.call(r)
    OpenLoop(w.sim, constant(300), fire, D, True, seed).start()
    w.run()
    r = w.result()
    t = w.m.tot
    r.scalars["processed_pct"] = r.scalars["ok_pct"]
    r.scalars["dlq_pct"] = 100 * t["fail.error"] / max(1.0, t["offered"])
    return r


# ================================================================ A05 bulk paginated fetching
@experiment("A05", 8, "Bulk data fetching under an API quota: page size × parallelism × retry discipline",
            "Under a request-rate quota, throughput is bought with page size, not parallelism: bigger pages cut the number of requests; excess parallelism just buys 429s; retry discipline decides whether the quota is wasted.",
            "100k records: (100/page, 1 worker) slowest; (1000/page, 8) fastest; (100, 64) hits the quota and wastes calls; no-backoff retries inflate attempts.",
            lambda c: [{"name": n, "ps": ps, "c": cc, "retry": rt} for n, ps, cc, rt in
                       [("page100_c1", 100, 1, "expjit"), ("page100_c8", 100, 8, "expjit"), ("page100_c64", 100, 64, "expjit"),
                        ("page1000_c8", 1000, 8, "expjit"), ("page1000_c64", 1000, 64, "expjit"), ("page100_c64_no_backoff", 100, 64, "fixed")]],
            primary=("completion_s", "records_per_s", "rate_limited_pct", "attempts_per_page"), plots=(), kind="sim",
            verify=lambda a: [chk("bigger pages beat parallelism (page1000_c8 faster than page100_c64)", g(a, "page1000_c8", "completion_s") < g(a, "page100_c64", "completion_s"), ""),
                              chk("single worker slowest", g(a, "page100_c1", "completion_s") == max(g(a, n, "completion_s") for n in a), ""),
                              chk("excess parallelism buys nothing (c64 not >10% faster than c8) but doubles 429s", g(a, "page100_c64", "completion_s") > 0.9 * g(a, "page100_c8", "completion_s") and g(a, "page100_c64", "rate_limited_pct") > 1.5 * g(a, "page100_c8", "rate_limited_pct"), f"{g(a,'page100_c64','completion_s'):.1f}s vs {g(a,'page100_c8','completion_s'):.1f}s"),
                              chk("selfish optimum: no-backoff finishes sooner than backoff but wastes >10× the calls", g(a, "page100_c64_no_backoff", "completion_s") <= g(a, "page100_c64", "completion_s") and g(a, "page100_c64_no_backoff", "attempts_per_page") > 10 * 1.0 and g(a, "page100_c64_no_backoff", "attempts_per_page") > 5 * g(a, "page100_c8", "attempts_per_page"), f"{g(a,'page100_c64_no_backoff','attempts_per_page'):.0f} attempts/page"),
                              chk("no-backoff retries inflate attempts ≥1.5× vs backoff", g(a, "page100_c64_no_backoff", "attempts_per_page") > 1.5 * g(a, "page100_c64", "attempts_per_page"), "")])
def a05(v, seed, ctx):
    """API quota 50 req/s (burst 50). Latency = 30 ms + 0.2 ms/record. 100,000 records to fetch."""
    TOTAL, ps, C = 100000, v["ps"], v["c"]
    pages = TOTAL // ps
    w = World(seed, 900, slo=60.0, per_bin_latency=False)
    tb = TokenBucket(50, 50)
    api = w.service("api", main=True, workers=256, svc=0.03, admit=lambda req, svc: tb.allow(w.sim.now))
    cl = w.client(api.submit, timeout=30.0, retry=RetryPolicy(v["retry"], 12, base=0.03 if v["retry"] == "fixed" else 0.2, cap=5.0))   # "no backoff" = retry after one RTT (30 ms)
    st = {"next": 0, "done": 0, "t_end": float("inf")}
    scale = (30 + 0.2 * ps) / 30.0

    def worker():
        if st["next"] >= pages:
            return
        st["next"] += 1
        r = Req(st["next"], w.sim.now, cost=scale)
        cl.call(r, after)

    def after(req, outcome, lat):
        if outcome == "ok":
            st["done"] += 1
            if st["done"] == pages:
                st["t_end"] = w.sim.now
        else:
            st["next"] -= 1                      # re-queue failed page
        worker()
    for i in range(C):
        w.sim.at(0.001 * i, worker)
    w.run()
    t = w.m.tot
    comp = st["t_end"]
    r = w.result(extra={"completion_s": comp if comp != float("inf") else 900.0, "records_per_s": TOTAL / comp if comp != float("inf") else 0.0,
                        "rate_limited_pct": 100 * t["api.rej"] / max(1.0, t["api.arr"]), "attempts_per_page": t["attempts"] / max(1, st["done"])})
    return r
