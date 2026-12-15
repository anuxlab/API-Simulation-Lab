"""Level 5 — Research: adaptive control, latency-aware routing, deadline scheduling, fairness, predictive scaling, Pareto search."""
from ..registry import experiment
from ..kit import World, api_world
from ..core import LoadBalancer
from ..metrics import jain
from ..policies import token_admit, AdaptiveConcurrency, gateway, Autoscaler
from ..workload import constant, sine, spike, bursts, ReqFactory
from .common import *
from .level2_overload import _class_extras, MIX


# ---------------------------------------------------------------- E25
@experiment("E25", 5, "Adaptive rate limiting (AIMD concurrency limit) vs static limits when capacity changes",
            "A static limit is right for only one capacity: tuned for the healthy state it fails to protect during degradation; tuned for the degraded state it wastes capacity. "
            "An AIMD limiter driven by observed latency tracks capacity without being told.",
            "adaptive: highest good% over the whole run; static_450 collapses in the dip; static_250 rejects ~half of the healthy-period traffic.",
            lambda c: [{"name": "no_limit", "p": "none"}, {"name": "static_450rps", "p": "s450"}, {"name": "static_250rps", "p": "s250"}, {"name": "adaptive_aimd", "p": "aimd"}],
            primary=("good_pct", "win_good_pct", "rejected_pct", "p99_ms"), plots=("good_rps", "p99_ms"),
            verify=lambda a: [chk("adaptive beats static_450 and no_limit", g(a, "adaptive_aimd", "good_pct") > max(g(a, "static_450rps", "good_pct"), g(a, "no_limit", "good_pct")),
                                  f"{g(a,'adaptive_aimd','good_pct'):.0f}% vs {g(a,'static_450rps','good_pct'):.0f}%/{g(a,'no_limit','good_pct'):.0f}%"),
                              chk("adaptive beats over-conservative static_250", g(a, "adaptive_aimd", "good_pct") > g(a, "static_250rps", "good_pct"), "")])
def e25(v, seed, ctx):
    D, t1, t2 = ctx.d(180, lo=140), 40.0, 100.0
    w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist())
    _ = w.sim.at(t1, setattr, s, "speed", 0.5), w.sim.at(t2, setattr, s, "speed", 1.0)
    p = v["p"]
    if p == "none":
        tgt = s.submit
    elif p in ("s450", "s250"):
        tgt = gateway(w.sim, w.m, s.submit, admit=token_admit(450 if p == "s450" else 250, 50))
    else:
        tgt = gateway(w.sim, w.m, s.submit, limiter=AdaptiveConcurrency(w.sim, init=20, lo=2, hi=200, lat_thresh=0.1))
    w.open(constant(430), w.client(tgt, timeout=1.0))
    w.run()
    return w.result(markers=[(t1, "capacity −50%"), (t2, "restored")], window=(t1, t2))


# ---------------------------------------------------------------- E26
@experiment("E26", 5, "Gray failure: latency-aware routing when one replica silently degrades (4× slower, still 'healthy')",
            "Health checks do not see a replica that answers slowly; round-robin keeps sending it 25% of traffic. Routing on observed load or latency (least-connections, EWMA) steers around it.",
            "rr loses a large share of requests; lc/p2c/ewma stay >95% good.",
            lambda c: [{"name": p, "p": p} for p in ("rr", "random", "p2c", "lc", "ewma")],
            primary=("win_good_pct", "good_pct", "p99_ms", "timeout_pct"), plots=("good_rps", "p99_ms"),
            verify=lambda a: [chk("rr suffers inside the gray-failure window (win_good < 85%)", g(a, "rr", "win_good_pct") < 85, f"{g(a,'rr','win_good_pct'):.0f}% (whole-run {g(a,'rr','good_pct'):.0f}%: diluted by run length)"),
                              chk("lc/p2c/ewma all > 95% good inside the window", all(g(a, x, "win_good_pct") > 95 for x in ("lc", "p2c", "ewma")), "")])
def e26(v, seed, ctx):
    D, t1, t2 = ctx.d(150, lo=110), 30.0, 90.0
    w = World(seed, D)
    bs = [w.service(f"b{i}", workers=5, svc=exp_dist()) for i in range(4)]
    w.sim.at(t1, setattr, bs[2], "speed", 0.25)
    w.sim.at(t2, setattr, bs[2], "speed", 1.0)
    lb = LoadBalancer(w.sim, bs, v["p"])
    w.open(constant(600), w.client(lb.submit, timeout=1.0))
    w.run()
    return w.result(markers=[(t1, "b2 degrades"), (t2, "b2 heals")], window=(t1, t2))


# ---------------------------------------------------------------- E27
@experiment("E27", 5, "Deadline-aware scheduling: FIFO vs priority vs EDF (earliest-deadline-first) at 1.15× load",
            "When classes have different deadlines, scheduling by deadline (EDF) wastes the least work; priority protects the critical class but starves others; FIFO misses deadlines for everyone.",
            "EDF (+ expired-work dropping) achieves the highest overall success; priority has the best critical success.",
            lambda c: [{"name": "fifo", "d": "fifo", "de": False}, {"name": "priority", "d": "prio", "de": False},
                       {"name": "edf", "d": "edf", "de": False}, {"name": "edf+drop_expired", "d": "edf", "de": True}],
            primary=("ok_pct", "critical_ok_pct", "normal_ok_pct", "batch_ok_pct"), plots=("p99_ms",),
            verify=lambda a: [chk("edf+drop_expired > fifo on overall success", g(a, "edf+drop_expired", "ok_pct") > g(a, "fifo", "ok_pct") + 5,
                                  f"{g(a,'edf+drop_expired','ok_pct'):.0f}% vs {g(a,'fifo','ok_pct'):.0f}%"),
                              chk("priority best for critical", g(a, "priority", "critical_ok_pct") >= max(g(a, x, "critical_ok_pct") for x in ("fifo", "edf")) - 1, "")])
def e27(v, seed, ctx):
    D = ctx.d(120)
    w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist(), disc=v["d"], drop_expired=v["de"])
    cl = w.client(s.submit, timeout={"critical": 0.2, "normal": 1.0, "batch": 5.0})
    w.open(constant(1.15 * CAPACITY), cl, ReqFactory(classes=MIX, seed=seed))
    w.run()
    return w.result(extra=_class_extras(w))


# ---------------------------------------------------------------- E28
def _waterfill(demands, cap):
    n, share, rem = len(demands), [0.0] * len(demands), cap
    idx = sorted(range(n), key=lambda i: demands[i])
    for k, i in enumerate(idx):
        fair = rem / (n - k)
        share[i] = min(demands[i], fair)
        rem -= share[i]
    return share


@experiment("E28", 5, "Multi-tenant fairness: noisy neighbour vs FIFO, DRR fair queueing and per-tenant quotas",
            "Under FIFO a heavy tenant takes service in proportion to its arrival rate and degrades everyone; deficit-round-robin with per-tenant queue bounds (or quotas) approaches max-min fairness.",
            "Jain index of throughput relative to max-min fair share: drr/quota ≫ fifo; light tenants keep >90% success under drr.",
            lambda c: [{"name": "fifo", "m": "fifo"}, {"name": "drr_fair_queue", "m": "drr"}, {"name": "per_tenant_quota_60rps", "m": "quota"}],
            primary=("maxmin_jain", "light_ok_pct", "heavy_ok_pct", "ok_rps"), plots=("ok_rps",),
            verify=lambda a: [chk("DRR light tenants >90% success", g(a, "drr_fair_queue", "light_ok_pct") > 90, f"{g(a,'drr_fair_queue','light_ok_pct'):.0f}%"),
                              chk("FIFO sheds well-behaved tenants proportionally (light <90% although within fair share)", g(a, "fifo", "light_ok_pct") < 90, f"{g(a,'fifo','light_ok_pct'):.0f}%"),
                              chk("max-min Jain: DRR > FIFO", g(a, "drr_fair_queue", "maxmin_jain") > g(a, "fifo", "maxmin_jain"), "")])
def e28(v, seed, ctx):
    D = ctx.d(120)
    tenants = [("heavy", 0.70)] + [(f"l{i}", 0.30 / 9) for i in range(9)]
    total = 1.2 * CAPACITY
    m = v["m"]
    if m == "drr":
        adm = lambda req, svc: len(svc.q.qs.get(req.tenant, ())) < 20
        w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist(), disc="fair", qcap=None, admit=adm)
    elif m == "quota":
        adm = token_admit(60, 20, key=lambda r: r.tenant)
        w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist(), disc="fifo", qcap=200, admit=adm)
        adm.sim = w.sim
    else:
        w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist(), disc="fifo", qcap=200)
    w.open(constant(total), w.client(s.submit, timeout=1.0), ReqFactory(tenants=tenants, seed=seed))
    w.run()
    dem = [total * t[1] for t in tenants]
    fair = _waterfill(dem, CAPACITY)
    got = [w.m.tot["ok@" + t[0]] / D for t in tenants]
    x = [g_ / f_ if f_ > 0 else 1.0 for g_, f_ in zip(got, fair)]
    light = [w.m.tot["ok@" + t[0]] / max(1.0, w.m.tot["offt@" + t[0]]) for t in tenants[1:]]
    heavy = w.m.tot["ok@heavy"] / max(1.0, w.m.tot["offt@heavy"])
    return w.result(extra={"maxmin_jain": jain([min(1.0, xi) for xi in x]), "light_ok_pct": 100 * sum(light) / len(light), "heavy_ok_pct": 100 * heavy})


# ---------------------------------------------------------------- E29
@experiment("E29", 5, "Predictive vs reactive autoscaling (15 s provisioning delay, oscillating demand)",
            "Because capacity arrives late, reactive scaling is always one step behind a rising load; trend-aware (Holt) prediction scales early, trading a little cost for fewer SLO violations.",
            "predictive good% ≥ reactive good%; both far cheaper than static peak provisioning; static_low violates the SLO at every crest.",
            lambda c: [{"name": "static_low_10", "k": "static", "n": 10}, {"name": "static_peak_30", "k": "static", "n": 30},
                       {"name": "reactive", "k": "reactive", "n": 10}, {"name": "predictive_holt", "k": "predictive", "n": 10}],
            primary=("good_pct", "worker_seconds", "p99_ms"), plots=("offered_rps", "workers", "p99_ms"),
            verify=lambda a: [chk("predictive ≥ reactive on good%", g(a, "predictive_holt", "good_pct") >= g(a, "reactive", "good_pct") - 0.5,
                                  f"{g(a,'predictive_holt','good_pct'):.1f}% vs {g(a,'reactive','good_pct'):.1f}%"),
                              chk("predictive cheaper than static peak", g(a, "predictive_holt", "worker_seconds") < 0.85 * g(a, "static_peak_30", "worker_seconds"), ""),
                              chk("static_low clearly worse", g(a, "static_low_10", "good_pct") < g(a, "predictive_holt", "good_pct") - 10, "")])
def e29(v, seed, ctx):
    D = ctx.d(480, lo=300)
    w, s = api_world(seed, D, workers=v["n"], svc=exp_dist(), qcap=300)
    Autoscaler(w.sim, s, SVC_MEAN, kind=v["k"], lo=4, hi=40, interval=5.0, delay=15.0, target_util=0.65)
    w.open(sine(450, 330, 240, D), w.client(s.submit, timeout=1.0))
    w.run()
    return w.result()


# ---------------------------------------------------------------- E30
def _pareto(points):
    """points: {name: (obj1, obj2, obj3)} all minimised."""
    front = []
    for n, p in points.items():
        if not any(all(q[i] <= p[i] for i in range(len(p))) and any(q[i] < p[i] for i in range(len(p))) for m, q in points.items() if m != n):
            front.append(n)
    return front


def _e30_verify(a):
    pts = {n: (g(a, n, "p99_ms"), g(a, n, "fail_pct"), g(a, n, "worker_seconds")) for n in a}
    front = _pareto(pts)
    best_cost = min(front, key=lambda n: pts[n][2])
    return [chk("Pareto front is non-trivial (2 ≤ |front| < #configs)", 2 <= len(front) < len(pts), f"{len(front)}/{len(pts)} non-dominated"),
            chk("dominated configurations exist (naive tuning wastes resources)", len(front) < len(pts), ""),
            chk("front spans a real cost range (max/min worker-seconds ≥ 1.5)", max(pts[n][2] for n in front) / max(1e-9, pts[best_cost][2]) >= 1.5,
                "front: " + ", ".join(sorted(front)[:12]) + (" …" if len(front) > 12 else ""))]


@experiment("E30", 5, "Multi-objective configuration search: p99 latency × failure rate × cost (Pareto front)",
            "No single (workers, queue cap, timeout) setting is best on all objectives; the set of non-dominated configurations is the real answer and many 'reasonable' settings are strictly dominated.",
            "A Pareto front with ≥2 configurations spanning a cost range; several configurations are dominated.",
            lambda c: [{"name": f"w{w}_q{q}_t{int(t*1000)}", "w": w, "q": q, "t": t} for w in (8, 10, 14, 20) for q in (20, 200) for t in (0.25, 1.0)],
            primary=("p99_ms", "fail_pct", "worker_seconds"), plots=(), verify=_e30_verify)
def e30(v, seed, ctx):
    D = ctx.d(90, lo=60)
    w, s = api_world(seed, D, workers=v["w"], svc=exp_dist(), qcap=v["q"])
    w.open(bursts(250, 800, 8, 22, D), w.client(s.submit, timeout=v["t"]))
    w.run()
    r = w.result()
    r.scalars["fail_pct"] = 100 - r.scalars["ok_pct"]
    return r
