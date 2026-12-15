"""Client-side resilience: timeouts, retries (fixed/exp/jitter), retry budget, circuit breaker, hedging."""
import math
from collections import deque

RETRYABLE = ("timeout", "error", "rejected", "failed", "shed")


class RetryPolicy:
    def __init__(self, kind="none", max_attempts=1, base=0.05, cap=5.0, mult=2.0, retry_on=RETRYABLE):
        self.kind, self.max_attempts, self.base, self.cap, self.mult, self.retry_on = \
            kind, max_attempts, base, cap, mult, retry_on

    def delay(self, n, rng, now=0.0):
        k = self.kind
        if k == "aligned":            # retry exactly at the next 1 s window boundary (naive Retry-After)
            return math.ceil(now) - now + 1e-4
        if k == "aligned_jitter":
            return math.ceil(now) - now + rng.uniform(0, 1.5)
        if k in ("none", "immediate"):
            return 0.0
        if k == "fixed":
            return self.base
        d = min(self.cap, self.base * self.mult ** (n - 1))
        if k == "exp":
            return d
        if k == "expjit":      # "full jitter"
            return rng.uniform(0, d)
        if k == "equaljit":
            return d / 2 + rng.uniform(0, d / 2)
        raise ValueError(k)


class RetryBudget:
    """Allow retries only up to `ratio` of recent original requests (Finagle/SRE style)."""

    def __init__(self, ratio=0.1, max_tokens=50.0, initial=10.0):
        self.ratio, self.max, self.t = ratio, max_tokens, initial

    def on_request(self):
        self.t = min(self.max, self.t + self.ratio)

    def try_retry(self):
        if self.t >= 1.0:
            self.t -= 1.0
            return True
        return False


class Breaker:
    def __init__(self, window=50, min_calls=20, threshold=0.5, open_s=5.0, probes=3):
        self.win = deque(maxlen=window)
        self.min_calls, self.threshold, self.open_s, self.probes = min_calls, threshold, open_s, probes
        self.state, self.until, self.inflight = "closed", 0.0, 0
        self.transitions = []

    def allow(self, now):
        if self.state == "open":
            if now >= self.until:
                self.state, self.inflight = "half", 0
                self.transitions.append((now, "half"))
            else:
                return False
        if self.state == "half":
            if self.inflight >= self.probes:
                return False
            self.inflight += 1
        return True

    def record(self, now, ok):
        if self.state == "half":
            self.inflight = max(0, self.inflight - 1)
            if ok:
                self.state = "closed"
                self.win.clear()
                self.transitions.append((now, "closed"))
            else:
                self.state, self.until = "open", now + self.open_s
                self.transitions.append((now, "open"))
            return
        if self.state == "closed":
            self.win.append(0 if ok else 1)
            if len(self.win) >= self.min_calls and sum(self.win) / len(self.win) >= self.threshold:
                self.state, self.until = "open", now + self.open_s
                self.transitions.append((now, "open"))


class Client:
    """Wraps a `target(req, cb)` with timeout/retry/breaker/hedge and records final outcomes."""

    def __init__(self, sim, m, target, timeout=None, retry=None, budget=None, breaker=None,
                 hedge_after=None, slo=0.5, on_attempt=None):
        self.sim, self.m, self.target = sim, m, target
        self.timeout, self.retry = timeout, retry or RetryPolicy()
        self.budget, self.breaker, self.hedge_after, self.slo = budget, breaker, hedge_after, slo
        self.on_attempt = on_attempt

    def call(self, req, on_final=None, keep_t0=False):
        m, now = self.m, self.sim.now
        if not keep_t0:
            req.t0 = now
        req.attempt = 0
        m.inc("offered", now)
        m.tot["off." + req.cls] += 1
        m.inc("offt@" + req.tenant, now)
        if self.budget:
            self.budget.on_request()
        self._try(req, on_final)

    def _try(self, req, fin):
        sim, m = self.sim, self.m
        now = sim.now
        if self.breaker and not self.breaker.allow(now):
            m.inc("breaker_open", now)
            self._final(req, "breaker", fin)
            return
        req.attempt += 1
        m.inc("attempts", now)
        tok = [False]
        to = self.timeout.get(req.cls) if isinstance(self.timeout, dict) else self.timeout
        if to:
            req.deadline = now + to
            sim.after(to, self._on_timeout, req, tok, fin)
        if self.hedge_after:
            sim.after(self.hedge_after, self._hedge, req, tok, fin)
        self.target(req, lambda r, s: self._on_resp(r, s, tok, fin))

    def _hedge(self, req, tok, fin):
        if tok[0]:
            return
        self.m.inc("hedges", self.sim.now)
        self.target(req, lambda r, s: self._on_resp(r, s, tok, fin))

    def _on_resp(self, req, status, tok, fin):
        if tok[0]:
            # wasted work = a real completion nobody waits for; shed/reject notices are free
            self.m.inc("late_responses" if status in ("ok", "error") else "late_notices", self.sim.now)
            return
        tok[0] = True
        if self.breaker:
            self.breaker.record(self.sim.now, status == "ok")
        if status == "ok":
            self._final(req, "ok", fin)
        else:
            self._retry_or_fail(req, status, fin)

    def _on_timeout(self, req, tok, fin):
        if tok[0]:
            return
        tok[0] = True
        if self.breaker:
            self.breaker.record(self.sim.now, False)
        self._retry_or_fail(req, "timeout", fin)

    def _retry_or_fail(self, req, status, fin):
        r = self.retry
        if status in r.retry_on and req.attempt < r.max_attempts and (self.budget is None or self.budget.try_retry()):
            self.m.inc("retries", self.sim.now)
            self.sim.after(r.delay(req.attempt, self.sim.rng, self.sim.now), self._try, req, fin)
        else:
            if status in r.retry_on and req.attempt < r.max_attempts:
                self.m.inc("budget_denied", self.sim.now)
            self._final(req, status, fin)

    def _final(self, req, outcome, fin):
        m, now = self.m, self.sim.now
        lat = now - req.t0
        if outcome == "ok":
            m.inc("ok", now)
            m.lat("ok", now, lat)
            m.h["ok." + req.cls].add(lat)
            m.inc("ok@" + req.tenant, now)
            if lat <= self.slo:
                m.inc("good", now)
                m.inc("good@" + req.tenant, now)
        else:
            m.inc("fail." + outcome, now)
            m.inc("failed", now)
            m.h["fail"].add(lat)
        m.inc("final@" + req.tenant, now)
        if m.trace_limit:
            m.trace_add({"id": req.id, "t0": round(req.t0, 4), "cls": req.cls, "tenant": req.tenant,
                            "attempts": req.attempt, "outcome": outcome, "latency_ms": round(lat * 1000, 2)})
        if fin:
            fin(req, outcome, lat)
