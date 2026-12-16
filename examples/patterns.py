"""Reference implementations of the overload-protection patterns studied in API Simulation Lab.
Stdlib only, thread-safe where it matters, clock/sleep/rng injectable so every pattern is unit-testable.
Each pattern names the experiment(s) that demonstrate its effect."""
import random
import threading
import time
from collections import deque


# ------------------------------------------------------------------ 1. Token bucket (E11, E25, S01, S06)
class TokenBucket:
    """Rate limiter with burst. `cost` lets you meter *work* (tokens, bytes, query complexity), not just requests (S02)."""

    def __init__(self, rate, burst=None, clock=time.monotonic):
        self.rate, self.burst, self.clock = rate, burst if burst is not None else max(1.0, rate), clock
        self.tokens, self.t, self.lock = self.burst, clock(), threading.Lock()

    def allow(self, cost=1.0):
        with self.lock:
            now = self.clock()
            self.tokens = min(self.burst, self.tokens + (now - self.t) * self.rate)
            self.t = now
            if self.tokens >= cost:
                self.tokens -= cost
                return True
            return False

    def retry_after(self, cost=1.0):
        """Seconds until `cost` tokens are available — put this in a Retry-After header (and add jitter client-side, S06)."""
        with self.lock:
            return max(0.0, (cost - self.tokens) / self.rate)


# ------------------------------------------------------------------ 2. Backoff + full jitter + retry budget (E19–E23, A01, A05)
def backoff_delay(attempt, base=0.1, cap=10.0, rng=random):
    """Full jitter: uniform(0, min(cap, base·2^(attempt-1))). Spreads retries so they do not arrive as a herd."""
    return rng.uniform(0.0, min(cap, base * 2 ** (attempt - 1)))


class RetryBudget:
    """Allow retries only up to `ratio` of recent first attempts (≈10 % in the experiments)."""

    def __init__(self, ratio=0.1, max_tokens=100.0, initial=10.0):
        self.ratio, self.max, self.tokens, self.lock = ratio, max_tokens, initial, threading.Lock()

    def on_request(self):
        with self.lock:
            self.tokens = min(self.max, self.tokens + self.ratio)

    def try_retry(self):
        with self.lock:
            if self.tokens >= 1.0:
                self.tokens -= 1.0
                return True
            return False


class Deadline:
    """Propagate ONE absolute deadline down the call chain; every hop uses `remaining()` as its timeout (E20)."""

    def __init__(self, seconds, clock=time.monotonic):
        self.clock, self.t_end = clock, clock() + seconds

    def remaining(self):
        return max(0.0, self.t_end - self.clock())

    def expired(self):
        return self.remaining() <= 0.0


def call_with_retries(fn, *, max_attempts=3, base=0.1, cap=5.0, budget=None, breaker=None, deadline=None,
                      retryable=lambda e: True, sleep=time.sleep, rng=random):
    """fn(timeout) is called with the remaining deadline. Retries only if: attempts left, budget allows,
    breaker allows, deadline not exceeded. Raises the last error otherwise."""
    if budget:
        budget.on_request()
    last = None
    for attempt in range(1, max_attempts + 1):
        if breaker and not breaker.allow():
            raise BreakerOpen("circuit open")
        if deadline and deadline.expired():
            break
        try:
            res = fn(deadline.remaining() if deadline else None)
            if breaker:
                breaker.record(True)
            return res
        except Exception as e:                       # noqa: BLE001 — policy decides
            last = e
            if breaker:
                breaker.record(False)
            if attempt == max_attempts or not retryable(e) or (budget and not budget.try_retry()):
                break
            d = backoff_delay(attempt, base, cap, rng)
            if deadline and d >= deadline.remaining():
                break
            sleep(d)
    raise last if last else TimeoutError("deadline exceeded")


# ------------------------------------------------------------------ 3. Circuit breaker (E21, E22, E23)
class BreakerOpen(Exception):
    pass


class CircuitBreaker:
    """closed → open (error ratio ≥ threshold over ≥ min_calls) → half-open after open_s → closed on success."""

    def __init__(self, window=50, min_calls=20, threshold=0.5, open_s=5.0, probes=3, clock=time.monotonic):
        self.win, self.min_calls, self.threshold, self.open_s, self.probes, self.clock = deque(maxlen=window), min_calls, threshold, open_s, probes, clock
        self.state, self.until, self.inflight, self.lock = "closed", 0.0, 0, threading.Lock()

    def allow(self):
        with self.lock:
            if self.state == "open":
                if self.clock() < self.until:
                    return False
                self.state, self.inflight = "half", 0
            if self.state == "half":
                if self.inflight >= self.probes:
                    return False
                self.inflight += 1
            return True

    def record(self, ok):
        with self.lock:
            if self.state == "half":
                self.inflight = max(0, self.inflight - 1)
                if ok:
                    self.state = "closed"
                    self.win.clear()
                else:
                    self.state, self.until = "open", self.clock() + self.open_s
                return
            self.win.append(0 if ok else 1)
            if len(self.win) >= self.min_calls and sum(self.win) / len(self.win) >= self.threshold:
                self.state, self.until = "open", self.clock() + self.open_s


# ------------------------------------------------------------------ 4. Adaptive concurrency limit — AIMD (E25)
class AdaptiveConcurrencyLimiter:
    """Limit in-flight requests; grow slowly while latency is good, shrink multiplicatively when it is not."""

    def __init__(self, initial=20, lo=2, hi=1000, latency_target=0.1, beta=0.9, cooldown=0.1, clock=time.monotonic):
        self.limit, self.lo, self.hi, self.target, self.beta, self.cooldown, self.clock = float(initial), lo, hi, latency_target, beta, cooldown, clock
        self.inflight, self.last_cut, self.lock = 0, -1e9, threading.Lock()

    def try_acquire(self):
        with self.lock:
            if self.inflight < self.limit:
                self.inflight += 1
                return True
            return False

    def release(self, latency, ok=True):
        with self.lock:
            self.inflight = max(0, self.inflight - 1)
            if ok and latency <= self.target:
                self.limit = min(self.hi, self.limit + 1.0 / self.limit)
            elif self.clock() - self.last_cut >= self.cooldown:
                self.limit, self.last_cut = max(self.lo, self.limit * self.beta), self.clock()


# ------------------------------------------------------------------ 5. Single-flight (cache stampede) (X02)
class SingleFlight:
    """Concurrent callers for the same key share ONE execution of fn."""

    def __init__(self):
        self.lock, self.calls = threading.Lock(), {}

    def do(self, key, fn):
        with self.lock:
            c = self.calls.get(key)
            leader = c is None
            if leader:
                c = self.calls[key] = {"ev": threading.Event(), "res": None, "err": None}
        if not leader:
            c["ev"].wait()
            if c["err"]:
                raise c["err"]
            return c["res"]
        try:
            c["res"] = fn()
        except Exception as e:                        # noqa: BLE001
            c["err"] = e
            raise
        finally:
            with self.lock:
                self.calls.pop(key, None)
            c["ev"].set()
        return c["res"]


# ------------------------------------------------------------------ 6. Bulkhead + bounded queue (E09, E16, E23)
class Bulkhead:
    """At most `workers` run, at most `queue` wait (bounded!), everyone else is rejected immediately (503)."""

    def __init__(self, workers, queue):
        self.sem, self.queue, self.waiting, self.lock = threading.Semaphore(workers), queue, 0, threading.Lock()

    def run(self, fn, timeout=None):
        with self.lock:
            if self.waiting >= self.queue:
                raise Rejected("queue full")
            self.waiting += 1
        got = self.sem.acquire(timeout=timeout)
        with self.lock:
            self.waiting -= 1
        if not got:
            raise Rejected("queue wait exceeded timeout")
        try:
            return fn()
        finally:
            self.sem.release()


class Rejected(Exception):
    pass


# ------------------------------------------------------------------ 7. Utilisation-based load shedder (Stripe-style) (E11, E27)
class LoadShedder:
    """Drop probability rises linearly from 0 at `start` utilisation to 1 at 1.0; critical traffic is never shed here."""

    def __init__(self, start=0.8, rng=random):
        self.start, self.rng = start, rng

    def drop_probability(self, utilisation):
        return 0.0 if utilisation < self.start else min(1.0, (utilisation - self.start) / (1.0 - self.start))

    def admit(self, utilisation, critical=False):
        return critical or self.rng.random() >= self.drop_probability(utilisation)


# ------------------------------------------------------------------ 8. LLM pacer: RPM + TPM aware (A01)
class LLMPacer:
    """Space calls so BOTH requests/s and tokens/s stay under provider limits (delay, don't hammer 429s)."""

    def __init__(self, rps, tps, margin=0.9, clock=time.monotonic, sleep=time.sleep):
        self.rps, self.tps, self.clock, self.sleep, self.next, self.lock = rps * margin, tps * margin, clock, sleep, 0.0, threading.Lock()

    def wait(self, est_tokens):
        with self.lock:
            now = self.clock()
            start = max(now, self.next)
            self.next = start + max(1.0 / self.rps, est_tokens / self.tps)
        if start > now:
            self.sleep(start - now)


# ------------------------------------------------------------------ 9. Agent guard: steps, tokens, wall-clock, repetition (A02)
class AgentGuard:
    """Stop runaway agents. Repetition detection is the *semantic* guard: it removes ≈90 % of waste without cutting legit long tasks."""

    def __init__(self, max_steps=200, max_tokens=400_000, max_seconds=900, repeat_limit=8, clock=time.monotonic):
        self.max_steps, self.max_tokens, self.max_seconds, self.repeat_limit, self.clock = max_steps, max_tokens, max_seconds, repeat_limit, clock
        self.steps, self.tokens, self.t0, self.recent = 0, 0, clock(), deque(maxlen=repeat_limit)

    def check(self, action_signature, tokens_used):
        """Call once per agent step. Returns None to continue, or a reason string to stop."""
        self.steps += 1
        self.tokens += tokens_used
        self.recent.append(action_signature)
        if self.steps > self.max_steps:
            return "max_steps"
        if self.tokens > self.max_tokens:
            return "token_budget"
        if self.clock() - self.t0 > self.max_seconds:
            return "wall_clock"
        if len(self.recent) == self.repeat_limit and len(set(self.recent)) == 1:
            return "repetition_loop"
        return None


# ------------------------------------------------------------------ 10. Dead-letter consumer (A04)
def consume(messages, handle, dlq, max_attempts=3):
    """Process messages; after `max_attempts` failures park the message in a DLQ instead of blocking the partition."""
    for m in messages:
        for attempt in range(1, max_attempts + 1):
            try:
                handle(m)
                break
            except Exception as e:                    # noqa: BLE001
                if attempt == max_attempts:
                    dlq.append({"message": m, "error": repr(e), "attempts": attempt})
