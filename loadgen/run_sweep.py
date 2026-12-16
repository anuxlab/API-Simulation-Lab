#!/usr/bin/env python3
"""Run a rate sweep with one tool (stdlib | k6 | locust) against the mock API and write
data/measurements_<tool>.json in the format consumed by experiment E34 (digital twin)."""
import argparse
import csv
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))


def via_stdlib(a, rps, d):
    import http_load
    return http_load.run(a.url, "/api/work", rps, d)


def via_k6(a, rps, d):
    out = f"/tmp/k6_{rps}.json"
    subprocess.run(["k6", "run", "-q", "-e", f"RPS={int(rps)}", "-e", f"DURATION={int(d)}s", "-e", f"BASE_URL={a.url}", "--summary-export", out,
                    os.path.join(os.path.dirname(__file__), "k6_script.js")], check=False, capture_output=True)
    m = json.load(open(out))["metrics"]
    dur = m["http_req_duration"]
    reqs = m["http_reqs"]["count"]
    fail = m.get("http_req_failed", {}).get("value", m.get("http_req_failed", {}).get("rate", 0))
    return {"tool": "k6", "rps": rps, "duration_s": d, "sent": reqs, "ok_rps": reqs * (1 - fail) / d, "err_pct": 100 * fail,
            "mean_ms": dur["avg"], "p50_ms": dur["med"], "p95_ms": dur["p(95)"], "p99_ms": dur["p(99)"]}


def via_locust(a, rps, d):
    pref = f"/tmp/locust_{rps}"
    users = max(1, int(rps))
    env = dict(os.environ, RPS_PER_USER="1")
    subprocess.run(["locust", "-f", os.path.join(os.path.dirname(__file__), "locustfile.py"), "--headless", "-u", str(users), "-r", str(users),
                    "-t", f"{int(d)}s", "--host", a.url, "--csv", pref, "--only-summary"], check=False, capture_output=True, env=env)
    rows = list(csv.DictReader(open(pref + "_stats.csv")))
    ag = [r for r in rows if r["Name"] == "Aggregated"][0]
    n, f = float(ag["Request Count"]), float(ag["Failure Count"])
    return {"tool": "locust", "rps": rps, "duration_s": d, "sent": n, "ok_rps": (n - f) / d, "err_pct": 100 * f / max(1, n),
            "mean_ms": float(ag["Average Response Time"]), "p50_ms": float(ag["50%"]), "p95_ms": float(ag["95%"]), "p99_ms": float(ag["99%"])}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tool", default="stdlib", choices=["stdlib", "k6", "locust"])
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--rates", default="20,100,200,300,360,400,460,600")
    ap.add_argument("--duration", type=float, default=20)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--service-ms", type=float, default=20)
    ap.add_argument("--max-queue", type=int, default=64)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    fn = {"stdlib": via_stdlib, "k6": via_k6, "locust": via_locust}[a.tool]
    pts = []
    for r in [float(x) for x in a.rates.split(",")]:
        try:
            p = fn(a, r, a.duration)
        except Exception as e:                       # a tool failing must not kill the whole sweep
            print(f"[warn] {a.tool} @ {r} rps failed: {e!r}", flush=True)
            continue
        print(f"{a.tool:7} rps={r:6.0f} ok_rps={p['ok_rps']:7.1f} err={p['err_pct']:5.1f}% p50={p['p50_ms']:7.1f} p95={p['p95_ms']:7.1f} p99={p['p99_ms']:7.1f}", flush=True)
        pts.append({"rps": int(r), **{k: p[k] for k in ("ok_rps", "err_pct", "mean_ms", "p50_ms", "p95_ms", "p99_ms")}})
        time.sleep(1.0)
    overhead = max(0.0, pts[0]["mean_ms"] - a.service_ms) if pts else 0.0
    cfg = {"workers": a.workers, "service_ms": a.service_ms, "max_queue": a.max_queue}
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    arr = {"stdlib": "poisson", "k6": "constant", "locust": "poisson"}[a.tool]     # locustfile.py now draws exponential waits per user
    json.dump({"tool": a.tool, "arrivals": arr, "config": cfg, "overhead_ms": overhead, "points": pts}, open(a.out, "w"), indent=2)
    print(f"wrote {a.out} (calibrated overhead {overhead:.1f} ms)")
