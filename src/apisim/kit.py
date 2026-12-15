"""World kit: wiring helpers + standard measurement used by every experiment."""
import math
from .engine import Sim
from .metrics import Metrics, recovery_time
from .core import Service
from .resilience import Client
from .workload import OpenLoop, ClosedLoop, ReqFactory
from .registry import Result


class World:
    def __init__(self, seed, duration, slo=0.5, drain=0.0, trace=200, per_bin_latency=True, bin_s=1.0):
        self.seed, self.duration, self.slo, self.drain = seed, duration, slo, drain
        self.sim = Sim(seed)
        self.m = Metrics(bin_s=bin_s, per_bin_latency=per_bin_latency, trace_limit=trace, seed=seed)
        self.services = []
        self.main = None

    # ---- wiring ----
    def service(self, name, main=False, **kw):
        s = Service(self.sim, self.m, name, **kw)
        self.services.append(s)
        if main or self.main is None:
            self.main = s
        return s

    def client(self, target, **kw):
        kw.setdefault("slo", self.slo)
        return Client(self.sim, self.m, target, **kw)

    def open(self, profile, client, factory=None, poisson=True):
        factory = factory or ReqFactory(seed=self.seed)
        sim = self.sim
        OpenLoop(sim, profile, lambda: client.call(factory.make(sim.now)), self.duration, poisson, self.seed).start()

    def closed(self, n, think, client, factory=None):
        factory = factory or ReqFactory(seed=self.seed)
        sim = self.sim
        ClosedLoop(sim, n, think, lambda done: client.call(factory.make(sim.now), done), self.duration, self.seed).start()

    # ---- run ----
    def run(self):
        sim = self.sim

        def sampler():
            for s in self.services:
                s.sample()
        sim.every(self.m.bin, sampler)
        sim.run(self.duration + self.drain)
        for s in self.services:
            s._acc()

    # ---- measurement ----
    def nbins(self):
        return int((self.duration + self.drain) / self.m.bin)

    def window_pct(self, name, t1, t2, p):
        vals = []
        for b in range(int(t1 / self.m.bin), int(t2 / self.m.bin)):
            vals += self.m.bl.get(name, {}).get(b, [])
        if not vals:
            return float("nan")
        vals.sort()
        return vals[min(len(vals) - 1, int(p * len(vals)))]

    def window_sum(self, name, t1, t2):
        d = self.m.c.get(name, {})
        return sum(d.get(b, 0.0) for b in range(int(t1 / self.m.bin), int(t2 / self.m.bin)))

    def window_ratio(self, num, den, t1, t2):
        """100·Σnum/Σden over [t1,t2): scale-invariant fault-window metric (num/den are counter names)."""
        d = self.window_sum(den, t1, t2)
        return 100.0 * self.window_sum(num, t1, t2) / d if d else float("nan")

    def result(self, fault_end=None, markers=(), extra=None, extra_series=None, main=None, window=None):
        m, dur = self.m, self.duration
        T = self.duration + self.drain
        nb = self.nbins()
        tot = m.tot
        off = max(1.0, tot["offered"])
        h = m.h["ok"]
        sc = {
            "offered_rps": tot["offered"] / dur,
            "ok_rps": tot["ok"] / dur,
            "good_rps": tot["good"] / dur,
            "ok_pct": 100 * tot["ok"] / off,
            "good_pct": 100 * tot["good"] / off,
            "p50_ms": h.q(0.50) * 1000,
            "p95_ms": h.q(0.95) * 1000,
            "p99_ms": h.q(0.99) * 1000,
            "p999_ms": h.q(0.999) * 1000,
            "mean_ms": h.mean() * 1000,
            "rejected_pct": 100 * tot["fail.rejected"] / off,
            "timeout_pct": 100 * tot["fail.timeout"] / off,
            "error_pct": 100 * (tot["fail.error"] + tot["fail.failed"]) / off,
            "shed_pct": 100 * tot["fail.shed"] / off,
            "breaker_pct": 100 * tot["fail.breaker"] / off,
            "inflight_end_pct": 100 * max(0.0, tot["offered"] - tot["ok"] - tot["failed"]) / off,
            "attempts_per_req": tot["attempts"] / off,
            "retries": tot["retries"],
            "wasted_responses": tot["late_responses"],
            "events": float(self.sim.events),
        }
        mn = main or self.main
        if mn is not None:
            sc["max_queue"] = float(mn.maxq)
            sc["util_pct"] = 100 * mn._area / max(1e-9, mn.workers * T) if mn.workers else 0.0
            sc["worker_seconds"] = mn.worker_seconds()
        series = {
            "offered_rps": m.series("offered", nb),
            "attempts_rps": m.series("attempts", nb),
            "ok_rps": m.series("ok", nb),
            "good_rps": m.series("good", nb),
            "fail_rps": m.series("failed", nb),
            "p50_ms": [x * 1000 for x in m.qseries("ok", nb, 0.50)],
            "p99_ms": [x * 1000 for x in m.qseries("ok", nb, 0.99)],
        }
        if mn is not None:
            series["queue"] = m.gseries("q." + mn.name, nb)
            series["util"] = m.gseries("u." + mn.name, nb)
            series["workers"] = m.gseries("w." + mn.name, nb)
        if extra_series:
            series.update(extra_series)
        if fault_end is not None:
            rec = recovery_time([x / 1000 for x in series["p99_ms"]], fault_end, self.slo, m.bin)
            sc["recovery_s"] = rec
            tail = series["good_rps"][int(fault_end) + 10:]
            sc["post_good_rps"] = sum(tail) / len(tail) if tail else float("nan")
        if window is not None:       # metrics restricted to the fault window => independent of run length / scale
            t1, t2 = window
            sc["win_ok_pct"] = self.window_ratio("ok", "offered", t1, t2)
            sc["win_good_pct"] = self.window_ratio("good", "offered", t1, t2)
            sc["win_p99_ms"] = self.window_pct("ok", t1, t2, 0.99) * 1000
        if extra:
            sc.update(extra)
        return Result(sc, series, trace=list(m.trace), markers=list(markers))


def api_world(seed, duration, **kw):
    """Standard single-API world; returns (world, main service)."""
    w = World(seed, duration, **{k: kw.pop(k) for k in list(kw) if k in ("slo", "drain", "trace", "per_bin_latency", "bin_s")})
    svc = w.service("api", main=True, **kw)
    return w, svc
