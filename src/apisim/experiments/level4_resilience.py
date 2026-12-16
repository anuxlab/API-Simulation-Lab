"""Level 4 — Resilience & failure simulation: failures, timeouts, retry storms, circuit breakers, cascades, recovery."""
from ..registry import experiment
from ..kit import World, api_world
from ..core import Req
from ..metrics import Metrics
from ..resilience import Client, RetryPolicy, RetryBudget, Breaker
from ..workload import constant
from .common import *


def _degrade(w, svc, t1, t2, speed):
    w.sim.at(t1, setattr, svc, "speed", speed)
    w.sim.at(t2, setattr, svc, "speed", 1.0)


# ---------------------------------------------------------------- E19
@experiment("E19", 4, "Random server failures: success rate with and without client retries",
            "Independent retries convert a per-attempt failure probability p into an end-to-end failure probability p^k — as long as the extra load does not push the server into overload.",
            "ok% ≈ 100·(1−p) without retries and ≈ 100·(1−p³) with 3 attempts (≤1 pt error at ρ=0.5).",
            lambda c: [{"name": f"p{int(p*100)}_{m}", "p": p, "retry": m} for p in (0.01, 0.05, 0.2) for m in ("none", "retry3")],
            primary=("ok_pct", "theory_ok_pct", "attempts_per_req"), plots=("ok_rps",),
            verify=lambda a: [chk("no-retry success ≈ 1−p (p=20%)", abs(g(a, "p20_none", "ok_pct") - 80) < 2, f"{g(a,'p20_none','ok_pct'):.1f}%"),
                              chk("3 attempts ≈ 1−p³ (p=20%) within 1 pt", abs(g(a, "p20_retry3", "ok_pct") - g(a, "p20_retry3", "theory_ok_pct")) < 1.0,
                                  f"{g(a,'p20_retry3','ok_pct'):.2f} vs {g(a,'p20_retry3','theory_ok_pct'):.2f}"),
                              chk("retries cost extra attempts ≈ 1+p+p²", abs(g(a, "p20_retry3", "attempts_per_req") - 1.24) < 0.04, "")])
def e19(v, seed, ctx):
    D = ctx.d(120)
    w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist(), fail_p=v["p"])
    k = 3 if v["retry"] == "retry3" else 1
    w.open(constant(250), w.client(s.submit, timeout=1.0, retry=RetryPolicy("expjit", k, base=0.05)))
    w.run()
    return w.result(extra={"theory_ok_pct": 100 * (1 - v["p"] ** k)})


# ---------------------------------------------------------------- E20
@experiment("E20", 4, "Client timeouts vs server behaviour: false failures, zombie work and deadline propagation",
            "Too-short timeouts create false failures *and* wasted server work; long timeouts hold resources. Deadline propagation (server drops expired work) only helps when zombies come from queue wait, i.e. under overload — not when they come from slow in-service tails.",
            "(a) at ρ=0.85 timeout_pct falls monotonically as the timeout grows; deadline propagation barely helps (zombies are mid-service). (b) at ρ=1.05 deadline propagation prevents congestive collapse: goodput stays near capacity instead of ~0.",
            lambda c: [{"name": f"t{int(t*1000)}ms", "t": t, "de": False, "rho": 0.85} for t in (0.04, 0.08, 0.16, 0.64, 2.0)] +
                      [{"name": "overload_t500ms_no_deadline_prop", "t": 0.5, "de": False, "rho": 1.05},
                       {"name": "overload_t500ms_deadline_prop", "t": 0.5, "de": True, "rho": 1.05}],
            primary=("timeout_pct", "wasted_responses", "good_rps", "good_pct"), plots=("p99_ms", "good_rps"),
            verify=lambda a: [chk("timeouts fall as timeout grows (ρ=0.85)", g(a, "t40ms", "timeout_pct") > g(a, "t80ms", "timeout_pct") > g(a, "t640ms", "timeout_pct"), ""),
                              chk("zombie work is highest for the shortest timeout", g(a, "t40ms", "wasted_responses") > g(a, "t160ms", "wasted_responses"), ""),
                              chk("overload: deadline propagation prevents collapse (≥2× goodput)", g(a, "overload_t500ms_deadline_prop", "good_rps") > 2 * g(a, "overload_t500ms_no_deadline_prop", "good_rps"),
                                  f"{g(a,'overload_t500ms_deadline_prop','good_rps'):.0f} vs {g(a,'overload_t500ms_no_deadline_prop','good_rps'):.0f} rps")])
def e20(v, seed, ctx):
    D = ctx.d(120)
    w, s = api_world(seed, D, workers=WORKERS, svc={"type": "lognormal", "mean": SVC_MEAN, "cv": 1.5}, drop_expired=v["de"])
    w.open(constant(v["rho"] * CAPACITY), w.client(s.submit, timeout=v["t"]))
    w.run()
    return w.result()


# ---------------------------------------------------------------- E21
def _policy(name):
    base = dict(base=0.1, cap=5.0)
    return {"none": (RetryPolicy("none", 1), False, False),
            "immediate_x3": (RetryPolicy("immediate", 4), False, False),
            "fixed100ms_x3": (RetryPolicy("fixed", 4, **base), False, False),
            "exp_x4": (RetryPolicy("exp", 5, **base), False, False),
            "expjitter_x4": (RetryPolicy("expjit", 5, **base), False, False),
            "expjitter_x4+budget10%": (RetryPolicy("expjit", 5, **base), True, False),
            "expjitter+budget+breaker": (RetryPolicy("expjit", 5, **base), True, True)}[name]


@experiment("E21", 4, "Retry amplification & metastable failure: 30 s capacity dip at ρ=0.8 (headline experiment)",
            "Aggressive retries during a transient capacity dip multiply offered load, create zombie work and can leave the system overloaded *after* the trigger is gone (metastable failure). "
            "Backoff + jitter helps; retry budgets and circuit breakers prevent amplification.",
            "immediate retries: highest attempts/request and worst (possibly infinite) recovery; no-retry recovers by draining; budget(+breaker) variants bound amplification (≤≈1.1×) and recover quickest.",
            lambda c: [{"name": n} for n in ("none", "immediate_x3", "fixed100ms_x3", "exp_x4", "expjitter_x4", "expjitter_x4+budget10%", "expjitter+budget+breaker")],
            primary=("attempts_per_req", "peak_attempts_rps", "recovery_s", "good_pct"), plots=("offered_rps", "attempts_rps", "queue", "p99_ms"),
            verify=lambda a: [chk("immediate retries amplify load ≥1.5×", g(a, "immediate_x3", "attempts_per_req") > 1.5, f"{g(a,'immediate_x3','attempts_per_req'):.2f}×"),
                              chk("retry budget caps amplification ≤1.15×", g(a, "expjitter_x4+budget10%", "attempts_per_req") < 1.15, f"{g(a,'expjitter_x4+budget10%','attempts_per_req'):.2f}×"),
                              chk("budget(+breaker) recovers no slower than immediate retries", g(a, "expjitter+budget+breaker", "recovery_s") <= g(a, "immediate_x3", "recovery_s"),
                                  f"{g(a,'expjitter+budget+breaker','recovery_s'):.0f}s vs {g(a,'immediate_x3','recovery_s'):.0f}s"),
                              chk("budget raises good% vs unlimited immediate retries", g(a, "expjitter_x4+budget10%", "good_pct") > g(a, "immediate_x3", "good_pct"), "")])
def e21(v, seed, ctx):
    """Naive server: unbounded FIFO queue, no deadline propagation (worst realistic case). Capacity 500→250 rps for t∈[20,50)."""
    D, t1, t2 = ctx.d(240, lo=170), 20.0, 50.0
    pol, use_budget, use_breaker = _policy(v["name"])
    w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist())
    _degrade(w, s, t1, t2, 0.5)
    cl = w.client(s.submit, timeout=0.5, retry=pol, budget=RetryBudget(0.1) if use_budget else None,
                  breaker=Breaker(window=50, min_calls=20, threshold=0.6, open_s=3.0) if use_breaker else None)
    w.open(constant(400), cl)
    w.run()
    r = w.result(fault_end=t2, markers=[(t1, "dip on"), (t2, "dip off")])
    r.scalars["peak_attempts_rps"] = max(r.series["attempts_rps"])
    return r


# ---------------------------------------------------------------- E22
@experiment("E22", 4, "Circuit breakers during a 30 s hard outage and a cold-start restart",
            "A breaker fails fast (protecting clients and the backend) and its half-open probing re-admits traffic gradually; its open-duration is a trade-off between protection and recovery speed.",
            "With a breaker: far fewer calls reach the dead backend, failures return in ~0 ms; an overly long open window delays recovery after the backend is healthy again.",
            lambda c: [{"name": "no_breaker_retry3", "open": None}, {"name": "breaker_open1s", "open": 1.0},
                       {"name": "breaker_open5s", "open": 5.0}, {"name": "breaker_open30s", "open": 30.0}],
            primary=("backend_calls_in_outage", "fail_p50_ms", "recovery_s", "good_pct"), plots=("attempts_rps", "ok_rps", "p99_ms"),
            verify=lambda a: [chk("breaker cuts calls to the dead backend ≥3×", g(a, "no_breaker_retry3", "backend_calls_in_outage") > 3 * g(a, "breaker_open5s", "backend_calls_in_outage"),
                                  f"{g(a,'no_breaker_retry3','backend_calls_in_outage'):.0f} vs {g(a,'breaker_open5s','backend_calls_in_outage'):.0f}"),
                              chk("breaker fails faster (p50 failure latency)", g(a, "breaker_open5s", "fail_p50_ms") < g(a, "no_breaker_retry3", "fail_p50_ms"), ""),
                              chk("too-long open window slows recovery", g(a, "breaker_open30s", "recovery_s") >= g(a, "breaker_open5s", "recovery_s"),
                                  f"{g(a,'breaker_open30s','recovery_s'):.0f}s vs {g(a,'breaker_open5s','recovery_s'):.0f}s")])
def e22(v, seed, ctx):
    D, t1, t2 = ctx.d(180, lo=120), 20.0, 50.0
    w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist(), qcap=200)
    w.sim.at(t1, s.crash)
    w.sim.at(t2, s.restart)
    w.sim.at(t2, setattr, s, "speed", 0.6)          # cold-start: 60% capacity for 10 s
    w.sim.at(t2 + 10, setattr, s, "speed", 1.0)
    br = Breaker(window=50, min_calls=20, threshold=0.5, open_s=v["open"], probes=3) if v["open"] else None
    w.open(constant(400), w.client(s.submit, timeout=0.5, retry=RetryPolicy("expjit", 3, base=0.1), breaker=br))
    w.run()
    r = w.result(fault_end=t2 + 10, markers=[(t1, "crash"), (t2, "restart")])
    r.scalars["backend_calls_in_outage"] = w.window_sum("api.arr", t1, t2)
    r.scalars["fail_p50_ms"] = w.m.h["fail"].q(0.5) * 1000 if w.m.h["fail"].n else 0.0
    return r


# ---------------------------------------------------------------- E23
@experiment("E23", 4, "Cascading failure across gateway → service A → database B, and mitigations",
            "A slow leaf (B) blocks A's workers, A's queue grows, callers time out and retry: a local slowdown becomes a system-wide outage. "
            "The *outer* retry layer (gateway → A, unbounded queue) dominates the collapse; A's finite worker pool acts as a bulkhead for B. Budgets, breakers and load-shedding at A contain the blast radius.",
            "baseline: ~3.5× attempts per request and no recovery after B heals; inner retries are second-order (|Δgood%|<5 pts vs no-inner-retry); budget+breaker or shedding at A recover in seconds with good%>75.",
            lambda c: [{"name": n} for n in ("baseline_retries_both_layers", "no_inner_retry", "backoff_budget_both", "breaker_at_A+budget", "shed_at_A+short_timeouts")],
            primary=("attempts_per_req", "b_load_multiplier", "recovery_s", "good_pct"), plots=("attempts_rps", "ok_rps", "p99_ms"),
            verify=lambda a: [chk("outer retries amplify load into A (>2×)", g(a, "baseline_retries_both_layers", "attempts_per_req") > 2.0, f"{g(a,'baseline_retries_both_layers','attempts_per_req'):.2f}×"),
                              chk("baseline never recovers after B heals (metastable)", g(a, "baseline_retries_both_layers", "recovery_s") == float("inf"), ""),
                              chk("inner retries are second-order (|Δgood%| < 5 pts)", abs(g(a, "baseline_retries_both_layers", "good_pct") - g(a, "no_inner_retry", "good_pct")) < 5,
                                  f"{g(a,'baseline_retries_both_layers','good_pct'):.1f} vs {g(a,'no_inner_retry','good_pct'):.1f}"),
                              chk("breaker+budget recovers (finite) with good% > 75", g(a, "breaker_at_A+budget", "recovery_s") < 30 and g(a, "breaker_at_A+budget", "good_pct") > 75, ""),
                              chk("shedding at A recovers with good% > 75", g(a, "shed_at_A+short_timeouts", "recovery_s") < 30 and g(a, "shed_at_A+short_timeouts", "good_pct") > 75, "")])
def e23(v, seed, ctx):
    """Note (finding): A's 40 blocked workers cap concurrent calls into B, so B's queue stays short and a *generous* inner timeout
    (1 s) never fires — a worker pool is an implicit bulkhead. Layered retries bite when the inner timeout (here 80 ms, 4× B's healthy latency)
    is tight relative to B's stressed latency, which is common in real configs."""
    D, t1, t2 = ctx.d(240, lo=170), 20.0, 50.0
    n = v["name"]
    w = World(seed, D, slo=1.0)
    B = w.service("B", workers=20, svc=exp_dist())               # capacity 1000 rps
    shed = n.startswith("shed")
    A = w.service("A", main=True, workers=40, svc=0.005, qcap=60 if shed else None, max_wait=0.3 if shed else None)
    _degrade(w, B, t1, t2, 0.4)
    inner_retry = {"baseline_retries_both_layers": RetryPolicy("immediate", 4), "no_inner_retry": RetryPolicy("none", 1),
                   "backoff_budget_both": RetryPolicy("expjit", 4, base=0.1), "breaker_at_A+budget": RetryPolicy("expjit", 4, base=0.1),
                   "shed_at_A+short_timeouts": RetryPolicy("none", 1)}[n]
    inner = Client(w.sim, Metrics(per_bin_latency=False), B.submit, timeout=0.08, retry=inner_retry,
                   budget=RetryBudget(0.1) if n in ("backoff_budget_both", "breaker_at_A+budget") else None,
                   breaker=Breaker(window=40, min_calls=20, threshold=0.5, open_s=3.0) if n.startswith("breaker") else None)
    A.handler = lambda req, done: inner.call(Req(0, w.sim.now, req.cls, req.prio, req.tenant), lambda r, o, l: done("ok" if o == "ok" else "error"))
    outer = {"baseline_retries_both_layers": RetryPolicy("immediate", 4), "no_inner_retry": RetryPolicy("immediate", 4),
             "backoff_budget_both": RetryPolicy("expjit", 4, base=0.1), "breaker_at_A+budget": RetryPolicy("expjit", 4, base=0.1),
             "shed_at_A+short_timeouts": RetryPolicy("expjit", 3, base=0.1)}[n]
    cl = w.client(A.submit, timeout=1.0 if shed else 2.0, retry=outer,
                  budget=RetryBudget(0.1) if n in ("backoff_budget_both", "breaker_at_A+budget") else None)
    w.open(constant(700), cl)
    w.run()
    r = w.result(fault_end=t2, markers=[(t1, "B slows"), (t2, "B healthy")])
    r.scalars["b_load_multiplier"] = w.m.tot["B.arr"] / max(1.0, w.m.tot["offered"])
    r.series["attempts_rps"] = w.m.series("B.arr", w.nbins())
    return r


# ---------------------------------------------------------------- E24
@experiment("E24", 4, "Outage recovery: backlog draining time vs utilisation, and elastic catch-up",
            "After a consumer outage of length T the backlog λT drains at rate (μ−λ): drain time = λT/(μ−λ) blows up as ρ→1; temporarily doubling consumers shortens it dramatically.",
            "Simulated drain time within ~25% of λT/(μ−λ) for ρ=0.5/0.7/0.9; the 2× catch-up variant drains >2× faster than ρ=0.9 baseline.",
            lambda c: [{"name": "rho_0.5", "rho": 0.5, "scale": 1}, {"name": "rho_0.7", "rho": 0.7, "scale": 1},
                       {"name": "rho_0.9", "rho": 0.9, "scale": 1}, {"name": "rho_0.9_catchup_2x", "rho": 0.9, "scale": 2}],
            primary=("drain_s", "theory_drain_s", "max_queue"), plots=("queue",),
            verify=lambda a: [chk("drain time within 25% of theory (ρ=0.7)", abs(g(a, "rho_0.7", "drain_s") / g(a, "rho_0.7", "theory_drain_s") - 1) < 0.25,
                                  f"{g(a,'rho_0.7','drain_s'):.0f}s vs {g(a,'rho_0.7','theory_drain_s'):.0f}s"),
                              chk("drain time explodes toward ρ→1", g(a, "rho_0.9", "drain_s") > 3 * g(a, "rho_0.5", "drain_s"), ""),
                              chk("2× catch-up drains >2× faster", g(a, "rho_0.9_catchup_2x", "drain_s") < 0.5 * g(a, "rho_0.9", "drain_s"), "")])
def e24(v, seed, ctx):
    D, t1, t2 = 420, 30.0, 60.0
    lam = v["rho"] * CAPACITY
    w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist(), per_bin_latency=False)
    w.sim.at(t1, s.set_workers, 0)
    w.sim.at(t2, s.set_workers, WORKERS * v["scale"])
    if v["scale"] > 1:
        def back():
            if w.sim.now > t2 and len(s.q) < 5 and s.workers != WORKERS:
                s.set_workers(WORKERS)
        w.sim.every(1.0, back)
    w.open(constant(lam), w.client(s.submit))
    w.run()
    r = w.result(markers=[(t1, "consumers down"), (t2, "consumers up")])
    q = r.series["queue"]
    drain = next((i - t2 for i in range(int(t2), len(q)) if q[i] <= 10), float("inf"))
    r.scalars["drain_s"] = drain
    r.scalars["theory_drain_s"] = lam * (t2 - t1) / (CAPACITY - lam)
    return r
