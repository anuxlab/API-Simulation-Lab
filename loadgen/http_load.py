#!/usr/bin/env python3
"""Open-loop HTTP load generator (stdlib only). Latency is measured from the *intended* arrival time
(avoids coordinated omission). Used as the always-available baseline next to k6 and Locust."""
import argparse
import http.client
import json
import queue
import random
import threading
import time
from urllib.parse import urlparse


def pct(xs, p):
    if not xs:
        return float("nan")
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * len(xs)))]


def run(url, path, rps, duration, threads=256, timeout=5.0, seed=1):
    u = urlparse(url)
    q = queue.Queue()
    res, lock = [], threading.Lock()

    def worker():
        conn = None
        while True:
            t_sched = q.get()
            if t_sched is None:
                return
            try:
                if conn is None:
                    conn = http.client.HTTPConnection(u.hostname, u.port, timeout=timeout)
                conn.request("GET", path)
                r = conn.getresponse()
                r.read()
                code = r.status
            except Exception:
                code = 0
                try:
                    conn.close()
                except Exception:
                    pass
                conn = None
            lat = time.perf_counter() - t_sched
            with lock:
                res.append((code, lat))
    ts = [threading.Thread(target=worker, daemon=True) for _ in range(threads)]
    [t.start() for t in ts]
    rng = random.Random(seed)
    t0 = time.perf_counter()
    t = t0
    n = 0
    while t - t0 < duration:
        t += rng.expovariate(rps)
        d = t - time.perf_counter()
        if d > 0:
            time.sleep(d)
        q.put(t)
        n += 1
    deadline = time.perf_counter() + timeout + 2
    while len(res) < n and time.perf_counter() < deadline:
        time.sleep(0.05)
    [q.put(None) for _ in ts]
    wall = time.perf_counter() - t0
    ok = [l for c, l in res if c == 200]
    codes = {}
    for c, _ in res:
        codes[str(c)] = codes.get(str(c), 0) + 1
    return {"tool": "stdlib", "rps": rps, "duration_s": duration, "sent": n, "completed": len(res), "ok_rps": len(ok) / duration,
            "err_pct": 100 * (1 - len(ok) / max(1, n)), "codes": codes, "mean_ms": 1000 * sum(ok) / max(1, len(ok)),
            "p50_ms": 1000 * pct(ok, .5), "p95_ms": 1000 * pct(ok, .95), "p99_ms": 1000 * pct(ok, .99), "wall_s": wall}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--path", default="/api/work")
    ap.add_argument("--rps", type=float, default=100)
    ap.add_argument("--duration", type=float, default=20)
    ap.add_argument("--out")
    a = ap.parse_args()
    r = run(a.url, a.path, a.rps, a.duration)
    print(json.dumps(r, indent=2))
    if a.out:
        json.dump(r, open(a.out, "w"), indent=2)
