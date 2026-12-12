"""Experiment registry + Result container."""

REGISTRY = {}


class Result:
    def __init__(self, scalars, series=None, trace=None, markers=None, notes=""):
        self.scalars = scalars
        self.series = series or {}
        self.trace = trace or []
        self.markers = markers or []     # [(t, label)]
        self.notes = notes


class Ctx:
    """Run-scale context: quick (CI smoke) / standard / full."""

    def __init__(self, scale="standard"):
        self.scale = scale
        self.quick = scale == "quick"
        self.dur_factor = {"quick": 0.35, "standard": 1.0, "full": 2.0}.get(scale, 1.0)
        self.default_seeds = {"quick": 2, "standard": 5, "full": 10}.get(scale, 5)

    def d(self, seconds, lo=20):
        return max(lo, int(round(seconds * self.dur_factor)))


def experiment(id, level, title, hypothesis, expected, variants, primary=("p99_ms", "good_rps"),
               plots=("offered_rps", "ok_rps"), verify=None, tags=(), kind="sim"):
    """Decorator: registers run(variant, seed, ctx) -> Result."""
    def deco(fn):
        REGISTRY[id] = dict(id=id, level=level, title=title, hypothesis=hypothesis, expected=expected,
                            variants=variants, primary=list(primary), plots=list(plots), verify=verify,
                            tags=list(tags), kind=kind, fn=fn, doc=(fn.__doc__ or "").strip())
        return fn
    return deco
