import os, sys, random, threading, time, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "examples"))
import patterns as P


class Clock:
    def __init__(self): self.t = 0.0
    def __call__(self): return self.t


class TestPatterns(unittest.TestCase):
    def test_token_bucket_and_retry_after(self):
        c = Clock(); tb = P.TokenBucket(10, 5, clock=c)
        self.assertEqual(sum(tb.allow() for _ in range(20)), 5)
        self.assertAlmostEqual(tb.retry_after(), 0.1, places=6)
        c.t += 1.0; self.assertEqual(sum(tb.allow() for _ in range(20)), 5)
        c.t += 1.0; self.assertTrue(tb.allow(cost=5)); self.assertFalse(tb.allow(cost=5))   # cost-based metering

    def test_backoff_bounds(self):
        r = random.Random(1)
        self.assertTrue(all(0 <= P.backoff_delay(n, 0.1, 1.0, r) <= min(1.0, 0.1 * 2 ** (n - 1)) for n in range(1, 8) for _ in range(50)))

    def test_budget_limits_retries(self):
        b = P.RetryBudget(0.125, 10, 0)
        for _ in range(48): b.on_request()
        self.assertEqual(sum(b.try_retry() for _ in range(100)), 6)

    def test_retry_respects_budget_and_deadline(self):
        calls = []
        def bad(timeout): calls.append(timeout); raise IOError("x")
        b = P.RetryBudget(0.0, 1, 0)           # zero budget => no retries at all
        with self.assertRaises(IOError):
            P.call_with_retries(bad, max_attempts=5, budget=b, sleep=lambda s: None)
        self.assertEqual(len(calls), 1)
        c = Clock(); d = P.Deadline(1.0, clock=c); n = []
        def slow(timeout): n.append(timeout); c.t += 0.6; raise IOError("y")
        with self.assertRaises(IOError):
            P.call_with_retries(slow, max_attempts=5, deadline=d, sleep=lambda s: None, rng=random.Random(0))
        self.assertLessEqual(len(n), 2); self.assertTrue(all(t <= 1.0 for t in n))

    def test_breaker_cycle(self):
        c = Clock(); b = P.CircuitBreaker(window=10, min_calls=5, threshold=0.5, open_s=2, probes=1, clock=c)
        for _ in range(6): b.allow(); b.record(False)
        self.assertEqual(b.state, "open"); self.assertFalse(b.allow())
        c.t = 2.5; self.assertTrue(b.allow()); self.assertEqual(b.state, "half"); b.record(True); self.assertEqual(b.state, "closed")

    def test_aimd(self):
        c = Clock(); l = P.AdaptiveConcurrencyLimiter(initial=10, latency_target=0.1, clock=c)
        for _ in range(10): self.assertTrue(l.try_acquire())
        self.assertFalse(l.try_acquire())
        for _ in range(10): l.release(0.01)
        self.assertGreater(l.limit, 10)
        before = l.limit; c.t += 1; l.try_acquire(); l.release(0.5); self.assertAlmostEqual(l.limit, before * 0.9)

    def test_single_flight_runs_once(self):
        sf, n = P.SingleFlight(), [0]
        def work(): n[0] += 1; time.sleep(0.1); return 42
        out = []
        ts = [threading.Thread(target=lambda: out.append(sf.do("k", work))) for _ in range(20)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(out, [42] * 20); self.assertEqual(n[0], 1)

    def test_bulkhead_rejects_when_full(self):
        bh = P.Bulkhead(1, 1); gate = threading.Event(); res = []
        t1 = threading.Thread(target=lambda: bh.run(gate.wait)); t1.start(); time.sleep(0.05)
        t2 = threading.Thread(target=lambda: bh.run(lambda: res.append("ok"))); t2.start(); time.sleep(0.05)
        with self.assertRaises(P.Rejected): bh.run(lambda: None)     # worker busy + queue (1) full
        gate.set(); t1.join(); t2.join(); self.assertEqual(res, ["ok"])

    def test_load_shedder(self):
        s = P.LoadShedder(0.8, random.Random(1))
        self.assertEqual(s.drop_probability(0.7), 0.0); self.assertAlmostEqual(s.drop_probability(0.9), 0.5); self.assertEqual(s.drop_probability(1.0), 1.0)
        self.assertTrue(s.admit(1.0, critical=True))

    def test_llm_pacer_spacing(self):
        c = Clock(); slept = []
        def sl(d): slept.append(d); c.t += d
        p = P.LLMPacer(rps=10, tps=20000, margin=1.0, clock=c, sleep=sl)
        p.wait(2000); p.wait(2000); p.wait(8000)       # third call is token-bound: 8000/20000 = 0.4 s spacing for the next
        p.wait(100)
        self.assertAlmostEqual(sum(slept), 0.1 + 0.1 + 0.4, places=6)

    def test_agent_guard(self):
        g = P.AgentGuard(max_steps=50, repeat_limit=4)
        reasons = [g.check("call_tool(x)", 1000) for _ in range(6)]
        self.assertEqual(reasons[3], "repetition_loop")
        g2 = P.AgentGuard(max_steps=3, repeat_limit=100); r = [g2.check(f"a{i}", 1) for i in range(5)]
        self.assertEqual(r[3], "max_steps")
        g3 = P.AgentGuard(max_tokens=2500, repeat_limit=100); self.assertEqual([g3.check(f"a{i}", 1000) for i in range(3)][2], "token_budget")

    def test_dlq(self):
        dlq = []; ok = []
        P.consume(range(10), lambda m: (_ for _ in ()).throw(ValueError("poison")) if m == 3 else ok.append(m), dlq, 3)
        self.assertEqual(len(ok), 9); self.assertEqual(dlq[0]["message"], 3); self.assertEqual(dlq[0]["attempts"], 3)


if __name__ == "__main__":
    unittest.main()
