"""Minimal, fast discrete-event simulation kernel (heapq based, stdlib only)."""
import heapq
import random


class Sim:
    """Event loop. Events are (time, seq, fn, args); seq keeps ordering deterministic."""

    __slots__ = ("now", "_q", "_n", "rng", "events", "seed")

    def __init__(self, seed: int = 1):
        self.now = 0.0
        self._q = []
        self._n = 0
        self.events = 0
        self.seed = seed
        self.rng = random.Random(seed)

    def at(self, t, fn, *args):
        heapq.heappush(self._q, (t, self._n, fn, args))
        self._n += 1

    def after(self, dt, fn, *args):
        heapq.heappush(self._q, (self.now + dt, self._n, fn, args))
        self._n += 1

    def run(self, until):
        q = self._q
        pop = heapq.heappop
        while q and q[0][0] <= until:
            t, _, fn, args = pop(q)
            self.now = t
            self.events += 1
            fn(*args)
        self.now = until

    def every(self, period, fn, start=None):
        def tick():
            fn()
            self.after(period, tick)
        self.at(period if start is None else start, tick)
