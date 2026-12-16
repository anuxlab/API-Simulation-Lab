import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from apisim.kit import api_world, World
from apisim.workload import constant, ReqFactory
from apisim.core import Queue, Req
from apisim.resilience import Breaker, RetryPolicy, RetryBudget
from apisim.policies import TokenBucket
from apisim.queueing import mm1_mean_response, mmc_mean_response
from apisim.metrics import LogHist, jain
from apisim.dists import make_dist
import random


class TestValidation(unittest.TestCase):
    def test_mm1_matches_theory(self):
        w, s = api_world(3, 3000, workers=1, svc={"type": "exp", "mean": 0.02}, per_bin_latency=False)
        w.open(constant(40), w.client(s.submit)); w.run()
        sim = w.result().scalars["mean_ms"]
        self.assertAlmostEqual(sim / (mm1_mean_response(40, 50) * 1000), 1.0, delta=0.08)

    def test_mmc_matches_theory(self):
        w, s = api_world(4, 600, workers=10, svc={"type": "exp", "mean": 0.02}, per_bin_latency=False)
        w.open(constant(400), w.client(s.submit)); w.run()
        sim = w.result().scalars["mean_ms"]
        self.assertAlmostEqual(sim / (mmc_mean_response(400, 50, 10) * 1000), 1.0, delta=0.06)

    def test_determinism(self):
        def run():
            w, s = api_world(9, 30, workers=5, svc={"type": "lognormal", "mean": 0.02, "cv": 1.0}, qcap=50)
            w.open(constant(300), w.client(s.submit, timeout=0.5)); w.run()
            return w.result().scalars
        a, b = run(), run()
        self.assertEqual(a["ok_rps"], b["ok_rps"]); self.assertEqual(a["p99_ms"], b["p99_ms"])

    def test_conservation(self):
        w, s = api_world(5, 60, workers=5, svc={"type": "exp", "mean": 0.02}, qcap=20, drain=30)
        w.open(constant(400), w.client(s.submit)); w.run()
        t = w.m.tot
        self.assertEqual(t["offered"], t["ok"] + t["failed"])   # every request ends in exactly one outcome


class TestParts(unittest.TestCase):
    def test_queue_disciplines(self):
        items = [(Req(i, 0, prio=p, cost=c, tenant=t), None, 0, None, 0) for i, (p, c, t) in enumerate([(2, 5, "a"), (0, 9, "a"), (1, 1, "b")])]
        for disc, first in [("fifo", 0), ("lifo", 2), ("prio", 1), ("sjf", 2)]:
            q = Queue(disc); [q.push(i) for i in items]
            self.assertEqual(q.pop()[0].id, first, disc)

    def test_fair_queue_alternates_tenants(self):
        q = Queue("fair")
        for i in range(6): q.push((Req(i, 0, tenant="a"), None, 0, None, 0))
        for i in range(6, 9): q.push((Req(i, 0, tenant="b"), None, 0, None, 0))
        order = [q.pop()[0].tenant for _ in range(6)]
        self.assertEqual(order.count("b"), 3)

    def test_token_bucket(self):
        tb = TokenBucket(10, 5)
        self.assertEqual(sum(tb.allow(0.0) for _ in range(20)), 5)
        self.assertEqual(sum(tb.allow(1.0) for _ in range(20)), 5)

    def test_breaker_cycle(self):
        b = Breaker(window=10, min_calls=5, threshold=0.5, open_s=2, probes=1)
        for _ in range(6): b.allow(0); b.record(0, False)
        self.assertEqual(b.state, "open"); self.assertFalse(b.allow(1))
        self.assertTrue(b.allow(2.5)); self.assertEqual(b.state, "half")
        b.record(2.5, True); self.assertEqual(b.state, "closed")

    def test_retry_delays(self):
        r = random.Random(1)
        p = RetryPolicy("exp", 5, base=0.1, cap=1.0)
        self.assertEqual([p.delay(n, r) for n in (1, 2, 3, 4, 5)], [0.1, 0.2, 0.4, 0.8, 1.0])
        pj = RetryPolicy("expjit", 5, base=0.1, cap=1.0)
        self.assertTrue(all(0 <= pj.delay(3, r) <= 0.4 for _ in range(100)))

    def test_budget(self):
        b = RetryBudget(0.125, 10, 0)      # 0.125 is exact in binary floating point
        for _ in range(48): b.on_request()
        self.assertEqual(sum(b.try_retry() for _ in range(100)), 6)

    def test_loghist_accuracy(self):
        h, r = LogHist(), random.Random(1)
        xs = [r.expovariate(50) for _ in range(50000)]
        [h.add(x) for x in xs]; xs.sort()
        self.assertAlmostEqual(h.q(0.99) / xs[int(.99 * len(xs))], 1.0, delta=0.03)

    def test_dist_means(self):
        r = random.Random(2)
        for spec in [{"type": t, "mean": 0.02} for t in ("const", "exp", "uniform", "lognormal", "bimodal")]:
            f = make_dist(spec); m = sum(f(r) for _ in range(100000)) / 100000
            self.assertAlmostEqual(m / 0.02, 1.0, delta=0.06, msg=str(spec))

    def test_jain(self):
        self.assertAlmostEqual(jain([1, 1, 1, 1]), 1.0); self.assertAlmostEqual(jain([1, 0, 0, 0]), 0.25)


class TestRegistry(unittest.TestCase):
    def test_all_experiments_smoke(self):
        from apisim.experiments import load
        from apisim.registry import REGISTRY, Ctx
        load()
        ctx = Ctx("quick")
        self.assertGreater(len(REGISTRY), 5)
        for eid, spec in REGISTRY.items():
            v = spec["variants"](ctx)[0]
            res = spec["fn"](v, 1, ctx)
            self.assertTrue(res.scalars, eid)



class TestUSL(unittest.TestCase):
    def test_fit_recovers_parameters(self):
        from apisim.queueing import usl_capacity, usl_fit
        ns = [1, 2, 4, 8, 12, 16, 24, 32, 48]
        xs = [usl_capacity(n, 0.03, 0.0008, 500) for n in ns]
        lam, s, k, nstar = usl_fit(ns, xs)
        self.assertAlmostEqual(lam / 500, 1.0, delta=0.05); self.assertAlmostEqual(s, 0.03, delta=0.01)
        self.assertAlmostEqual(k, 0.0008, delta=0.0003); self.assertAlmostEqual(nstar / 34.8, 1.0, delta=0.2)



class TestLoggingIndependence(unittest.TestCase):
    def test_results_do_not_depend_on_trace_limit(self):
        def run(trace):
            w, s = api_world(7, 80, workers=5, svc={"type": "exp", "mean": 0.02}, qcap=30, trace=trace)
            w.open(constant(400), w.client(s.submit, timeout=0.5)); w.run()
            r = w.result(); return {k: r.scalars[k] for k in ("ok_rps", "p99_ms", "rejected_pct", "timeout_pct")}, r.series["p99_ms"]
        a, sa = run(0); b, sb = run(500)
        self.assertEqual(a, b); self.assertEqual(sa, sb)       # bit-identical regardless of trace sampling


if __name__ == "__main__":
    unittest.main()
