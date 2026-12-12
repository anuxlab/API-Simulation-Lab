"""Control policies: token buckets, adaptive concurrency limiting (AIMD), gateways, autoscalers."""
import math


class TokenBucket:
    def __init__(self, rate, burst=None):
        self.rate = rate
        self.burst = burst if burst is not None else max(1.0, rate)
        self.tokens = self.burst
        self.last = 0.0

    def allow(self, now, cost=1.0):
        self.tokens = min(self.burst, self.tokens + (now - self.last) * self.rate)
        self.last = now
        if self.tokens >= cost:
            self.tokens -= cost
            return True
        return False


def token_admit(rate, burst=None, key=None, cost_aware=False):
    """Admission function for Service.admit / gateway. key(req)->bucket key (None = global)."""
    buckets = {}

    def admit(req, svc=None, _t=[None]):
        now = admit.sim.now
        k = key(req) if key else None
        b = buckets.get(k)
        if b is None:
            b = buckets[k] = TokenBucket(rate, burst)
        return b.allow(now, req.cost if cost_aware else 1.0)
    admit.buckets = buckets
    admit.sim = None
    return admit


class AdaptiveConcurrency:
    """AIMD concurrency limiter (Netflix concurrency-limits style).
    limit += 1/limit on fast success; limit *= beta on slow response / error (at most once per `cooldown`)."""

    def __init__(self, sim, init=20, lo=2, hi=1000, lat_thresh=0.1, beta=0.9, cooldown=0.1):
        self.sim, self.limit, self.lo, self.hi = sim, float(init), lo, hi
        self.lat_thresh, self.beta, self.cooldown = lat_thresh, beta, cooldown
        self.inflight = 0
        self._last_dec = -1e9
        self.history = []

    def admit(self, req, svc=None):
        if self.inflight < self.limit:
            self.inflight += 1
            return True
        return False

    def release(self, lat, status):
        self.inflight = max(0, self.inflight - 1)
        now = self.sim.now
        if status == "ok" and lat <= self.lat_thresh:
            self.limit = min(self.hi, self.limit + 1.0 / self.limit)
        elif now - self._last_dec >= self.cooldown:
            self.limit = max(self.lo, self.limit * self.beta)
            self._last_dec = now


def gateway(sim, m, target, admit=None, limiter=None, name="gw"):
    """Return submit(req, cb) that applies admission control before `target`."""
    if admit is not None and hasattr(admit, "sim"):
        admit.sim = sim
    adm = admit or (limiter.admit if limiter else None)

    def submit(req, cb):
        if adm is not None and not adm(req, None):
            m.inc(name + ".rej", sim.now)
            sim.after(0.0, cb, req, "rejected")
            return
        t0 = sim.now

        def done(r, s):
            if limiter:
                limiter.release(sim.now - t0, s)
            cb(r, s)
        target(req, done)
    return submit


class Autoscaler:
    """Scales svc.workers every `interval`. kind: reactive | predictive | static.
    Capacity added/removed takes effect after `delay` (provisioning latency)."""

    def __init__(self, sim, svc, mean_svc, kind="reactive", lo=2, hi=100, interval=5.0, delay=15.0,
                 target_util=0.6, alpha=0.5, beta=0.4):
        self.sim, self.svc, self.mean_svc, self.kind = sim, svc, mean_svc, kind
        self.lo, self.hi, self.interval, self.delay, self.tu = lo, hi, interval, delay, target_util
        self.alpha, self.beta = alpha, beta
        self.level = self.trend = None
        self._last_arr = 0.0
        self.pending = svc.workers
        self.actions = []
        if kind != "static":
            sim.every(interval, self._tick)

    def _arr_total(self):
        return self.svc.m.tot[self.svc.name + ".arr"]

    def _tick(self):
        tot = self._arr_total()
        lam = (tot - self._last_arr) / self.interval
        self._last_arr = tot
        if self.level is None:
            self.level, self.trend = lam, 0.0
        else:   # Holt linear smoothing
            prev = self.level
            self.level = self.alpha * lam + (1 - self.alpha) * (self.level + self.trend)
            self.trend = self.beta * (self.level - prev) + (1 - self.beta) * self.trend
        if self.kind == "predictive":
            horizon = self.delay / self.interval + 1
            lam_hat = max(lam, self.level + horizon * max(0.0, self.trend))
        else:
            lam_hat = lam
        want = int(min(self.hi, max(self.lo, math.ceil(lam_hat * self.mean_svc / self.tu))))
        if want != self.pending:
            # scale-down is conservative: never remove >25% per tick
            if want < self.pending:
                want = max(want, int(self.pending * 0.75))
            self.pending = want
            self.actions.append((self.sim.now, want))
            self.sim.after(self.delay, self.svc.set_workers, want)
