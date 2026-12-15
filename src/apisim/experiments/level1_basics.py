"""Level 1 — Beginner: request fundamentals, arrival processes, size & latency distributions."""
from ..registry import experiment
from ..kit import World, api_world
from ..workload import constant, ramp, sine, triangle, ReqFactory
from ..queueing import mmc_mean_response
from .common import *


# ---------------------------------------------------------------- E01
@experiment("E01", 1, "Sequential requests (closed loop, 1 client)",
            "A single client issuing back-to-back requests experiences latency equal to service time and "
            "throughput equal to 1/service-time; no queueing occurs.",
            "ok_rps ≈ 1/mean_service (50 rps for 20 ms); p50≈service time; max_queue = 0.",
            lambda c: [{"name": "const_20ms", "dist": "const"}, {"name": "exp_20ms", "dist": "exp"},
                       {"name": "lognormal_20ms", "dist": "lognormal"}],
            primary=("ok_rps", "p50_ms", "p99_ms"), plots=("ok_rps", "p99_ms"),
            verify=lambda a: [chk("throughput ≈ 1/service time (50 rps ±8%) for const", abs(g(a, "const_20ms", "ok_rps") - 50) < 4,
                                  f"{g(a,'const_20ms','ok_rps'):.1f} rps"),
                              chk("no queueing with 1 client", all(g(a, v, "max_queue") == 0 for v in a), "max_queue=0"),
                              chk("heavier-tail dist has larger p99 than const", g(a, "lognormal_20ms", "p99_ms") > g(a, "const_20ms", "p99_ms"), "")])
def e01(v, seed, ctx):
    """Closed loop with N=1 and zero think time; the server has 1 worker."""
    D = ctx.d(60)
    w, s = api_world(seed, D, workers=1, svc={"type": v["dist"], "mean": SVC_MEAN, "cv": 1.5})
    w.closed(1, 0.0, w.client(s.submit))
    w.run()
    return w.result()


# ---------------------------------------------------------------- E02
@experiment("E02", 1, "Concurrent burst: 1,000 requests arrive at t=0",
            "Makespan and tail latency of a simultaneous burst fall ~linearly with worker count until the burst fits "
            "in the pool; the last request waits ≈ N·S/c.",
            "makespan ≈ 1000×20ms/c for small c (20 s, 2 s) but the naive formula UNDER-estimates it increasingly as c grows (straggler effect: c=200 → ≈2× theory, since the last of ~5 random service rounds per worker decides the finish).",
            lambda c: [{"name": f"workers_{n}", "workers": n} for n in (1, 10, 50, 200)],
            primary=("makespan_s", "makespan_theory_s", "straggler_factor", "p99_ms"), plots=("ok_rps", "queue"),
            verify=lambda a: [chk("more workers → shorter makespan", g(a, "workers_1", "makespan_s") > g(a, "workers_10", "makespan_s") > g(a, "workers_50", "makespan_s"), ""),
                              chk("makespan(c=10) within 25% of N·S/c = 2 s", abs(g(a, "workers_10", "makespan_s") - 2.0) < 0.5, f"{g(a,'workers_10','makespan_s'):.2f}s"),
                              chk("straggler effect: naive N·S/c under-estimates makespan by ≥1.5× at c=200", g(a, "workers_200", "straggler_factor") > 1.5, f"{g(a,'workers_200','straggler_factor'):.2f}×")])
def e02(v, seed, ctx):
    D = 40
    w, s = api_world(seed, D, workers=v["workers"], svc=exp_dist(), per_bin_latency=True)
    cl, fac = w.client(s.submit), ReqFactory(seed=seed)
    w.sim.at(0.0, lambda: [cl.call(fac.make(w.sim.now)) for _ in range(1000)])
    w.run()
    r = w.result()
    r.scalars["makespan_s"] = w.m.h["ok"].max     # all arrive at t=0 => max latency = makespan
    r.scalars["makespan_theory_s"] = 1000 * SVC_MEAN / v["workers"]          # naive N·S/c (means only)
    r.scalars["straggler_factor"] = r.scalars["makespan_s"] / r.scalars["makespan_theory_s"]
    return r


# ---------------------------------------------------------------- E03
@experiment("E03", 1, "Fixed-rate traffic sweep vs capacity (ρ = 0.2 … 1.2)",
            "Mean latency follows the M/M/c curve: flat at low utilisation, hockey-stick near ρ→1, unbounded for ρ>1.",
            "Simulated mean latency within ~15% of the Erlang-C prediction for ρ ≤ 0.8; goodput saturates at ~500 rps; "
            "p99 explodes beyond ρ=1.",
            lambda c: [{"name": f"rho_{r:.2f}", "rho": r} for r in (0.2, 0.5, 0.8, 0.9, 0.95, 1.0, 1.2)],
            primary=("p99_ms", "good_rps", "mean_ms"), plots=("p99_ms", "queue"),
            verify=lambda a: [chk("mean latency within 20% of Erlang-C at ρ=0.5", abs(g(a, "rho_0.50", "mean_ms") / g(a, "rho_0.50", "theory_mean_ms") - 1) < 0.2,
                                  f"sim {g(a,'rho_0.50','mean_ms'):.1f} vs theory {g(a,'rho_0.50','theory_mean_ms'):.1f} ms"),
                              chk("p99 grows monotonically with ρ", all(g(a, x, "p99_ms") <= g(a, y, "p99_ms") * 1.05 for x, y in
                                  zip(["rho_0.20", "rho_0.50", "rho_0.80", "rho_0.90", "rho_0.95", "rho_1.00", "rho_1.20"][:-1],
                                      ["rho_0.20", "rho_0.50", "rho_0.80", "rho_0.90", "rho_0.95", "rho_1.00", "rho_1.20"][1:])), ""),
                              chk("goodput collapses (SLO violated) once ρ>1", g(a, "rho_1.20", "good_pct") < 60, f"{g(a,'rho_1.20','good_pct'):.0f}% within SLO")])
def e03(v, seed, ctx):
    D = ctx.d(120)
    lam = v["rho"] * CAPACITY
    w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist())
    w.open(constant(lam), w.client(s.submit))
    w.run()
    th = mmc_mean_response(lam, 1 / SVC_MEAN, WORKERS) * 1000
    return w.result(extra={"theory_mean_ms": th if th != float("inf") else float("nan")})


# ---------------------------------------------------------------- E04
@experiment("E04", 1, "Variable-rate traffic: ramp, sine wave, triangle",
            "Latency tracks instantaneous load with hysteresis: the queue built while ρ>1 drains only after load falls below capacity.",
            "Ramp and triangle profiles produce a queue peak that lags the load peak; a sine wave with mean utilisation 70% still breaks the SLO for a sizeable share of requests because each crest (>500 rps) leaves a backlog that drains slowly (hysteresis).",
            lambda c: [{"name": "ramp_up", "p": "ramp"}, {"name": "sine", "p": "sine"}, {"name": "triangle", "p": "tri"}],
            primary=("p99_ms", "max_queue", "good_pct"), plots=("offered_rps", "queue", "p99_ms"),
            verify=lambda a: [chk("every profile builds a queue", all(g(a, x, "max_queue") > 10 for x in a), ""),
                              chk("hysteresis: sine with only 70% mean utilisation still violates SLO for >10% of requests", g(a, "sine", "good_pct") < 90, f"{g(a,'sine','good_pct'):.0f}% within SLO")])
def e04(v, seed, ctx):
    D = ctx.d(180)
    prof = {"ramp": ramp(50, 800, D), "sine": sine(350, 250, 60, D), "tri": triangle(100, 800, D)}[v["p"]]
    w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist())
    w.open(prof, w.client(s.submit))
    w.run()
    return w.result()


# ---------------------------------------------------------------- E05
@experiment("E05", 1, "Request-size variation and head-of-line blocking",
            "At equal mean service demand, a size mix with rare very large requests inflates tail latency (head-of-line blocking); "
            "shortest-job-first lowers median latency but starves large jobs.",
            "bimodal/pareto p99 ≫ uniform p99 at ρ=0.8; SJF cuts MEAN latency by ~25% (the large jobs wait) but leaves p99 essentially unchanged.",
            lambda c: [{"name": "uniform_fifo", "size": 1.0, "disc": "fifo"},
                       {"name": "bimodal_fifo", "size": {"type": "bimodal", "mean": 1.0, "p_big": 0.05, "ratio": 20}, "disc": "fifo"},
                       {"name": "bimodal_sjf", "size": {"type": "bimodal", "mean": 1.0, "p_big": 0.05, "ratio": 20}, "disc": "sjf"},
                       {"name": "pareto_fifo", "size": {"type": "pareto", "mean": 1.0, "alpha": 1.8}, "disc": "fifo"}],
            primary=("p50_ms", "p99_ms", "mean_ms"), plots=("p99_ms",),
            verify=lambda a: [chk("bimodal p99 > uniform p99", g(a, "bimodal_fifo", "p99_ms") > 1.5 * g(a, "uniform_fifo", "p99_ms"), ""),
                              chk("SJF lowers MEAN latency ≥15% vs FIFO", g(a, "bimodal_sjf", "mean_ms") < 0.85 * g(a, "bimodal_fifo", "mean_ms"), f"{g(a,'bimodal_sjf','mean_ms'):.0f} vs {g(a,'bimodal_fifo','mean_ms'):.0f} ms"),
                              chk("…but SJF does not fix the tail (p99 within ±15% of FIFO)", abs(g(a, "bimodal_sjf", "p99_ms") / g(a, "bimodal_fifo", "p99_ms") - 1) < 0.15, "")])
def e05(v, seed, ctx):
    D = ctx.d(120)
    w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist(), disc=v["disc"])
    w.open(constant(0.8 * CAPACITY), w.client(s.submit), ReqFactory(size=v["size"], seed=seed))
    w.run()
    return w.result()


# ---------------------------------------------------------------- E06
@experiment("E06", 1, "Service-time distributions at identical mean",
            "Same mean service time and utilisation, different variability: p99 latency is dominated by the service-time tail (Pollaczek–Khinchine).",
            "p99: const < uniform < exp < {lognormal cv=2, pareto α=1.8} at ρ=0.8. Pareto's signature is not p99 but its huge seed-to-seed variance (infinite variance ⇒ wide CI) and its extreme p99.9.",
            lambda c: [{"name": n, "d": d} for n, d in [("const", {"type": "const"}), ("uniform", {"type": "uniform"}), ("exp", {"type": "exp"}),
                                                        ("lognormal_cv2", {"type": "lognormal", "cv": 2.0}), ("pareto_a1.8", {"type": "pareto", "alpha": 1.8})]],
            primary=("p50_ms", "p99_ms", "p999_ms", "mean_ms"), plots=("p99_ms",),
            verify=lambda a: [chk("p99 ordering const < exp < lognormal", g(a, "const", "p99_ms") < g(a, "exp", "p99_ms") < g(a, "lognormal_cv2", "p99_ms"), ""),
                              chk("pareto tail worse than exp", g(a, "pareto_a1.8", "p99_ms") > g(a, "exp", "p99_ms"), "")])
def e06(v, seed, ctx):
    D = ctx.d(120)
    spec = dict(v["d"], mean=SVC_MEAN)
    w, s = api_world(seed, D, workers=WORKERS, svc=spec)
    w.open(constant(0.8 * CAPACITY), w.client(s.submit))
    w.run()
    return w.result()


# ---------------------------------------------------------------- X01
@experiment("X01", 1, "Open-loop vs closed-loop load generation under overload",
            "A closed-loop generator self-throttles (coordinated omission) and hides overload; an open-loop generator keeps arriving and exposes it.",
            "At the same nominal demand (750 rps), open-loop shows unbounded queue growth and SLO collapse; closed-loop plateaus at capacity with bounded latency.",
            lambda c: [{"name": "open_750rps", "mode": "open"}, {"name": "closed_750users_think1s", "mode": "closed"}],
            primary=("p99_ms", "good_pct", "max_queue"), plots=("p99_ms", "queue"),
            verify=lambda a: [chk("open-loop p99 ≫ closed-loop p99", g(a, "open_750rps", "p99_ms") > 3 * g(a, "closed_750users_think1s", "p99_ms"), ""),
                              chk("closed-loop queue bounded by #users", g(a, "closed_750users_think1s", "max_queue") <= 750, ""),
                              chk("coordinated omission: throughput looks identical (±2%) although latency differs 100×", abs(g(a, "open_750rps", "ok_rps") / g(a, "closed_750users_think1s", "ok_rps") - 1) < 0.02, "a throughput-only dashboard cannot tell the two apart")])
def x01(v, seed, ctx):
    D = ctx.d(120)
    w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist())
    cl = w.client(s.submit)
    if v["mode"] == "open":
        w.open(constant(750), cl)
    else:
        w.closed(750, 1.0, cl)
    w.run()
    return w.result()


# ---------------------------------------------------------------- X03
@experiment("X03", 1, "Arrival burstiness at EQUAL mean rate: evenly spaced (k6) vs Poisson vs phase-locked users (Locust-like)",
            "With a bounded queue, shedding is driven by the *shape* of arrivals, not only their mean: evenly spaced arrivals never overflow a queue that Poisson arrivals occasionally do, and phase-locked virtual users — N requests landing in a short window every second — overflow it massively, at exactly the same average rate.",
            "at 300 rps on 8 workers × 20 ms (capacity 400) with a 64-slot queue: constant ≈ 0 % shed < Poisson (small) < clustered(window 0.25 s) ≈ 40 %; shedding falls monotonically as the clustering window widens to 1 s (evenly spread).",
            lambda c: [{"name": "constant_evenly_spaced", "a": "constant"}, {"name": "poisson", "a": "poisson"}, {"name": "phase_locked_window_1.0s", "a": "cl", "W": 1.0},
                       {"name": "phase_locked_window_0.5s", "a": "cl", "W": 0.5}, {"name": "phase_locked_window_0.25s", "a": "cl", "W": 0.25},
                       {"name": "phase_locked_window_0.1s", "a": "cl", "W": 0.1}],
            primary=("rejected_pct", "p99_ms", "ok_rps"), plots=("fail_rps",),
            verify=lambda a: [chk("evenly spaced arrivals shed ~nothing (<0.5 %)", g(a, "constant_evenly_spaced", "rejected_pct") < 0.5, f"{g(a,'constant_evenly_spaced','rejected_pct'):.2f}%"),
                              chk("Poisson sheds more than evenly spaced", g(a, "poisson", "rejected_pct") >= g(a, "constant_evenly_spaced", "rejected_pct"), f"{g(a,'poisson','rejected_pct'):.2f}%"),
                              chk("phase-locked (0.25 s window) sheds >25 % at the same mean rate", g(a, "phase_locked_window_0.25s", "rejected_pct") > 25, f"{g(a,'phase_locked_window_0.25s','rejected_pct'):.0f}%"),
                              chk("shedding grows monotonically as the window narrows", g(a, "phase_locked_window_1.0s", "rejected_pct") <= g(a, "phase_locked_window_0.5s", "rejected_pct") <= g(a, "phase_locked_window_0.25s", "rejected_pct") <= g(a, "phase_locked_window_0.1s", "rejected_pct"), "")])
def x03(v, seed, ctx):
    """Server = the real mock API's capacity model (E34): 8 workers, Exp(20 ms), 64-slot queue. Mean offered rate 300 rps in every variant."""
    from ..workload import ClusteredPeriodic
    D = ctx.d(60, lo=30)
    w, s = api_world(seed, D, workers=8, svc=exp_dist(), qcap=64, slo=5.0)
    cl = w.client(s.submit, timeout=5.0)
    if v["a"] == "cl":
        fac = ReqFactory(seed=seed)
        ClusteredPeriodic(w.sim, 300, lambda: cl.call(fac.make(w.sim.now)), D, 1.0, v["W"], seed).start()
    else:
        w.open(constant(300), cl, poisson=(v["a"] == "poisson"))
    w.run()
    return w.result()
