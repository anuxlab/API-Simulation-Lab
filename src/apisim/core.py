"""Core system components: Req, queues (fifo/lifo/prio/sjf/fair-DRR), Service, LoadBalancer."""
import heapq
from collections import deque
from .dists import make_dist


class Req:
    __slots__ = ("id", "t0", "cls", "prio", "tenant", "cost", "deadline", "attempt", "meta")

    def __init__(self, id, t0, cls="normal", prio=1, tenant="t0", cost=1.0):
        self.id, self.t0, self.cls, self.prio, self.tenant, self.cost = id, t0, cls, prio, tenant, cost
        self.deadline = None
        self.attempt = 0
        self.meta = None


class Queue:
    """Queue disciplines: fifo, lifo, prio (lower prio value first), sjf, fair (DRR per tenant)."""

    def __init__(self, disc="fifo", quantum=1.0, weights=None):
        self.disc = disc
        self.n = 0
        self._seq = 0
        self.d = deque()
        self.h = []
        self.qs, self.active, self.deficit = {}, deque(), {}
        self.quantum, self.weights = quantum, weights or {}

    def __len__(self):
        return self.n

    def push(self, item):
        d = self.disc
        self.n += 1
        if d in ("fifo", "lifo"):
            self.d.append(item)
        elif d == "prio":
            self._seq += 1
            heapq.heappush(self.h, (item[0].prio, self._seq, item))
        elif d == "sjf":
            self._seq += 1
            heapq.heappush(self.h, (item[0].cost, self._seq, item))
        elif d == "edf":      # earliest deadline first (deadline snapshot at enqueue)
            self._seq += 1
            heapq.heappush(self.h, (item[3] if item[3] is not None else 1e18, self._seq, item))
        elif d == "fair":
            t = item[0].tenant
            dq = self.qs.get(t)
            if dq is None:
                dq = self.qs[t] = deque()
                self.deficit[t] = 0.0
            if not dq:
                self.active.append(t)
            dq.append(item)
        else:
            raise ValueError(d)

    def pop(self):
        self.n -= 1
        d = self.disc
        if d == "fifo":
            return self.d.popleft()
        if d == "lifo":
            return self.d.pop()
        if d in ("prio", "sjf", "edf"):
            return heapq.heappop(self.h)[2]
        while True:  # DRR
            t = self.active[0]
            dq = self.qs[t]
            c = dq[0][0].cost
            if self.deficit[t] < c:
                self.deficit[t] += self.quantum * self.weights.get(t, 1.0)
                self.active.rotate(-1)
                continue
            item = dq.popleft()
            self.deficit[t] -= c
            if not dq:
                self.active.popleft()
                self.deficit[t] = 0.0
            return item


class Service:
    """A pool of `workers` with a bounded/unbounded queue.

    handler(req, done): optional downstream call executed *while holding the worker*
    (models thread-pool / connection exhaustion). done(status) releases the worker.
    """

    def __init__(self, sim, m, name, workers=10, svc=0.02, qcap=None, disc="fifo", handler=None,
                 drop_expired=False, max_wait=None, fail_p=0.0, admit=None, quantum=1.0, weights=None, slow=None, fail_fn=None):
        self.sim, self.m, self.name = sim, m, name
        self.workers, self.qcap, self.handler = workers, qcap, handler
        self.dist = make_dist(svc)
        self.q = Queue(disc, quantum, weights)
        self.drop_expired, self.max_wait, self.fail_p, self.admit = drop_expired, max_wait, fail_p, admit
        self.busy = 0
        self.down = False
        self.speed = 1.0
        self.maxq = 0
        self._area, self._last = 0.0, 0.0
        self._ws, self._wst = 0.0, 0.0
        self._area_mark = 0.0
        self.gen = 0      # incremented on crash: in-flight work is lost
        self.fail_fn = fail_fn  # optional per-request failure predicate (e.g. poison messages)
        self.slow = slow  # optional contention hook: slow(busy)->service-time multiplier

    # --- accounting -----------------------------------------------------
    def _acc(self):
        now = self.sim.now
        self._area += self.busy * (now - self._last)
        self._last = now

    def worker_seconds(self):
        return self._ws + self.workers * (self.sim.now - self._wst)

    def set_workers(self, n):
        now = self.sim.now
        self._ws += self.workers * (now - self._wst)
        self._wst = now
        self.workers = max(0, int(n))
        self._pump()

    def sample(self):
        """Called once per metrics bin."""
        self._acc()
        m, now = self.m, self.sim.now
        util = (self._area - self._area_mark) / (max(1, self.workers) * m.bin)
        self._area_mark = self._area
        m.gauge("q." + self.name, now - 1e-9, len(self.q))
        m.gauge("u." + self.name, now - 1e-9, min(1.0, util))
        m.gauge("w." + self.name, now - 1e-9, self.workers)

    # --- request path ---------------------------------------------------
    def submit(self, req, cb):
        sim, m = self.sim, self.m
        now = sim.now
        m.inc(self.name + ".arr", now)
        if self.down:
            m.inc(self.name + ".refused", now)
            sim.after(0.001, cb, req, "failed")
            return
        if self.admit is not None and not self.admit(req, self):
            m.inc(self.name + ".rej", now)
            sim.after(0.0, cb, req, "rejected")
            return
        if self.busy < self.workers:
            self._start(req, cb)
        elif self.qcap is None or len(self.q) < self.qcap:
            self.q.push((req, cb, now, req.deadline, self.gen))
            if len(self.q) > self.maxq:
                self.maxq = len(self.q)
        else:
            m.inc(self.name + ".rej", now)
            sim.after(0.0, cb, req, "rejected")

    def _start(self, req, cb):
        self._acc()
        self.busy += 1
        dur = self.dist(self.sim.rng) * req.cost / self.speed
        if self.slow is not None:
            dur *= self.slow(self.busy)
        self.sim.after(dur, self._local_done, req, cb, self.gen)

    def _local_done(self, req, cb, gen):
        if gen != self.gen:      # crashed mid-flight; worker accounting was reset
            return
        if self.handler is None:
            self._finish(req, cb, "ok", gen)
        else:
            self.handler(req, lambda status: self._finish(req, cb, status, gen))

    def _finish(self, req, cb, status, gen):
        if gen != self.gen:
            return
        self._acc()
        self.busy -= 1
        if status != "ok":
            status = "error"
        elif (self.fail_p and self.sim.rng.random() < self.fail_p) or (self.fail_fn is not None and self.fail_fn(req)):
            status = "error"
        self.m.inc(self.name + (".done" if status == "ok" else ".err"), self.sim.now)
        cb(req, status)
        self._pump()

    def _pump(self):
        m, sim = self.m, self.sim
        while self.busy < self.workers and len(self.q):
            req, cb, tq, dl, gen = self.q.pop()
            now = sim.now
            if gen != self.gen:
                continue
            if (self.max_wait and now - tq > self.max_wait) or (self.drop_expired and dl is not None and now > dl):
                m.inc(self.name + ".shed", now)
                sim.after(0.0, cb, req, "shed")
                continue
            m.h[self.name + ".wait"].add(now - tq)
            self._start(req, cb)

    # --- fault injection ------------------------------------------------
    def crash(self):
        """Hard crash: queue and in-flight work are lost (clients will time out)."""
        self.down = True
        self.gen += 1
        self._acc()
        self.busy = 0
        self.q = Queue(self.q.disc, self.q.quantum, self.q.weights)

    def restart(self):
        self.down = False


class LoadBalancer:
    def __init__(self, sim, backends, policy="rr", weights=None, health_aware=True, ewma_alpha=0.2):
        self.sim, self.b, self.policy = sim, backends, policy
        self.i = 0
        self.health_aware = health_aware
        self.w = weights or [1] * len(backends)
        self._cw = [0.0] * len(backends)
        self.ew = [0.02] * len(backends)
        self.eject = set()
        self.alpha = ewma_alpha
        self.out = [0] * len(backends)
        self.sent = [0] * len(backends)

    def _load(self, k):
        b = self.b[k]
        return b.busy + len(b.q)

    def pick(self, req):
        idx = [k for k, b in enumerate(self.b) if k not in self.eject and not (self.health_aware and b.down)]
        if not idx:
            return None
        p, rng = self.policy, self.sim.rng
        if p == "rr":
            self.i += 1
            return idx[self.i % len(idx)]
        if p == "random":
            return rng.choice(idx)
        if p == "lc":
            return min(idx, key=lambda k: (self._load(k) / self.w[k], rng.random()))
        if p == "p2c":
            if len(idx) == 1:
                return idx[0]
            a, b = rng.sample(idx, 2)
            return a if self._load(a) / self.w[a] <= self._load(b) / self.w[b] else b
        if p == "wrr":   # smooth weighted round-robin
            tot = sum(self.w[k] for k in idx)
            for k in idx:
                self._cw[k] += self.w[k]
            k = max(idx, key=lambda j: self._cw[j])
            self._cw[k] -= tot
            return k
        if p == "ewma":
            return min(idx, key=lambda k: (self.ew[k] * (self._load(k) + 1) / self.w[k], rng.random()))
        if p == "hash":
            return idx[hash(req.tenant) % len(idx)]
        raise ValueError(p)

    def submit(self, req, cb):
        k = self.pick(req)
        if k is None:
            self.sim.after(0.001, cb, req, "failed")
            return
        self.sent[k] += 1
        t0 = self.sim.now
        if self.policy == "ewma":
            def wrapped(r, s, k=k, t0=t0):
                if s == "ok":
                    self.ew[k] += self.alpha * ((self.sim.now - t0) - self.ew[k])
                else:   # penalise failing backends
                    self.ew[k] += self.alpha * (1.0 - self.ew[k])
                cb(r, s)
            self.b[k].submit(req, wrapped)
        else:
            self.b[k].submit(req, cb)
