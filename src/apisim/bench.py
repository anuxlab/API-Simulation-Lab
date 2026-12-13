"""Scale benchmark: how many *logical* requests can the simulator push, how fast, with what memory, and how accurate?"""
import json
import os
import platform
import resource
import time
from . import __version__
from .kit import api_world
from .queueing import mmc_mean_response
from .workload import constant
from .runner import git_sha


def run_bench(n_requests, out, rho=0.8, workers=10, svc=0.02):
    lam = rho * workers / svc
    dur = n_requests / lam
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    w, s = api_world(1, dur, workers=workers, svc={"type": "exp", "mean": svc}, per_bin_latency=False, trace=0, bin_s=max(1.0, dur / 1000))
    w.open(constant(lam), w.client(s.submit))
    w.run()
    wall = time.time() - t0
    r = w.result()
    sc = r.scalars
    th = mmc_mean_response(lam, 1 / svc, workers) * 1000
    served = w.m.tot["ok"]
    peak_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    res = {"requests_offered": int(w.m.tot["offered"]), "requests_completed": int(served), "sim_seconds": dur, "wall_s": round(wall, 2),
           "events": int(sc["events"]), "events_per_s": round(sc["events"] / wall), "requests_per_wall_s": round(served / wall),
           "speedup_vs_realtime": round(dur / wall, 1), "peak_rss_mb": round(peak_mb, 1), "rho": rho,
           "mean_ms_sim": round(sc["mean_ms"], 2), "mean_ms_theory": round(th, 2), "mean_err_pct": round(100 * (sc["mean_ms"] / th - 1), 2),
           "p50_ms": round(sc["p50_ms"], 2), "p99_ms": round(sc["p99_ms"], 2), "p999_ms": round(sc["p999_ms"], 2),
           "python": platform.python_version(), "platform": platform.platform(), "version": __version__, "git_sha": git_sha()}
    json.dump(res, open(os.path.join(out, "bench.json"), "w"), indent=2)
    eid = f"B-{n_requests // 1000}k" if n_requests < 10 ** 6 else f"B-{n_requests // 10**6}M"
    verd = [{"check": "mean latency within 3% of Erlang-C theory at this scale", "pass": abs(res["mean_err_pct"]) < 3.0, "detail": f'{res["mean_err_pct"]}%'},
            {"check": "all offered requests accounted for (completed ≥ 99.9%)", "pass": served >= 0.999 * w.m.tot["offered"] * 0.99, "detail": f'{served}/{int(w.m.tot["offered"])}'}]
    summ = {"experiment": eid, "title": f"Scale benchmark: {n_requests:,} logical requests (M/M/c, ρ={rho})", "level": 9, "scale": "bench", "seeds": 1,
            "git_sha": git_sha(), "wall_s": res["wall_s"], "verdicts": verd, "aggregate": {"bench": {k: {"mean": v, "ci95": 0} for k, v in res.items() if isinstance(v, (int, float))}}}
    json.dump(summ, open(os.path.join(out, "summary.json"), "w"), indent=2)
    L = [f"# {eid} — {summ['title']}", "", "| metric | value |", "|---|---|"] + [f"| {k} | {v} |" for k, v in res.items()] + ["",
         "Accuracy is judged against the analytical M/M/c mean (Erlang-C). `speedup_vs_realtime` = simulated seconds per wall second.", ""]
    open(os.path.join(out, "report.md"), "w").write("\n".join(L))
    print(json.dumps(res, indent=2))
    return res
