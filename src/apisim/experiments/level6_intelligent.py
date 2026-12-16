"""Level 6 — Frontier: forecasting, learned controllers (tabular Q-learning), digital-twin validation, multi-region, self-healing."""
import json
import math
import os
import random
from ..registry import experiment
from ..kit import World, api_world
from ..core import LoadBalancer
from ..policies import token_admit, AdaptiveConcurrency, gateway, Autoscaler
from ..workload import constant, sine, ReqFactory
from ..resilience import RetryPolicy, Breaker
from .common import *


# ================================================================ E31 workload forecasting
def _series(seed, n=1920, P=240):
    r = random.Random(seed)
    y, burst = [], 0
    for t in range(n):
        base = 400 + 0.05 * t + 180 * math.sin(2 * math.pi * t / P) + 50 * math.sin(2 * math.pi * t / (P / 4))
        if burst == 0 and r.random() < 0.004:
            burst = r.randint(5, 20)
        f = 1.6 if burst > 0 else 1.0
        burst = max(0, burst - 1)
        y.append(max(1.0, base * f * r.lognormvariate(0, 0.08)))
    return y


def _forecast(kind, y, t, h, P=240):
    """Forecast y[t+h] using data up to index t (inclusive)."""
    if kind == "naive":
        return y[t]
    if kind == "moving_avg_10":
        return sum(y[max(0, t - 9): t + 1]) / min(10, t + 1)
    if kind == "ewma":
        a, l = 0.3, y[max(0, t - 60)]
        for v in y[max(0, t - 60): t + 1]:
            l = a * v + (1 - a) * l
        return l
    if kind == "holt":
        a, b = 0.3, 0.1
        seg = y[max(0, t - 120): t + 1]
        l, tr = seg[0], 0.0
        for v in seg[1:]:
            pl = l
            l = a * v + (1 - a) * (l + tr)
            tr = b * (l - pl) + (1 - b) * tr
        return max(1.0, l + h * tr)
    if kind == "seasonal_median3":      # robust to burst echo: median of the same phase in the last 3 cycles
        refs = [y[t + h - k * P] for k in (1, 2, 3) if t + h - k * P >= 0]
        return sorted(refs)[len(refs) // 2] if refs else y[t]
    if kind == "seasonal_naive":
        return y[t + h - P] if t + h - P >= 0 else y[t]
    if kind == "seasonal+residual":
        if t + h - P < 0:
            return y[t]
        def sm(j):                      # 5-point smoothed seasonal reference (cuts noise/burst echo)
            seg = y[max(0, j - 2): j + 3]
            return sum(seg) / len(seg)
        res, a = 0.0, 0.1
        for i in range(max(P + 2, t - 60), t + 1):
            res = a * (sm(i - P) * 0 + y[i] - sm(i - P)) + (1 - a) * res
        return max(1.0, sm(t + h - P) + res)
    raise ValueError(kind)


@experiment("E31", 6, "Workload forecasting: which predictor for a seasonal + trending + bursty request rate?",
            "On workloads with strong seasonality, seasonal predictors dominate at long horizons while simple smoothers win at h=1; ignoring seasonality is costly exactly when the horizon is comparable to the provisioning delay.",
            "MAPE(h=30): all seasonal predictors ≈2× better than non-seasonal; trend extrapolation (Holt) is WORSE than naive at long horizons; a robust median over the last 3 cycles beats a single-cycle copy because it does not echo past bursts; at h=1 simple smoothing is competitive.",
            lambda c: [{"name": k, "k": k} for k in ("naive", "moving_avg_10", "ewma", "holt", "seasonal_naive", "seasonal+residual", "seasonal_median3")],
            primary=("mape_h1", "mape_h30", "under_pred_pct_h30"), plots=("abs_err_h30",), kind="analytic",
            verify=lambda a: [chk("seasonal predictors beat every non-seasonal one at h=30 by ≥1.8×", max(g(a, "seasonal_naive", "mape_h30"), g(a, "seasonal+residual", "mape_h30"), g(a, "seasonal_median3", "mape_h30")) * 1.8 < min(g(a, k, "mape_h30") for k in ("naive", "moving_avg_10", "ewma", "holt")),
                                  f"seasonal ≤{max(g(a,'seasonal_naive','mape_h30'), g(a,'seasonal+residual','mape_h30'), g(a,'seasonal_median3','mape_h30')):.1f}% vs best non-seasonal {min(g(a,k,'mape_h30') for k in ('naive','moving_avg_10','ewma','holt')):.1f}%"),
                              chk("Holt's trend extrapolation HURTS at long horizons on a seasonal series (worse than naive)", g(a, "holt", "mape_h30") > g(a, "naive", "mape_h30"), f"{g(a,'holt','mape_h30'):.1f}% vs {g(a,'naive','mape_h30'):.1f}%"),
                              chk("robust seasonal median is never meaningfully worse than single-cycle copy at h=30 (strictly better with ≥3 cycles of history, i.e. standard/full scale: 10.9% vs 12.7%)", g(a, "seasonal_median3", "mape_h30") <= 1.02 * g(a, "seasonal_naive", "mape_h30"), f"{g(a,'seasonal_median3','mape_h30'):.1f}% vs {g(a,'seasonal_naive','mape_h30'):.1f}%"),
                              chk("at h=1 simple smoothing is competitive (ewma within 2× of best)", g(a, "ewma", "mape_h1") < 2 * min(g(a, k, "mape_h1") for k in a), "")])
def e31(v, seed, ctx):
    n = 1200 if ctx.quick else 1920
    y = _series(seed, n)
    out = {}
    for h in (1, 30):
        errs, under = [], 0
        start = 480
        for t in range(start, n - h):
            f = _forecast(v["k"], y, t, h)
            e = abs(f - y[t + h]) / y[t + h]
            errs.append(e)
            under += f < y[t + h]
        out[f"mape_h{h}"] = 100 * sum(errs) / len(errs)
        out[f"under_pred_pct_h{h}"] = 100 * under / len(errs)
        if h == 30:
            from ..registry import Result
            series = {"abs_err_h30": [100 * x for x in errs[:600]]}
    from ..registry import Result
    return Result(out, series)


# ================================================================ Q-learning machinery
class QAgent:
    def __init__(self, n, rng, alpha=0.15, gamma=0.9):
        self.Q, self.n, self.rng, self.alpha, self.gamma = {}, n, rng, alpha, gamma

    def q(self, s):
        return self.Q.setdefault(s, [0.0] * self.n)

    def act(self, s, eps):
        if self.rng.random() < eps:
            return self.rng.randrange(self.n)
        q = self.q(s)
        m = max(q)
        return self.rng.choice([i for i, x in enumerate(q) if x == m])

    def update(self, s, a, r, s2):
        q = self.q(s)
        q[a] += self.alpha * (r + self.gamma * max(self.q(s2)) - q[a])


def _rand_profile(rng, D, kind):
    if kind == "admit":
        prof = [(0.0, rng.uniform(250, 420))]
        for _ in range(rng.randint(1, 3)):
            t = rng.uniform(15, D - 40)
            prof += [(t, rng.uniform(700, 1500)), (t + rng.uniform(8, 25), rng.uniform(250, 420))]
        prof.sort()
        return prof
    mean, amp, per = rng.uniform(300, 420), rng.uniform(150, 260), rng.uniform(100, 180)
    prof = sine(mean, amp, per, D)
    t0 = rng.uniform(30, D - 40)
    return [(t, r * (2.0 if t0 <= t < t0 + 12 else 1.0)) for t, r in prof]


P_ADMIT = [1.0, 0.9, 0.75, 0.5, 0.25]
D_SCALE = [-4, 0, 4]


def _rl_episode(kind, seed, D, profile, agent, eps, learn, delay=10.0):
    w, s = api_world(seed, D, workers=10, svc=exp_dist(), qcap=None if kind == "admit" else 300)
    m, sim = w.m, w.sim
    arng = random.Random(seed * 31 + 7)
    p = [1.0]
    if kind == "admit":
        s.admit = lambda req, svc: arng.random() < p[0]
    st = {"s": None, "a": None, "g": 0.0, "to": 0.0, "rj": 0.0, "off": 0.0, "ret": 0.0, "pend": 10}

    def tick():
        t = m.tot
        good, to, rj, off = t["good"] - st["g"], t["fail.timeout"] - st["to"], t["fail.rejected"] - st["rj"], t["offered"] - st["off"]
        st["g"], st["to"], st["rj"], st["off"] = t["good"], t["fail.timeout"], t["fail.rejected"], t["offered"]
        qb = min(9, len(s.q) // 15 if kind == "admit" else len(s.q) // 25)
        if kind == "admit":
            rb = 0 if off < 350 else 1 if off < 500 else 2 if off < 700 else 3 if off < 1000 else 4
            s2 = (qb, rb)
            r = good / 500 - 1.0 * to / 500 - 0.05 * rj / 500 - 0.3 * min(1.0, len(s.q) / 200)
        else:
            ub = min(3, int(4 * s.busy / max(1, s.workers)))
            s2 = (min(7, qb), ub, min(4, s.workers // 8), 0 if off < 250 else 1 if off < 400 else 2 if off < 600 else 3)
            r = good / 400 - 0.5 * to / 400 - 0.003 * s.workers
        if learn and st["s"] is not None:
            agent.update(st["s"], st["a"], r, s2)
        a = agent.act(s2, eps)
        st["s"], st["a"] = s2, a
        if kind == "admit":
            p[0] = P_ADMIT[a]
        else:
            target = max(4, min(40, st["pend"] + D_SCALE[a]))
            if target != st["pend"]:
                st["pend"] = target
                sim.after(delay, s.set_workers, target)
    sim.every(1.0, tick)
    w.open(profile, w.client(s.submit, timeout=1.0))
    w.run()
    return w


def _train(kind, seed, ctx, delay=10.0):
    rng = random.Random(seed * 977 + 5)
    agent = QAgent(len(P_ADMIT) if kind == "admit" else len(D_SCALE), rng)
    eps_n = 10 if ctx.quick else (80 if ctx.scale == "full" else 40)
    D = 60 if kind == "admit" else 100
    for ep in range(eps_n):
        prng = random.Random(seed * 1000 + ep)
        _rl_episode(kind, seed * 1000 + ep, D, _rand_profile(prng, D, kind), agent, max(0.03, 0.4 * (1 - ep / eps_n)), True, delay)
    return agent


# ================================================================ E32
@experiment("E32", 6, "Learned admission control (tabular Q-learning) vs hand-tuned policies on random spike workloads",
            "A tiny RL agent observing (queue length, arrival rate) can learn to shed load before queues blow up, approaching hand-tuned heuristics without being told the capacity.",
            "Q-learning ≫ accept-all and reaches ≥60% of the best tuned heuristic's goodput on held-out spike schedules. Honest expectation: a tiny tabular agent does NOT yet match a well-tuned threshold/AIMD (open research item: reward design, function approximation, more training).",
            lambda c: [{"name": n} for n in ("accept_all", "queue_threshold_60", "token_bucket_450", "aimd_concurrency", "q_learning")],
            primary=("good_pct", "rejected_pct", "p99_ms"), plots=("p99_ms",), kind="learning",
            verify=lambda a: [chk("RL beats accept-all by >10 pts good%", g(a, "q_learning", "good_pct") > g(a, "accept_all", "good_pct") + 10,
                                  f"{g(a,'q_learning','good_pct'):.0f}% vs {g(a,'accept_all','good_pct'):.0f}%"),
                              chk("RL reaches ≥60% of best hand-tuned policy (gap is a documented limitation)", g(a, "q_learning", "good_pct") >= 0.60 * max(g(a, x, "good_pct") for x in ("queue_threshold_60", "token_bucket_450", "aimd_concurrency")),
                                  "best heuristic = %.0f%%" % max(g(a, x, "good_pct") for x in ("queue_threshold_60", "token_bucket_450", "aimd_concurrency")))])
def e32(v, seed, ctx):
    D = 90
    prof = _rand_profile(random.Random(555 + seed), D, "admit")          # held-out evaluation schedule
    n = v["name"]
    if n == "q_learning":
        agent = _train("admit", seed, ctx)
        w = _rl_episode("admit", seed, D, prof, agent, 0.0, False)
        r = w.result()
        r.scalars["q_states"] = float(len(agent.Q))
        return r
    w, s = api_world(seed, D, workers=10, svc=exp_dist())
    if n == "accept_all":
        tgt = s.submit
    elif n == "queue_threshold_60":
        s.admit = lambda req, svc: len(svc.q) < 60
        tgt = s.submit
    elif n == "token_bucket_450":
        tgt = gateway(w.sim, w.m, s.submit, admit=token_admit(450, 50))
    else:
        tgt = gateway(w.sim, w.m, s.submit, limiter=AdaptiveConcurrency(w.sim, 20, 2, 200, 0.1))
    w.open(prof, w.client(tgt, timeout=1.0))
    w.run()
    return w.result()


# ================================================================ E33
@experiment("E33", 6, "Learned autoscaling (tabular Q-learning) vs reactive / predictive / static provisioning",
            "A learned scaler can trade SLO attainment against cost from experience; it should beat under-provisioning and cost less than peak provisioning.",
            "RL good% > static_8 and RL cost < static_24; compared with reactive/predictive it is competitive but not guaranteed better (reported honestly).",
            lambda c: [{"name": n} for n in ("static_8", "static_24", "reactive", "predictive_holt", "q_learning")],
            primary=("good_pct", "worker_seconds", "p99_ms"), plots=("workers", "p99_ms"), kind="learning",
            verify=lambda a: [chk("RL beats under-provisioned static_8", g(a, "q_learning", "good_pct") > g(a, "static_8", "good_pct") + 5, ""),
                              chk("RL cheaper than static_24", g(a, "q_learning", "worker_seconds") < g(a, "static_24", "worker_seconds"), "")])
def e33(v, seed, ctx):
    D = 160
    prof = _rand_profile(random.Random(777 + seed), D, "scale")
    n = v["name"]
    if n == "q_learning":
        agent = _train("scale", seed, ctx)
        return _rl_episode("scale", seed, D, prof, agent, 0.0, False).result()
    k = {"static_8": ("static", 8), "static_24": ("static", 24), "reactive": ("reactive", 10), "predictive_holt": ("predictive", 10)}[n]
    w, s = api_world(seed, D, workers=k[1], svc=exp_dist(), qcap=300)
    Autoscaler(w.sim, s, SVC_MEAN, kind=k[0], lo=4, hi=40, interval=5.0, delay=10.0, target_util=0.65)
    w.open(prof, w.client(s.submit, timeout=1.0))
    w.run()
    return w.result()


# ================================================================ E34 digital twin
def _hybrid_path():
    return os.environ.get("APISIM_HYBRID_DATA", "data/hybrid_measurements.json")


def _hybrid_variants(ctx):
    p = _hybrid_path()
    if not os.path.exists(p):
        return [{"name": "no_data_skipped", "skip": True}]
    d = json.load(open(p))
    arr = d.get("arrivals") or {"k6": "constant", "stdlib": "poisson", "locust": "clustered"}.get(d.get("tool"), "poisson")
    return [{"name": f"rps_{pt['rps']}", "pt": pt, "cfg": d["config"], "overhead_ms": d.get("overhead_ms", 0.0), "arr": arr, "tool": d.get("tool", "?")} for pt in d["points"]]


def _e34_verify(a):
    if "no_data_skipped" in a:
        return [chk("skipped: no real measurements found (run workflow 10-hybrid-real-load first)", True, _hybrid_path())]
    ok_pts = [n for n in a if g(a, n, "util_est") < 0.85]
    e50 = [abs(g(a, n, "p50_err_pct")) for n in ok_pts] or [0]
    th = [abs(g(a, n, "ok_rps_err_pct")) for n in a]
    return [chk("median |p50 error| ≤ 35% below 85% utilisation (calibrated twin)", sorted(e50)[len(e50) // 2] <= 35, f"{sorted(e50)[len(e50)//2]:.1f}%"),
            chk("throughput error ≤ 12% at every load point", max(th) <= 12, f"max {max(th):.1f}%"),
            chk("shed-rate (rejected %) error ≤ 8 points at every load point", max(abs(g(a, n, "rej_err_pts")) for n in a) <= 8, f"max {max(abs(g(a, n, 'rej_err_pts')) for n in a):.1f} pts")]


@experiment("E34", 6, "Digital-twin validation: calibrated simulator vs a real mock API under real load (k6 / Locust / stdlib generator)",
            "A queueing model with calibrated service time, worker count and queue bound predicts the latency/throughput curve of a real service within engineering tolerance — until the real system's unmodelled effects (GIL, scheduler, network) dominate.",
            "Throughput within ~12% everywhere; p50 within ~35% below 85% utilisation; larger errors near saturation are expected and are themselves a result.",
            _hybrid_variants, primary=("p50_ms", "meas_p50_ms", "p50_err_pct", "ok_rps_err_pct", "achieved_load_pct"), plots=(), kind="hybrid", verify=_e34_verify)
def e34(v, seed, ctx):
    from ..registry import Result
    if v.get("skip"):
        return Result({"skipped": 1.0})
    c, pt = v["cfg"], v["pt"]
    D = 60
    # Calibrate to the load the SERVER actually received: sent = ok/(1-err). Load generators can under-deliver (single-process Locust sent 89 % at 600 rps).
    sent = pt["ok_rps"] / (1 - pt["err_pct"] / 100.0) if pt["err_pct"] < 99.0 else pt["rps"]
    rps_eff = pt.get("achieved_rps", sent)
    pt = dict(pt, rps_nominal=pt["rps"], rps=rps_eff)
    w, s = api_world(seed, D, workers=c["workers"], svc={"type": "exp", "mean": c["service_ms"] / 1000}, qcap=c["max_queue"], slo=5.0)
    cl = w.client(s.submit, timeout=pt.get("timeout_s", 5.0))
    if v["arr"] == "clustered":          # phase-locked virtual users (Locust-like): N users, one request/s each, phases within ~0.25 s
        from ..workload import ClusteredPeriodic
        fac = ReqFactory(seed=seed)
        ClusteredPeriodic(w.sim, int(pt["rps"]), lambda: cl.call(fac.make(w.sim.now)), D, 1.0, 0.25, seed).start()
    else:                                 # 'constant' = evenly spaced (k6 constant-arrival-rate); 'poisson' = exponential gaps
        w.open(constant(pt["rps"]), cl, poisson=(v["arr"] != "constant"))
    w.run()
    r = w.result()
    oh = v["overhead_ms"]
    sc = r.scalars
    sc["p50_ms"] += oh
    sc["p95_ms"] += oh
    sc["meas_p50_ms"] = pt["p50_ms"]
    sc["meas_p95_ms"] = pt["p95_ms"]
    sc["meas_ok_rps"] = pt["ok_rps"]
    sc["p50_err_pct"] = 100 * (sc["p50_ms"] - pt["p50_ms"]) / pt["p50_ms"]
    sc["p95_err_pct"] = 100 * (sc["p95_ms"] - pt["p95_ms"]) / pt["p95_ms"]
    sc["ok_rps_err_pct"] = 100 * (sc["ok_rps"] - pt["ok_rps"]) / max(1e-9, pt["ok_rps"])
    sc["util_est"] = pt["rps"] * c["service_ms"] / 1000 / c["workers"]
    sc["achieved_load_pct"] = 100.0 * pt["rps"] / pt["rps_nominal"]
    sc["rej_err_pts"] = sc["rejected_pct"] - pt["err_pct"]
    return r


# ================================================================ E35 multi-region
def _rtt_submit(sim, svc, rtt):
    def sub(req, cb):
        sim.after(rtt, svc.submit, req, lambda r, s: sim.after(rtt, cb, r, s))
    return sub


@experiment("E35", 6, "Multi-region failover: regional outage, spill-over cascades and headroom",
            "Counter-intuitive: naive failover without headroom is WORSE overall than no failover (survivors run at 105% load, queues grow, everything times out); headroom (+40%) or shedding rescues region-1 users while protecting the others. Metrics are taken inside the outage window so results do not depend on run length.",
            "inside the outage window: no_failover → region-1 users ≈0–25% good, others 100%; naive failover → region-1 AND survivors degrade together; headroom/shed → region-1 >85% with survivors >95%.",
            lambda c: [{"name": "no_failover", "m": "none", "w": 10}, {"name": "failover_no_headroom", "m": "fo", "w": 10},
                       {"name": "failover_headroom_+40%", "m": "fo", "w": 14}, {"name": "failover_load_shed", "m": "shed", "w": 10}],
            primary=("win_r1_good_pct", "win_other_good_pct", "win_good_pct", "p99_ms"), plots=("good_rps", "p99_ms"),
            verify=lambda a: [chk("naive failover is worse overall than no failover inside the outage window", g(a, "failover_no_headroom", "win_good_pct") < g(a, "no_failover", "win_good_pct") - 5,
                                  f"{g(a,'failover_no_headroom','win_good_pct'):.0f}% vs {g(a,'no_failover','win_good_pct'):.0f}%"),
                              chk("naive failover hurts surviving regions (>15 pts lower than without failover)", g(a, "failover_no_headroom", "win_other_good_pct") < g(a, "no_failover", "win_other_good_pct") - 15,
                                  f"{g(a,'failover_no_headroom','win_other_good_pct'):.0f}% vs {g(a,'no_failover','win_other_good_pct'):.0f}%"),
                              chk("headroom rescues region-1 users (>85%) and protects others (>95%)", g(a, "failover_headroom_+40%", "win_r1_good_pct") > 85 and g(a, "failover_headroom_+40%", "win_other_good_pct") > 95, ""),
                              chk("load-shedding failover beats no failover inside the window", g(a, "failover_load_shed", "win_good_pct") > g(a, "no_failover", "win_good_pct"), "")])
def e35(v, seed, ctx):
    D, t1, t2 = ctx.d(180, lo=140), 40.0, 110.0
    w = World(seed, D)
    R = []
    for i in range(3):
        R.append(w.service(f"r{i}", main=(i == 0), workers=v["w"], svc=exp_dist(), qcap=60 if v["m"] == "shed" else None,
                           max_wait=0.4 if v["m"] == "shed" else None))
    health = [True, True, True]
    w.sim.at(t1, R[1].crash)
    w.sim.at(t2, R[1].restart)
    w.sim.at(t1 + 8, health.__setitem__, 1, False)          # health-check detection delay 8 s
    w.sim.at(t2 + 5, health.__setitem__, 1, True)
    rr = [0]
    for i in range(3):
        def route(req, cb, i=i):
            if health[i] or v["m"] == "none":
                return R[i].submit(req, cb)
            alts = [j for j in range(3) if j != i and health[j]]
            rr[0] += 1
            j = alts[rr[0] % len(alts)]
            _rtt_submit(w.sim, R[j], 0.04)(req, cb)
        w.open(constant(350), w.client(route, timeout=1.0), ReqFactory(tenants=[(f"r{i}", 1.0)], seed=seed + i))
    w.run()
    t = w.m.tot
    r1 = 100 * t["good@r1"] / max(1.0, t["offt@r1"])
    oth = 100 * (t["good@r0"] + t["good@r2"]) / max(1.0, t["offt@r0"] + t["offt@r2"])
    T1, T2 = t1, t2 + 5                                       # outage + detection/restore lag
    wr1 = w.window_ratio("good@r1", "offt@r1", T1, T2)
    wo = 100 * (w.window_sum("good@r0", T1, T2) + w.window_sum("good@r2", T1, T2)) / max(1.0, w.window_sum("offt@r0", T1, T2) + w.window_sum("offt@r2", T1, T2))
    return w.result(extra={"r1_good_pct": r1, "other_good_pct": oth, "win_r1_good_pct": wr1, "win_other_good_pct": wo},
                    markers=[(t1, "region-1 down"), (t2, "restart")], window=(T1, T2))


# ================================================================ E36 self-healing
@experiment("E36", 6, "Self-healing: random instance crashes with health-check ejection, auto-restart and N+1 redundancy",
            "Availability depends on detection delay, restart time and spare capacity; automation (health checks + restart + retries) beats manual recovery, and one spare replica is what keeps the SLO when an instance is down.",
            "good%: manual < auto-restart without retries < auto+retries+ejection < auto+retries+N+1.",
            lambda c: [{"name": "manual_recovery_60s", "heal": "manual", "n": 4, "retry": False},
                       {"name": "auto_restart_no_retry", "heal": "auto", "n": 4, "retry": False},
                       {"name": "auto_restart+retry+ejection", "heal": "auto", "n": 4, "retry": True},
                       {"name": "auto+retry+ejection+spare(N+1)", "heal": "auto", "n": 5, "retry": True}],
            primary=("good_pct", "ok_pct", "p99_ms"), plots=("good_rps", "p99_ms"),
            verify=lambda a: [chk("automation beats manual recovery", g(a, "auto_restart+retry+ejection", "good_pct") > g(a, "manual_recovery_60s", "good_pct") + 3, ""),
                              chk("retries+ejection beat bare auto-restart", g(a, "auto_restart+retry+ejection", "good_pct") > g(a, "auto_restart_no_retry", "good_pct"), ""),
                              chk("spare replica gives the best good%", g(a, "auto+retry+ejection+spare(N+1)", "good_pct") >= g(a, "auto_restart+retry+ejection", "good_pct"), "")])
def e36(v, seed, ctx):
    D = ctx.d(300, lo=240)
    w = World(seed, D)
    bs = [w.service(f"i{k}", main=(k == 0), workers=10, svc=exp_dist(), qcap=100) for k in range(v["n"])]
    lb = LoadBalancer(w.sim, bs, "rr", health_aware=False)
    sim, frng = w.sim, random.Random(seed * 13 + 1)
    heal_delay, restart = (60.0, 0.0) if v["heal"] == "manual" else (3.0, 8.0)

    def crash(k):
        if bs[k].down:
            return
        bs[k].crash()
        if v["heal"] == "auto":
            sim.after(heal_delay, lb.eject.add, k)           # health check notices
        sim.after(heal_delay + restart, recover, k)
        sim.after(frng.expovariate(1 / 90.0) + 20, crash, k)

    def recover(k):
        bs[k].restart()
        bs[k].speed = 0.5                                   # cold start
        sim.after(5.0, setattr, bs[k], "speed", 1.0)
        lb.eject.discard(k)
    for k in range(v["n"]):
        sim.after(frng.expovariate(1 / 90.0) + 10, crash, k)
    retry = RetryPolicy("expjit", 3, base=0.05) if v["retry"] else None
    w.open(constant(1500), w.client(lb.submit, timeout=0.5, retry=retry))
    w.run()
    return w.result()
