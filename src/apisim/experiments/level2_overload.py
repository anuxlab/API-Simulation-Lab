"""Level 2 — Overload & queue management: spikes, gradual overload, queue bounds, disciplines, admission control, backpressure."""
from collections import deque
from ..registry import experiment
from ..kit import World, api_world
from ..workload import constant, spike, ramp, ReqFactory
from ..policies import token_admit
from ..metrics import mean_ci
from .common import *


# ---------------------------------------------------------------- E07
@experiment("E07", 2, "Sudden traffic spike (100 → 3,000 rps for 6 s) — queue policy comparison",
            "Without bounds, a short spike leaves a backlog of zombie work (requests whose clients already timed out) that "
            "extends the outage long after the spike; bounding the queue and dropping expired work shortens recovery.",
            "unbounded recovery ≫ bounded; drop-expired recovers fastest; token-bucket gateway keeps goodput highest during the spike.",
            lambda c: [{"name": "unbounded", "qcap": None, "de": False},
                       {"name": "bounded_q200", "qcap": 200, "de": False},
                       {"name": "bounded_q200_drop_expired", "qcap": 200, "de": True},
                       {"name": "unbounded_drop_expired", "qcap": None, "de": True}],
            primary=("recovery_s", "good_pct", "wasted_responses"), plots=("offered_rps", "good_rps", "queue", "p99_ms"),
            verify=lambda a: [chk("unbounded queue recovers slower than bounded", g(a, "unbounded", "recovery_s") > g(a, "bounded_q200", "recovery_s"),
                                  f"{g(a,'unbounded','recovery_s'):.0f}s vs {g(a,'bounded_q200','recovery_s'):.0f}s"),
                              chk("drop-expired wastes less work than keeping zombies", g(a, "unbounded_drop_expired", "wasted_responses") < g(a, "unbounded", "wasted_responses"), ""),
                              chk("deadline propagation is redundant once the queue is bounded below the timeout (Δgood < 1 pt)", abs(g(a, "bounded_q200", "good_pct") - g(a, "bounded_q200_drop_expired", "good_pct")) < 1, "queue wait ≤ 0.4 s < 1 s timeout ⇒ nothing ever expires in the queue")])
def e07(v, seed, ctx):
    """Clients time out after 1 s. 'Zombie work' = server still processes a request after its client gave up."""
    D, t1, t2 = ctx.d(120), 20.0, 26.0
    w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist(), qcap=v["qcap"], drop_expired=v["de"])
    w.open(spike(100, 3000, t1, t2), w.client(s.submit, timeout=1.0))
    w.run()
    return w.result(fault_end=t2, markers=[(t1, "spike on"), (t2, "spike off")])


# ---------------------------------------------------------------- E08
@experiment("E08", 2, "Gradual overload (ramp 50 → 1,000 rps): find the knee, observe goodput collapse",
            "Throughput saturates at capacity but *goodput* (responses inside the SLO) collapses beyond the knee if queues are unbounded; "
            "bounding queueing delay preserves goodput at the cost of explicit rejections.",
            "Knee ≈ 500 rps for all; unbounded goodput → ~0 at the end of the ramp; bounded/shedding keeps ≈ capacity.",
            lambda c: [{"name": "unbounded", "qcap": None, "mw": None},
                       {"name": "bounded_q100", "qcap": 100, "mw": None},
                       {"name": "shed_wait_200ms", "qcap": None, "mw": 0.2}],
            primary=("knee_rps", "good_rps", "rejected_pct"), plots=("offered_rps", "good_rps", "p99_ms"),
            verify=lambda a: [chk("knee within 350–650 rps", 350 < g(a, "unbounded", "knee_rps") < 650, f"{g(a,'unbounded','knee_rps'):.0f}"),
                              chk("bounded keeps goodput ≥ 70% of capacity in the final third", g(a, "bounded_q100", "tail_good_rps") > 350,
                                  f"{g(a,'bounded_q100','tail_good_rps'):.0f} rps"),
                              chk("unbounded goodput collapses in the final third (<150 rps)", g(a, "unbounded", "tail_good_rps") < 150,
                                  f"{g(a,'unbounded','tail_good_rps'):.0f} rps")])
def e08(v, seed, ctx):
    D = ctx.d(240)
    w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist(), qcap=v["qcap"], max_wait=v["mw"])
    prof = ramp(50, 1000, D)
    w.open(prof, w.client(s.submit))
    w.run()
    r = w.result()
    p99 = r.series["p99_ms"]
    knee = float("nan")
    for i, x in enumerate(p99):
        if x == x and x > SLO * 1000 * 0.5:     # p99 above half the SLO
            knee = prof[min(i, len(prof) - 1)][1]
            break
    g3 = r.series["good_rps"][2 * len(p99) // 3:]
    r.scalars["knee_rps"] = knee
    r.scalars["tail_good_rps"] = sum(g3) / max(1, len(g3))
    return r


# ---------------------------------------------------------------- E09
@experiment("E09", 2, "Queue saturation: bounded vs unbounded queue size at sustained 1.3× overload",
            "Small queues reject early but keep latency inside the SLO; large queues convert rejections into timeouts and wasted work (bufferbloat).",
            "good_pct peaks at small/moderate caps (≈ capacity/offered = 77%), a cliff appears when queue_cap/μ reaches the client timeout (Little's law), and unbounded is the worst; p99 rises with cap.",
            lambda c: [{"name": f"q_{q}", "qcap": q} for q in (0, 10, 50, 200, 1000, None)],
            primary=("good_pct", "p99_ms", "timeout_pct", "rejected_pct"), plots=("queue", "p99_ms"),
            verify=lambda a: [chk("bufferbloat cliff: qcap/μ ≥ timeout (q=1000 → 2 s wait ≥ 2 s timeout) collapses goodput (<5%)", g(a, "q_1000", "good_pct") < 5, f"{g(a,'q_1000','good_pct'):.1f}%"),
                              chk("a tiny buffer beats none (statistical multiplexing: q_10 > q_0 by ≥5 pts)", g(a, "q_10", "good_pct") > g(a, "q_0", "good_pct") + 5, ""),
                              chk("p99 non-decreasing with queue size", g(a, "q_10", "p99_ms") <= g(a, "q_200", "p99_ms") * 1.05 <= g(a, "q_1000", "p99_ms") * 1.2, ""),
                              chk("unbounded queue has the lowest goodput share", g(a, "q_None", "good_pct") <= min(g(a, x, "good_pct") for x in ("q_10", "q_50")), "")])
def e09(v, seed, ctx):
    D = ctx.d(120)
    w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist(), qcap=v["qcap"])
    w.open(constant(1.3 * CAPACITY), w.client(s.submit, timeout=2.0))
    w.run()
    return w.result()


# ---------------------------------------------------------------- E10
def _class_extras(w):
    out = {}
    for c in ("critical", "normal", "batch"):
        h = w.m.h.get("ok." + c)
        off = max(1.0, w.m.tot["off." + c])
        out[f"{c}_p99_ms"] = h.q(0.99) * 1000 if h and h.n else float("nan")
        out[f"{c}_ok_pct"] = 100 * (h.n if h else 0) / off
    return out


MIX = [("critical", 0.1, 0), ("normal", 0.6, 1), ("batch", 0.3, 2)]


@experiment("E10", 2, "Queue discipline under overload: FIFO vs LIFO vs priority vs FIFO-with-queue-timeout",
            "Under sustained overload the discipline decides *who* suffers: priority queues protect critical traffic, LIFO protects the freshest requests, FIFO is the worst of both worlds.",
            "priority gives critical ≈100% success (and starves batch); FIFO collapses for everyone (<2%); LIFO and a queue-delay cap both rescue ~2/3 of ALL traffic without any notion of priority, because they stop serving requests whose clients have already given up.",
            lambda c: [{"name": "fifo", "disc": "fifo", "mw": None}, {"name": "lifo", "disc": "lifo", "mw": None}, {"name": "prio", "disc": "prio", "mw": None}, {"name": "fifo_queue_timeout_200ms", "disc": "fifo", "mw": 0.2}],
            primary=("critical_p99_ms", "critical_ok_pct", "batch_ok_pct"), plots=("p99_ms",),
            verify=lambda a: [chk("priority protects critical (success) vs FIFO", g(a, "prio", "critical_ok_pct") > g(a, "fifo", "critical_ok_pct") + 15,
                                  f"{g(a,'prio','critical_ok_pct'):.0f}% vs {g(a,'fifo','critical_ok_pct'):.0f}%"),
                              chk("priority sacrifices batch/normal (starvation)", g(a, "prio", "batch_ok_pct") < 5, ""),
                              chk("LIFO and queue-timeout rescue ≥50% of all classes with no priority logic", min(g(a, "lifo", "normal_ok_pct"), g(a, "fifo_queue_timeout_200ms", "normal_ok_pct")) > 50, ""),
                              chk("plain FIFO collapses (<5%)", g(a, "fifo", "normal_ok_pct") < 5, "")])
def e10(v, seed, ctx):
    D = ctx.d(120)
    w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist(), disc=v["disc"], qcap=None, max_wait=v["mw"])
    w.open(constant(1.5 * CAPACITY), w.client(s.submit, timeout=1.0), ReqFactory(classes=MIX, seed=seed))
    w.run()
    return w.result(extra=_class_extras(w))


# ---------------------------------------------------------------- E11
@experiment("E11", 2, "Admission control: 429 rate limiting vs 503 load-shedding vs priority-aware shedding",
            "Rejecting excess work early (cheaply) preserves goodput; priority-aware shedding additionally protects critical requests.",
            "All admission policies beat 'accept everything'; priority-aware shedding gives the best critical success rate.",
            lambda c: [{"name": "accept_all", "p": "none"}, {"name": "token_bucket_450rps_429", "p": "tb"},
                       {"name": "queue_len_shed_503", "p": "len"}, {"name": "priority_shed", "p": "prio"}],
            primary=("good_pct", "critical_ok_pct", "rejected_pct"), plots=("good_rps", "p99_ms"),
            verify=lambda a: [chk("any admission control beats accept-all on goodput", min(g(a, x, "good_pct") for x in ("token_bucket_450rps_429", "queue_len_shed_503", "priority_shed")) > g(a, "accept_all", "good_pct"), ""),
                              chk("priority shedding best for critical", g(a, "priority_shed", "critical_ok_pct") >= g(a, "queue_len_shed_503", "critical_ok_pct"),
                                  f"{g(a,'priority_shed','critical_ok_pct'):.0f}% vs {g(a,'queue_len_shed_503','critical_ok_pct'):.0f}%")])
def e11(v, seed, ctx):
    D = ctx.d(120)
    p = v["p"]
    adm = None
    if p == "tb":
        adm = token_admit(450, 50)
        adm.sim = None
    elif p == "len":
        adm = lambda req, svc: len(svc.q) < 60
    elif p == "prio":
        lim = {0: 200, 1: 60, 2: 15}
        adm = lambda req, svc: len(svc.q) < lim[req.prio]
    w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist(), qcap=None, admit=adm)
    if p == "tb":
        adm.sim = w.sim
    w.open(constant(1.5 * CAPACITY), w.client(s.submit, timeout=1.0), ReqFactory(classes=MIX, seed=seed))
    w.run()
    return w.result(extra=_class_extras(w))


# ---------------------------------------------------------------- E12
@experiment("E12", 2, "Backpressure: unbounded buffer vs drop-on-full vs blocking the producer",
            "Backpressure converts silent loss/latency inside the system into explicit lag at the source: nothing is lost, buffer memory stays bounded.",
            "unbounded: queue (memory) grows without bound; drop: loses ≈ (λ−μ)/λ of items; block: 0 loss, bounded buffer, producer lag grows.",
            lambda c: [{"name": "unbounded_buffer", "mode": "unb"}, {"name": "drop_on_full", "mode": "drop"}, {"name": "block_producer", "mode": "block"}],
            primary=("lost_pct", "max_queue", "max_source_backlog", "p99_ms"), plots=("queue", "p99_ms"),
            verify=lambda a: [chk("blocking loses nothing", g(a, "block_producer", "lost_pct") < 0.5, ""),
                              chk("dropping loses >20% at 1.5× overload", g(a, "drop_on_full", "lost_pct") > 20, f"{g(a,'drop_on_full','lost_pct'):.0f}%"),
                              chk("blocking bounds the buffer", g(a, "block_producer", "max_queue") <= 101, ""),
                              chk("unbounded buffer grows ≫ cap", g(a, "unbounded_buffer", "max_queue") > 1000, ""),
                              chk("backpressure moves the queue upstream — it does NOT reduce end-to-end latency (p99 within 5%)", abs(g(a, "block_producer", "p99_ms") / g(a, "unbounded_buffer", "p99_ms") - 1) < 0.05, "")])
def e12(v, seed, ctx):
    """A pipeline stage with buffer cap 100. Latency is measured end-to-end from the moment the item was *produced*."""
    D = ctx.d(120)
    cap = None if v["mode"] == "unb" else 100
    w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist(), qcap=cap)
    cl = w.client(s.submit)
    fac = ReqFactory(seed=seed)
    sim = w.sim
    if v["mode"] != "block":
        w.open(constant(1.5 * CAPACITY), cl, fac)
        w.run()
        r = w.result(extra={})
        r.scalars["lost_pct"] = r.scalars["rejected_pct"]
        r.scalars["max_source_backlog"] = 0.0
        return r
    src, mx = deque(), [0]

    def pump():
        while src and len(s.q) < 100:
            cl.call(src.popleft(), lambda *a: pump(), keep_t0=True)

    from ..workload import OpenLoop

    def produce():
        src.append(fac.make(sim.now))
        mx[0] = max(mx[0], len(src))
        pump()
    OpenLoop(sim, constant(1.5 * CAPACITY), produce, D, True, seed).start()
    w.run()
    r = w.result()
    r.scalars["lost_pct"] = 100 * w.m.tot["failed"] / max(1.0, w.m.tot["offered"])
    r.scalars["max_source_backlog"] = float(mx[0])
    return r
