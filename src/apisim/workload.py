"""Workload generators: piecewise-constant rate profiles, open-loop & closed-loop drivers."""
import math
import random
from .core import Req
from .dists import make_dist


# ---- profiles: list of (t_start, rate) ; last segment runs to `until` ----
def constant(rate):
    return [(0.0, rate)]


def spike(base, peak, t1, t2):
    return [(0.0, base), (t1, peak), (t2, base)]


def ramp(r0, r1, dur, step=1.0):
    n = max(1, int(dur / step))
    return [(i * step, r0 + (r1 - r0) * i / n) for i in range(n)]


def triangle(lo, hi, dur, step=1.0):
    n = max(2, int(dur / step))
    return [(i * step, lo + (hi - lo) * (1 - abs(2 * i / n - 1))) for i in range(n)]


def sine(mean, amp, period, dur, step=1.0):
    n = max(1, int(dur / step))
    return [(i * step, max(0.0, mean + amp * math.sin(2 * math.pi * i * step / period))) for i in range(n)]


def bursts(low, high, on, off, dur):
    out, t = [], 0.0
    while t < dur:
        out += [(t, low), (t + off, high)]
        t += off + on
    return out


class ReqFactory:
    """Builds requests: class mix (name, prob, prio), tenant mix (name, weight), size distribution."""

    def __init__(self, classes=None, tenants=None, size=None, seed=0):
        self.classes = classes or [("normal", 1.0, 1)]
        self.tenants = tenants or [("t0", 1.0)]
        self.size = make_dist(size) if size else None
        self.rng = random.Random(seed ^ 0x5EED)
        self.n = 0
        self._cp = [c[1] for c in self.classes]
        self._tp = [t[1] for t in self.tenants]

    def make(self, now):
        self.n += 1
        r = self.rng
        c = r.choices(self.classes, self._cp)[0] if len(self.classes) > 1 else self.classes[0]
        t = r.choices(self.tenants, self._tp)[0][0] if len(self.tenants) > 1 else self.tenants[0][0]
        cost = self.size(r) if self.size else 1.0
        return Req(self.n, now, c[0], c[2], t, cost)


class OpenLoop:
    """Poisson (or deterministic) arrivals following a piecewise-constant profile.
    Arrival randomness uses its own RNG stream => common random numbers across policy variants."""

    def __init__(self, sim, profile, fire, until, poisson=True, seed=0):
        self.sim, self.p, self.fire, self.until, self.poisson = sim, profile, fire, until, poisson
        self.rng = random.Random(seed * 7919 + 17)
        self.i = 0

    def start(self):
        self._sched(0.0)

    def _sched(self, t):
        p, n = self.p, len(self.p)
        while True:
            if t >= self.until:
                return
            while self.i + 1 < n and p[self.i + 1][0] <= t:
                self.i += 1
            seg_end = p[self.i + 1][0] if self.i + 1 < n else self.until
            r = p[self.i][1]
            if r <= 0:
                t = seg_end
                if t >= self.until:
                    return
                continue
            gap = self.rng.expovariate(r) if self.poisson else 1.0 / r
            if t + gap < seg_end:
                self.sim.at(t + gap, self._fire)
                return
            t = seg_end

    def _fire(self):
        self.fire()
        self._sched(self.sim.now)


class ClosedLoop:
    """N virtual users: think -> request -> wait for completion -> think ..."""

    def __init__(self, sim, n, think, fire, until, seed=0):
        self.sim, self.n, self.think, self.fire, self.until = sim, n, think, fire, until
        self.rng = random.Random(seed * 104729 + 3)

    def start(self):
        for _ in range(self.n):
            self.sim.at(self.rng.uniform(0, max(self.think, 1e-3)), self._issue)

    def _issue(self):
        if self.sim.now >= self.until:
            return
        self.fire(self._done)

    def _done(self, req, outcome, lat):
        t = self.rng.expovariate(1.0 / self.think) if self.think > 0 else 0.0
        self.sim.after(t, self._issue)


class ClusteredPeriodic:
    """N 'users' each firing once per `period`, with initial phases uniform in [0, window].
    window = period  -> evenly spread (smooth);  window -> 0 -> everybody fires together (batch arrivals).
    Models load generators whose virtual users are started in a burst and then stay phase-locked."""

    def __init__(self, sim, n, fire, until, period=1.0, window=0.25, seed=0):
        self.sim, self.n, self.fire, self.until, self.period = sim, n, fire, until, period
        rng = random.Random(seed * 31 + 7)
        self.phases = [rng.uniform(0, window) for _ in range(n)]

    def start(self):
        for ph in self.phases:
            self.sim.at(ph, self._tick)

    def _tick(self):
        if self.sim.now >= self.until:
            return
        self.fire()
        self.sim.after(self.period, self._tick)
