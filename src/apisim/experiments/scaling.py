"""Level 9 — Scaling & economics: user growth, coordination overhead (Universal Scalability Law), cost per good request."""
import math
from ..registry import experiment
from ..kit import World
from ..core import LoadBalancer
from ..workload import constant
from .common import *

ARCH = {  # Universal Scalability Law: C(N) = N / (1 + sigma(N-1) + kappa N(N-1))
    "shared_state": dict(sigma=0.03, kappa=0.0008),     # global locks / strongly consistent shared store: contention + crosstalk
    "sharded": dict(sigma=0.02, kappa=0.00005),         # partitioned state: little crosstalk
    "shared_nothing_cached": dict(sigma=0.01, kappa=0.0),  # stateless + cache: only a serial fraction
}
REPLICA_USD_H = 0.17          # one 10-worker replica (≈ 4 vCPU on-demand class)
EGRESS_USD_GB = 0.09          # internet egress list-price order of magnitude
BASE_RPS = 400                # offered load at growth factor 1


def usl_mult(n, sigma, kappa):
    return 1 + sigma * (n - 1) + kappa * n * (n - 1)


def _verify(a):
    def gp(arch, G, m): return g(a, f"{arch}_x{G}", m)
    return [chk("shared-state hits its ceiling first: degraded at 16× (<90% good) and collapsed at 32× (<10%)", gp("shared_state", 16, "good_pct") < 90 and gp("shared_state", 32, "good_pct") < 10,
                f"{gp('shared_state',16,'good_pct'):.0f}% → {gp('shared_state',32,'good_pct'):.0f}%"),
            chk("sharded holds through 16× (>95%) but also hits a ceiling by 32× (<95%)", gp("sharded", 16, "good_pct") > 95 and gp("sharded", 32, "good_pct") < 95, f"{gp('sharded',16,'good_pct'):.0f}% → {gp('sharded',32,'good_pct'):.0f}%"),
            chk("shared-nothing (serial fraction only) is still healthy at 32× (>95%)", gp("shared_nothing_cached", 32, "good_pct") > 95, f"{gp('shared_nothing_cached',32,'good_pct'):.0f}%"),
            chk("USL efficiency of shared-state falls below 40% at 32× (each replica delivers <40% of nominal capacity)", gp("shared_state", 32, "usl_efficiency_pct") < 40, f"{gp('shared_state',32,'usl_efficiency_pct'):.0f}%"),
            chk("compute per GOOD request at 32×: shared-state ≥ 10× shared-nothing (you pay for replicas that deliver little)", gp("shared_state", 32, "compute_per_M_good_usd") >= 10 * gp("shared_nothing_cached", 32, "compute_per_M_good_usd"),
                f"${gp('shared_state',32,'compute_per_M_good_usd'):.2f} vs ${gp('shared_nothing_cached',32,'compute_per_M_good_usd'):.2f} per M"),
            chk("egress dominates the bill at 20 KB payloads (>5× compute) — shrink the payload before adding servers", gp("sharded", 4, "egress_to_compute_ratio") > 5, f"{gp('sharded',4,'egress_to_compute_ratio'):.0f}×")]


@experiment("E37", 9, "Scaling with user growth: USL coordination overhead and the cost per GOOD request (compute + egress)",
            "Provisioning replicas linearly with users (target ρ=0.7 from NOMINAL capacity) works only if capacity is linear. With coordination overhead the effective capacity per replica falls as the fleet grows (USL), so every architecture has a growth ceiling — shared-state hits it near 16× and collapses at 32× even though the autoscaler did exactly what it was told; sharding moves the ceiling out; shared-nothing moves it beyond the range tested. Cost per *good* request explodes where goodput collapses; at typical payload sizes egress dominates compute.",
            "ceilings ordered shared_state (16×–32×) < sharded (32×) < shared-nothing (>32×); USL efficiency ≈97% → ≈32% for shared-state; compute per good request explodes where goodput collapses; egress/compute ratio ≫ 1 at 20 KB.",
            lambda c: [{"name": f"{a}_x{G}", "arch": a, "G": G} for a in ARCH for G in (1, 2, 4, 8, 16, 32)],
            primary=("good_pct", "usl_efficiency_pct", "replicas", "compute_per_M_good_usd"), plots=("good_rps",), verify=_verify)
def e37(v, seed, ctx):
    """N = ceil(load / (0.7 × 500)) replicas of 10 workers × Exp(20 ms). Service time on every replica is stretched by the USL factor for fleet size N.
    Cost = replica-hours + egress. Payload 20 KB (also reported at 2 KB and 200 KB)."""
    D = ctx.d(25, lo=15)
    G, p = v["G"], ARCH[v["arch"]]
    lam = BASE_RPS * G
    N = math.ceil(lam / (0.7 * CAPACITY))
    mult = usl_mult(N, p["sigma"], p["kappa"])
    w = World(seed, D)
    reps = [w.service(f"r{i}", main=(i == 0), workers=WORKERS, svc={"type": "exp", "mean": SVC_MEAN * mult}, qcap=100) for i in range(N)]
    lb = LoadBalancer(w.sim, reps, "p2c")
    w.open(constant(lam), w.client(lb.submit, timeout=1.0))
    w.run()
    r = w.result()
    good = w.m.tot["good"]
    compute = N * REPLICA_USD_H * D / 3600.0
    egress = {kb: w.m.tot["ok"] * kb * 1024 / 1e9 * EGRESS_USD_GB for kb in (2, 20, 200)}
    r.scalars.update({"replicas": float(N), "usl_service_multiplier": mult,
                      "effective_capacity_rps": N * CAPACITY / mult,
                      "usl_efficiency_pct": 100.0 / mult,                      # C(N)/N : share of nominal capacity each replica really delivers
                      "n_star_peak_replicas": math.sqrt((1 - p["sigma"]) / p["kappa"]) if p["kappa"] else float("inf"),
                      "compute_per_M_good_usd": compute / max(1.0, good) * 1e6,
                      "cost_per_M_good_usd": (compute + egress[20]) / max(1.0, good) * 1e6,
                      "cost_per_M_good_usd_2KB": (compute + egress[2]) / max(1.0, good) * 1e6,
                      "cost_per_M_good_usd_200KB": (compute + egress[200]) / max(1.0, good) * 1e6,
                      "egress_to_compute_ratio": egress[20] / compute})
    return r
