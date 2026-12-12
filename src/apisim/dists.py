"""Service-time / size distributions. All return a callable(rng) -> float (seconds or units)."""
import math


def make_dist(spec):
    if callable(spec):
        return spec
    if isinstance(spec, (int, float)):
        m = float(spec)
        return lambda rng: m
    t = spec.get("type", "const")
    m = float(spec.get("mean", 0.02))
    if t == "const":
        return lambda rng: m
    if t == "exp":
        return lambda rng: rng.expovariate(1.0 / m)
    if t == "uniform":
        w = float(spec.get("width", 0.5))
        return lambda rng: rng.uniform(m * (1 - w), m * (1 + w))
    if t == "normal":
        cv = float(spec.get("cv", 0.3))
        return lambda rng: max(0.1 * m, rng.gauss(m, cv * m))
    if t == "lognormal":
        cv = float(spec.get("cv", 1.0))
        s2 = math.log(1 + cv * cv)
        mu = math.log(m) - s2 / 2
        s = math.sqrt(s2)
        return lambda rng: rng.lognormvariate(mu, s)
    if t == "pareto":
        a = float(spec.get("alpha", 2.2))
        xm = m * (a - 1) / a
        cap = float(spec.get("cap", 200)) * m
        return lambda rng: min(cap, xm / ((1.0 - rng.random()) ** (1.0 / a)))
    if t == "bimodal":
        p = float(spec.get("p_big", 0.05))
        ratio = float(spec.get("ratio", 20))
        small = m / (1 - p + p * ratio)
        big = small * ratio
        return lambda rng: big if rng.random() < p else small
    raise ValueError(f"unknown dist {t}")
