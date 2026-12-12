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
