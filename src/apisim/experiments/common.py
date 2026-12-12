"""Shared constants & helpers for experiments."""
WORKERS = 10
SVC_MEAN = 0.020                   # 20 ms mean service time
CAPACITY = WORKERS / SVC_MEAN      # 500 req/s  (all rates are expressed relative to this)
SLO = 0.5                          # 500 ms end-to-end objective


def g(agg, variant, metric, default=float("nan")):
    try:
        return agg[variant][metric][0]
    except KeyError:
        return default


def exp_dist(mean=SVC_MEAN):
    return {"type": "exp", "mean": mean}


def chk(name, cond, detail=""):
    return (name, bool(cond), detail)
