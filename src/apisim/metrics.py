"""Metrics: log-bucket histogram (bounded memory), per-bin counters/gauges, CI helpers."""
import math
import random
from collections import defaultdict

_T95 = {1: 12.71, 2: 4.30, 3: 3.18, 4: 2.78, 5: 2.57, 6: 2.45, 7: 2.36, 8: 2.31, 9: 2.26,
        10: 2.23, 12: 2.18, 15: 2.13, 20: 2.09, 30: 2.05}


def t95(df):
    if df < 1:
        return float("nan")
    for k in sorted(_T95):
        if df <= k:
            return _T95[k]
    return 1.96


def mean_ci(xs):
    xs = [x for x in xs if x is not None and not (isinstance(x, float) and math.isnan(x))]
    n = len(xs)
    if n == 0:
        return float("nan"), 0.0
    m = sum(xs) / n
    if n == 1:
        return m, 0.0
    var = sum((x - m) ** 2 for x in xs) / (n - 1)
    return m, t95(n - 1) * math.sqrt(var / n)


def jain(xs):
    xs = [x for x in xs if x is not None]
    if not xs or sum(x * x for x in xs) == 0:
        return 1.0
    return sum(xs) ** 2 / (len(xs) * sum(x * x for x in xs))


class LogHist:
    """~1% relative-error histogram; O(1) record, O(buckets) quantile, constant memory."""
    GAMMA = 1.02
    LG = math.log(GAMMA)
    MIN = 1e-6

    def __init__(self):
        self.c = defaultdict(int)
        self.n = 0
        self.total = 0.0
        self.max = 0.0

    def add(self, v):
        if v < self.MIN:
            v = self.MIN
        self.c[int(math.log(v / self.MIN) / self.LG)] += 1
        self.n += 1
        self.total += v
        if v > self.max:
            self.max = v

    def q(self, p):
        if not self.n:
            return float("nan")
        target = p * self.n
        acc = 0
        for k in sorted(self.c):
            acc += self.c[k]
            if acc >= target:
                return self.MIN * (self.GAMMA ** (k + 0.5))
        return self.max

    def mean(self):
        return self.total / self.n if self.n else float("nan")


class Metrics:
    def __init__(self, bin_s=1.0, per_bin_latency=True, trace_limit=0, seed=0):
        self.bin = bin_s
        self.c = defaultdict(lambda: defaultdict(float))   # name -> bin -> count
        self.g = defaultdict(dict)                          # gauge name -> bin -> value
        self.h = defaultdict(LogHist)                       # name -> histogram
        self.bl = defaultdict(lambda: defaultdict(list))    # name -> bin -> reservoir
        self.bl_n = defaultdict(lambda: defaultdict(int))
        self.per_bin_latency = per_bin_latency
        self.tot = defaultdict(float)
        self.trace = []
        self.trace_limit = trace_limit
        self._rng = random.Random(seed)
        self._trng = random.Random(seed * 2654435761 + 12345)     # independent stream: recording traces must never perturb results

    def inc(self, name, t, n=1):
        self.c[name][int(t / self.bin)] += n
        self.tot[name] += n

    def lat(self, name, t, v):
        self.h[name].add(v)
        if self.per_bin_latency:
            b = int(t / self.bin)
            lst = self.bl[name][b]
            k = self.bl_n[name][b] = self.bl_n[name][b] + 1
            if len(lst) < 400:
                lst.append(v)
            else:
                j = self._rng.randrange(k)
                if j < 400:
                    lst[j] = v

    def gauge(self, name, t, v):
        self.g[name][int(t / self.bin)] = v

    def trace_add(self, entry):
        """Reservoir sampling (Algorithm R): an unbiased sample of requests over the WHOLE run."""
        self._tn = getattr(self, "_tn", 0) + 1
        if len(self.trace) < self.trace_limit:
            self.trace.append(entry)
        else:
            j = self._trng.randrange(self._tn)
            if j < self.trace_limit:
                self.trace[j] = entry

    # --- extraction -----------------------------------------------------
    def series(self, name, nbins, rate=True):
        d = self.c.get(name, {})
        f = (1.0 / self.bin) if rate else 1.0
        return [d.get(i, 0.0) * f for i in range(nbins)]

    def gseries(self, name, nbins):
        d = self.g.get(name, {})
        out, last = [], 0.0
        for i in range(nbins):
            last = d.get(i, last)
            out.append(last)
        return out

    def qseries(self, name, nbins, p):
        out = []
        for i in range(nbins):
            lst = self.bl.get(name, {}).get(i)
            if not lst:
                out.append(float("nan"))
                continue
            s = sorted(lst)
            out.append(s[min(len(s) - 1, int(p * len(s)))])
        return out


def recovery_time(p99_series, t_event_end, slo, bin_s=1.0, consecutive=3):
    """Seconds after t_event_end until p99 <= slo for `consecutive` bins. inf if never (metastable)."""
    start = int(t_event_end / bin_s)
    run = 0
    for i in range(start, len(p99_series)):
        v = p99_series[i]
        if v == v and v <= slo:      # nan-safe
            run += 1
            if run >= consecutive:
                return (i - consecutive + 1) * bin_s - t_event_end
        else:
            run = 0
    return float("inf")
