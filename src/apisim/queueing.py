"""Analytical queueing baselines used to validate the simulator."""
import math


def erlang_c(c, a):
    """P(wait) for M/M/c with offered load a = lambda/mu (requires a < c)."""
    if a >= c:
        return 1.0
    s, term = 0.0, 1.0
    for k in range(c):
        s += term
        term *= a / (k + 1)
    top = term * c / (c - a)
    return top / (s + top)


def mmc_mean_response(lam, mu, c):
    """Mean response time (s) of M/M/c; inf if unstable."""
    a = lam / mu
    if a >= c:
        return float("inf")
    return erlang_c(c, a) / (c * mu - lam) + 1.0 / mu


def mm1_mean_response(lam, mu):
    return float("inf") if lam >= mu else 1.0 / (mu - lam)


def usl_capacity(n, sigma, kappa, lam=1.0):
    """Universal Scalability Law throughput: C(N) = lam·N / (1 + sigma(N-1) + kappa·N(N-1))."""
    return lam * n / (1 + sigma * (n - 1) + kappa * n * (n - 1))


def usl_fit(ns, xs):
    """Least-squares fit of (lam, sigma, kappa) to measured throughput xs at concurrency/replica counts ns (stdlib grid refinement).
    Returns (lam, sigma, kappa, n_star) where n_star = sqrt((1-sigma)/kappa) is the point of peak throughput (inf if kappa = 0)."""
    x1 = xs[0] / ns[0]
    best = (float("inf"), x1, 0.0, 0.0)
    sg, kg = [i * 0.005 for i in range(0, 41)], [0.0] + [10 ** (-6 + i * 0.1) for i in range(0, 41)]
    for it in range(3):                      # coarse → fine
        for s in sg:
            for k in kg:
                for lam in (x1 * f for f in (0.9, 0.95, 1.0, 1.05, 1.1)):
                    err = sum((usl_capacity(n, s, k, lam) - x) ** 2 for n, x in zip(ns, xs))
                    if err < best[0]:
                        best = (err, lam, s, k)
        _, lam0, s0, k0 = best
        sg = [max(0.0, s0 + (i - 10) * 0.0005 / (3 ** it)) for i in range(21)]
        kg = [max(0.0, k0 * (0.7 + i * 0.03)) for i in range(21)] if k0 > 0 else [0.0]
    _, lam, s, k = best
    return lam, s, k, (((1 - s) / k) ** 0.5 if k > 0 else float("inf"))
