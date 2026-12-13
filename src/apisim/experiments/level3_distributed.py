"""Level 3 — Distributed architecture: load balancing, heterogeneity, fan-out, shared DB, caching, pools."""
import bisect
from collections import OrderedDict
from ..registry import experiment
from ..kit import World
from ..core import Req, LoadBalancer
from ..metrics import Metrics
from ..resilience import Client
from ..workload import constant
from .common import *


# ---------------------------------------------------------------- E13
@experiment("E13", 3, "Load-balancing algorithms on 4 identical replicas (high service-time variance)",
            "State-aware balancing (least-connections, power-of-two-choices) cuts tail latency vs oblivious round-robin/random because it avoids queueing behind long jobs.",
            "p99: lc ≈ p2c < rr < random at ρ=0.85 with lognormal(cv=2) service times.",
            lambda c: [{"name": p, "p": p} for p in ("random", "rr", "p2c", "lc")],
            primary=("p99_ms", "p50_ms", "good_pct"), plots=("p99_ms",),
            verify=lambda a: [chk("least-connections beats random on p99", g(a, "lc", "p99_ms") < g(a, "random", "p99_ms"), f"{g(a,'lc','p99_ms'):.0f} vs {g(a,'random','p99_ms'):.0f} ms"),
                              chk("p2c within 1.6× of lc (near-optimal with O(1) state)", g(a, "p2c", "p99_ms") < 1.6 * g(a, "lc", "p99_ms"), "")])
def e13(v, seed, ctx):
    D = ctx.d(120)
    w = World(seed, D)
    bs = [w.service(f"b{i}", workers=5, svc={"type": "lognormal", "mean": SVC_MEAN, "cv": 2.0}) for i in range(4)]
    lb = LoadBalancer(w.sim, bs, v["p"])
    w.open(constant(0.85 * 1000), w.client(lb.submit, timeout=1.0))
    w.run()
    return w.result(extra={"lb_imbalance": max(lb.sent) / max(1, min(lb.sent))})


# ---------------------------------------------------------------- E14
@experiment("E14", 3, "Heterogeneous instances (2/4/8/16 workers): capacity-blind vs capacity-aware routing",
            "Capacity-blind round-robin overloads the smallest instance; weighted/least-load/EWMA routing uses the fleet's full capacity.",
            "rr goodput ≪ wrr/lc/ewma at 80% of total capacity.",
            lambda c: [{"name": p, "p": p} for p in ("rr", "wrr", "lc", "ewma")],
            primary=("good_pct", "p99_ms", "timeout_pct"), plots=("good_rps", "p99_ms"),
            verify=lambda a: [chk("capacity-blind rr has ≥2× worse good% loss than wrr", (100 - g(a, "rr", "good_pct")) > 2 * (100 - g(a, "wrr", "good_pct")),
                                  f"rr {g(a,'rr','good_pct'):.0f}% vs wrr {g(a,'wrr','good_pct'):.0f}%"),
                              chk("wrr / lc / ewma all serve >90%", all(g(a, x, "good_pct") > 90 for x in ("wrr", "lc", "ewma")), "")])
def e14(v, seed, ctx):
    D = ctx.d(120)
    sizes = [2, 4, 8, 16]
    w = World(seed, D)
    bs = [w.service(f"b{i}", workers=n, svc=exp_dist()) for i, n in enumerate(sizes)]
    lb = LoadBalancer(w.sim, bs, v["p"], weights=sizes)
    w.open(constant(0.8 * sum(sizes) / SVC_MEAN), w.client(lb.submit, timeout=1.0))
    w.run()
    return w.result()


# ---------------------------------------------------------------- E15
def _fanout(sim, leaf_client, n):
    def h(req, done):
        st = [n, True]

        def one(r, outcome, lat):
            st[0] -= 1
            if outcome != "ok":
                st[1] = False
            if st[0] == 0:
                done("ok" if st[1] else "error")
        for _ in range(n):
            leaf_client.call(Req(0, sim.now, req.cls, req.prio, req.tenant), one)
    return h


@experiment("E15", 3, "Microservice fan-out: tail-latency amplification and hedged requests",
            "A request that waits for N parallel sub-calls inherits the max of N latencies; p99 grows with N even when every leaf is healthy. Hedging the slowest calls recovers most of the loss at small extra load.",
            "p99(N=50) ≫ p99(N=1); hedged N=20 p99 < unhedged N=20 p99.",
            lambda c: [{"name": "n1", "n": 1}, {"name": "n5", "n": 5}, {"name": "n20", "n": 20}, {"name": "n50", "n": 50},
                       {"name": "n20_hedged_30ms", "n": 20, "hedge": 0.03}],
            primary=("p99_ms", "p50_ms", "leaf_calls_per_req"), plots=("p99_ms",),
            verify=lambda a: [chk("p99 grows with fan-out", g(a, "n1", "p99_ms") < g(a, "n5", "p99_ms") < g(a, "n20", "p99_ms") < g(a, "n50", "p99_ms"), ""),
                              chk("hedging cuts p99 at N=20", g(a, "n20_hedged_30ms", "p99_ms") < g(a, "n20", "p99_ms"),
                                  f"{g(a,'n20_hedged_30ms','p99_ms'):.0f} vs {g(a,'n20','p99_ms'):.0f} ms")])
def e15(v, seed, ctx):
    D = ctx.d(60)
    w = World(seed, D, slo=0.5)
    front = w.service("front", main=True, workers=400, svc=0.002)
    leaf = w.service("leaf", workers=100, svc={"type": "lognormal", "mean": 0.010, "cv": 1.5})
    lc = Client(w.sim, Metrics(per_bin_latency=False), leaf.submit, timeout=1.0, hedge_after=v.get("hedge"))
    front.handler = _fanout(w.sim, lc, v["n"])
    w.open(constant(100), w.client(front.submit, timeout=2.0))
    w.run()
    return w.result(extra={"leaf_calls_per_req": w.m.tot["leaf.arr"] / max(1.0, w.m.tot["offered"])})


# ---------------------------------------------------------------- E16
@experiment("E16", 3, "Shared-database bottleneck: scaling app replicas does not scale throughput",
            "When app instances share a fixed-capacity database, throughput rises with replicas only until the DB saturates; beyond that more replicas add queueing, not capacity.",
            "ok_rps plateaus near DB capacity (500 rps) for 4 and 8 replicas; doubling DB capacity lifts the plateau.",
            lambda c: [{"name": "app_x1", "r": 1, "dbw": 10}, {"name": "app_x2", "r": 2, "dbw": 10}, {"name": "app_x4", "r": 4, "dbw": 10},
                       {"name": "app_x8", "r": 8, "dbw": 10}, {"name": "app_x8_db2x", "r": 8, "dbw": 20}],
            primary=("ok_rps", "good_rps", "p99_ms"), plots=("ok_rps", "queue"),
            verify=lambda a: [chk("scaling stops helping: x8 within 15% of x4", abs(g(a, "app_x8", "ok_rps") - g(a, "app_x4", "ok_rps")) < 0.15 * g(a, "app_x4", "ok_rps"), ""),
                              chk("plateau ≈ DB capacity (400–560 rps)", 400 < g(a, "app_x8", "ok_rps") < 560, f"{g(a,'app_x8','ok_rps'):.0f} rps"),
                              chk("bigger DB lifts the ceiling", g(a, "app_x8_db2x", "ok_rps") > 1.25 * g(a, "app_x8", "ok_rps"), "")])
def e16(v, seed, ctx):
    D = ctx.d(120)
    w = World(seed, D)
    db = w.service("db", workers=v["dbw"], svc=exp_dist(), qcap=100)   # bounded connection-pool wait queue
    apps = []
    for i in range(v["r"]):
        a = w.service(f"app{i}", workers=4, svc=0.005, qcap=50, main=(i == 0))
        a.handler = (lambda req, done, a=a: db.submit(Req(0, w.sim.now), lambda r, s: done(s)))
        apps.append(a)
    lb = LoadBalancer(w.sim, apps, "rr")
    w.open(constant(800), w.client(lb.submit, timeout=5.0))
    w.run()
    r = w.result()
    r.series["queue"] = w.m.gseries("q.db", w.nbins())
    return r


# ---------------------------------------------------------------- E17
_ZIPF = {}


def _zipf_cdf(n, s=1.0):
    k = (n, s)
    if k not in _ZIPF:
        acc, cdf = 0.0, []
        for i in range(1, n + 1):
            acc += 1.0 / i ** s
            cdf.append(acc)
        _ZIPF[k] = cdf
    return _ZIPF[k]


@experiment("E17", 3, "Cache simulation: hit ratio, DB offload and latency (Zipf popularity, LRU)",
            "With skewed (Zipf) key popularity a small LRU cache absorbs most traffic, moving the system from DB-bound to cache-bound.",
            "hit ratio rises with cache size (≈0 → ≈85%); DB load falls proportionally; good% jumps once DB load < DB capacity (500 rps).",
            lambda c: [{"name": f"cache_{n}", "size": n} for n in (0, 200, 2000, 8000)],
            primary=("hit_ratio_pct", "db_rps", "good_pct", "p99_ms"), plots=("p99_ms", "queue"),
            verify=lambda a: [chk("hit ratio increases with size", g(a, "cache_200", "hit_ratio_pct") < g(a, "cache_2000", "hit_ratio_pct") < g(a, "cache_8000", "hit_ratio_pct"), ""),
                              chk("no cache → DB overloaded (<70% good)", g(a, "cache_0", "good_pct") < 70, f"{g(a,'cache_0','good_pct'):.0f}%"),
                              chk("2k cache restores SLO (>90% good)", g(a, "cache_2000", "good_pct") > 90, f"{g(a,'cache_2000','good_pct'):.0f}%")])
def e17(v, seed, ctx):
    D = ctx.d(120)
    N = 20000
    cdf = _zipf_cdf(N)
    w = World(seed, D)
    db = w.service("db", workers=10, svc=exp_dist())
    app = w.service("app", main=True, workers=200, svc=0.002)
    cache, st, size, rng = OrderedDict(), [0, 0], v["size"], w.sim.rng

    def handler(req, done):
        k = bisect.bisect_left(cdf, rng.random() * cdf[-1])
        if size and k in cache:
            cache.move_to_end(k)
            st[0] += 1
            return done("ok")
        st[1] += 1

        def back(r, s):
            if s == "ok" and size:
                cache[k] = 1
                if len(cache) > size:
                    cache.popitem(last=False)
            done(s)
        db.submit(Req(0, w.sim.now), back)
    app.handler = handler
    w.open(constant(800), w.client(app.submit, timeout=1.0))
    w.run()
    r = w.result(extra={"hit_ratio_pct": 100 * st[0] / max(1, st[0] + st[1]), "db_rps": w.m.tot["db.arr"] / D})
    r.series["queue"] = w.m.gseries("q.db", w.nbins())
    return r


# ---------------------------------------------------------------- X02
@experiment("X02", 3, "Cache stampede (thundering herd) on a hot key: none vs single-flight vs stale-while-revalidate",
            "When a hot key expires, every concurrent request misses and hits the expensive backend at once; coalescing or serving stale data removes the spike.",
            "DB peak load: none (≈80 identical queries per expiry) ≫ single-flight = SWR (1 query); p99: none ≈ several backend calls queued, single-flight ≈ ONE backend call, SWR ≈ cache latency (the refresh is hidden).",
            lambda c: [{"name": "no_protection", "mode": "none"}, {"name": "single_flight", "mode": "sf"}, {"name": "stale_while_revalidate", "mode": "swr"}],
            primary=("db_peak_rps", "p99_ms", "good_pct"), plots=("p99_ms",),
            verify=lambda a: [chk("single-flight slashes DB peak (≥5×)", g(a, "no_protection", "db_peak_rps") > 5 * g(a, "single_flight", "db_peak_rps"),
                                  f"{g(a,'no_protection','db_peak_rps'):.0f} vs {g(a,'single_flight','db_peak_rps'):.0f} rps"),
                              chk("single-flight bounds p99 to ≈ one backend call; none is worse (≥1.5×)", g(a, "no_protection", "p99_ms") > 1.5 * g(a, "single_flight", "p99_ms"), f"{g(a,'no_protection','p99_ms'):.0f} vs {g(a,'single_flight','p99_ms'):.0f} ms"),
                              chk("SWR hides the refresh entirely (p99 ≤ 25% of single-flight)", g(a, "stale_while_revalidate", "p99_ms") <= 0.25 * g(a, "single_flight", "p99_ms"), f"{g(a,'stale_while_revalidate','p99_ms'):.1f} ms")])
def x02(v, seed, ctx):
    D, TTL = ctx.d(120), 10.0
    w = World(seed, D)
    db = w.service("db", workers=20, svc=0.2)     # expensive query, CONSTANT 200 ms (an exponential backend lets the herd self-limit: min of k calls ≈ 0.2/k s)
    app = w.service("app", main=True, workers=1000, svc=0.001)
    sim = w.sim
    S = {"exp": -1.0, "fly": False, "wait": []}

    def fill(r, s):
        S["fly"] = False
        if s == "ok":
            S["exp"] = sim.now + TTL
        ws, S["wait"] = S["wait"], []
        for d in ws:
            d(s)

    def handler(req, done):
        now, mode = sim.now, v["mode"]
        if now < S["exp"]:
            return done("ok")
        if mode == "none":
            return db.submit(Req(0, now), lambda r, s: (S.__setitem__("exp", sim.now + TTL) if s == "ok" else None, done(s)))
        if mode == "sf":
            S["wait"].append(done)
            if not S["fly"]:
                S["fly"] = True
                db.submit(Req(0, now), fill)
            return
        if S["exp"] > 0:                    # swr: serve stale, refresh once in background
            if not S["fly"]:
                S["fly"] = True
                db.submit(Req(0, now), fill)
            return done("ok")
        S["wait"].append(done)              # cold start: must wait
        if not S["fly"]:
            S["fly"] = True
            db.submit(Req(0, now), fill)
    app.handler = handler
    w.open(constant(400), w.client(app.submit, timeout=1.0))
    w.run()
    peak = max(w.m.series("db.arr", w.nbins()))
    return w.result(extra={"db_peak_rps": peak})


# ---------------------------------------------------------------- E18
@experiment("E18", 3, "Worker-pool sizing with CPU contention (8 cores, I/O-bound handlers)",
            "Throughput rises with pool size while workers wait on I/O, peaks once cores saturate, then falls because of context-switch overhead: bigger pools are not always better.",
            "ok_rps(4) < ok_rps(32…64) and ok_rps(128) < peak.",
            lambda c: [{"name": f"pool_{n}", "n": n} for n in (4, 8, 16, 32, 64, 128)],
            primary=("ok_rps", "p99_ms", "util_pct"), plots=("ok_rps",),
            verify=lambda a: [chk("small pool is under-provisioned", g(a, "pool_4", "ok_rps") < 0.7 * max(g(a, "pool_32", "ok_rps"), g(a, "pool_64", "ok_rps")), ""),
                              chk("oversized pool is worse than the best", g(a, "pool_128", "ok_rps") < 0.97 * max(g(a, "pool_32", "ok_rps"), g(a, "pool_64", "ok_rps")),
                                  f"128: {g(a,'pool_128','ok_rps'):.0f}")])
def e18(v, seed, ctx):
    """service = 15 ms I/O wait + 5 ms CPU; CPU part is stretched by busy/cores and a 1%/extra-thread switching tax."""
    D = ctx.d(120)

    def slow(busy, cores=8):
        k = max(1.0, busy / cores) * (1 + 0.01 * max(0, busy - cores))
        return (0.015 + 0.005 * k) / 0.020
    w = World(seed, D)
    s = w.service("api", main=True, workers=v["n"], svc=exp_dist(), slow=slow, qcap=50)      # bounded queue: isolate pool sizing from the bufferbloat cliff (E09)
    w.open(constant(900), w.client(s.submit, timeout=1.0))
    w.run()
    return w.result()
