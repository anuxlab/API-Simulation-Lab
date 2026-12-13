"""Experiment runner: executes variants x seeds, aggregates (mean + 95% CI), writes
config/summary/raw CSV/time-series/trace/log/plots/report for every experiment."""
import csv
import gzip
import json
import logging
import os
import platform
import subprocess
import sys
import time
from . import __version__
from .metrics import mean_ci
from .registry import REGISTRY, Ctx
from . import plots

LOG = logging.getLogger("apisim")


def git_sha():
    sha = os.environ.get("GITHUB_SHA")
    if sha:
        return sha[:12]
    try:
        return subprocess.check_output(["git", "rev-parse", "--short=12", "HEAD"], stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return "unknown"


def _clean(v):
    if isinstance(v, float) and (v != v):
        return None
    if isinstance(v, float) and v in (float("inf"), float("-inf")):
        return "inf" if v > 0 else "-inf"
    return v


def fmt(v, nd=1):
    if v is None or (isinstance(v, float) and v != v):
        return "n/a"
    if v == float("inf"):
        return "∞ (never)"
    if abs(v) >= 1e6:
        return f"{v/1e6:.2f}M"
    if abs(v) >= 1e4:
        return f"{v/1e3:.1f}k"
    return f"{v:.{nd}f}"


def run_experiment(eid, outdir, seeds=None, scale="standard", variant_filter=None):
    spec = REGISTRY[eid]
    ctx = Ctx(scale)
    seeds = seeds or ctx.default_seeds
    d = os.path.join(outdir, eid)
    os.makedirs(d, exist_ok=True)
    fh = logging.FileHandler(os.path.join(d, "run.log"), mode="w")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    LOG.addHandler(fh)
    LOG.info("START %s | %s | scale=%s seeds=%d sha=%s", eid, spec["title"], scale, seeds, git_sha())
    t_start = time.time()
    variants = spec["variants"](ctx)
    if variant_filter:
        variants = [v for v in variants if v["name"] in variant_filter]
    raw, agg, first = [], {}, {}
    traces = []
    for v in variants:
        per_seed = []
        for s in range(1, seeds + 1):
            t0 = time.time()
            res = spec["fn"](v, s, ctx)
            wall = time.time() - t0
            per_seed.append(res.scalars)
            raw.append({"variant": v["name"], "seed": s, "wall_s": round(wall, 3),
                        **{k: _clean(x) for k, x in res.scalars.items()}})
            if s == 1:
                first[v["name"]] = res
                for tr in res.trace[:150]:
                    traces.append({"variant": v["name"], **tr})
            LOG.info("variant=%s seed=%d wall=%.2fs %s", v["name"], s, wall,
                     " ".join(f"{k}={fmt(res.scalars.get(k))}" for k in spec["primary"] if k in res.scalars))
        keys = sorted({k for ps in per_seed for k in ps})
        agg[v["name"]] = {}
        for k in keys:
            vals = [ps.get(k) for ps in per_seed if ps.get(k) is not None]
            fin = [x for x in vals if x != float("inf")]
            if len(fin) < len(vals):          # some seeds never recovered etc.
                agg[v["name"]][k] = (float("inf"), float(len(vals) - len(fin)))
            else:
                agg[v["name"]][k] = mean_ci(fin)
    verdicts = []
    if spec["verify"]:
        try:
            verdicts = spec["verify"](agg)
        except Exception as e:      # a broken check must not hide results
            verdicts = [("verify() crashed: %r" % e, False, "")]
    for name, ok, detail in verdicts:
        LOG.info("VERDICT %s %s %s", "PASS" if ok else "FAIL", name, detail)

    # ---- files ----
    cfg = {"experiment": eid, "title": spec["title"], "level": spec["level"], "scale": scale, "seeds": seeds,
           "variants": variants, "version": __version__, "git_sha": git_sha(), "python": platform.python_version(),
           "platform": platform.platform(), "hypothesis": spec["hypothesis"], "expected": spec["expected"]}
    json.dump(cfg, open(os.path.join(d, "config.json"), "w"), indent=2, default=str)
    with open(os.path.join(d, "raw_per_seed.csv"), "w", newline="") as f:
        if raw:
            cols = list(raw[0].keys())
            for r in raw:
                for k in r:
                    if k not in cols:
                        cols.append(k)
            wr = csv.DictWriter(f, fieldnames=cols)
            wr.writeheader()
            wr.writerows(raw)
    with open(os.path.join(d, "summary.csv"), "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["variant", "metric", "mean", "ci95"])
        for vn, a in agg.items():
            for k, (mu, ci) in a.items():
                wr.writerow([vn, k, _clean(mu), _clean(ci)])
    with gzip.open(os.path.join(d, "timeseries_seed1.csv.gz"), "wt", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["variant", "series", "t", "value"])
        for vn, res in first.items():
            for sn, ys in res.series.items():
                for i, y in enumerate(ys):
                    wr.writerow([vn, sn, i, _clean(round(y, 4)) if isinstance(y, float) else y])
    with gzip.open(os.path.join(d, "trace_sample.jsonl.gz"), "wt") as f:
        for tr in sorted(traces, key=lambda r: (r["variant"], r["t0"])):
            f.write(json.dumps(tr) + "\n")
    summary = {"experiment": eid, "title": spec["title"], "level": spec["level"], "scale": scale, "seeds": seeds,
               "git_sha": git_sha(), "wall_s": round(time.time() - t_start, 2),
               "verdicts": [{"check": n, "pass": bool(o), "detail": dd} for n, o, dd in verdicts],
               "aggregate": {vn: {k: {"mean": _clean(mu), "ci95": _clean(ci)} for k, (mu, ci) in a.items()}
                             for vn, a in agg.items()}}
    json.dump(summary, open(os.path.join(d, "summary.json"), "w"), indent=2)

    # ---- plots ----
    png = []
    for sname in spec["plots"]:
        ser = {vn: res.series[sname] for vn, res in first.items() if sname in res.series}
        if ser:
            mk = next(iter(first.values())).markers
            fn = f"ts_{sname}.svg"
            plots.line_chart(ser, os.path.join(d, fn), title=f"{eid} · {sname} (seed 1)", ylabel=sname, markers=mk,
                             logy=sname.endswith("_ms") and sname != "mean_ms")
            png.append((sname, fn))
    bars = []
    for pm in spec["primary"]:
        labels = [vn for vn in agg if pm in agg[vn]]
        if labels:
            vals = [agg[vn][pm][0] for vn in labels]
            errs = [agg[vn][pm][1] if agg[vn][pm][1] != float("inf") else 0 for vn in labels]
            fn = f"bar_{pm}.svg"
            plots.bar_chart(labels, vals, os.path.join(d, fn), title=f"{eid} · {pm} (mean ± 95% CI)", ylabel=pm, errs=errs)
            bars.append(fn)
    write_report(d, spec, cfg, agg, verdicts, png, bars, summary)
    LOG.info("DONE %s in %.1fs -> %s", eid, time.time() - t_start, d)
    LOG.removeHandler(fh)
    fh.close()
    return summary


def write_report(d, spec, cfg, agg, verdicts, ts_plots, bar_plots, summary):
    L = [f"# {spec['id']} — {spec['title']}", "",
         f"`level {spec['level']}` · scale `{cfg['scale']}` · seeds `{cfg['seeds']}` · commit `{cfg['git_sha']}` · simulator v{cfg['version']}", "",
         "## Hypothesis", "", spec["hypothesis"], "", "## Expected outcome", "", spec["expected"], ""]
    if spec["doc"]:
        L += ["## Design", "", spec["doc"], ""]
    cols = ["variant"] + spec["primary"] + ["ok_pct", "rejected_pct", "timeout_pct", "attempts_per_req", "max_queue"]
    cols = list(dict.fromkeys(cols))
    L += ["## Results (mean ± 95% CI across seeds)", "", "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for vn, a in agg.items():
        row = [f"`{vn}`"]
        for c in cols[1:]:
            if c in a:
                mu, ci = a[c]
                row.append(fmt(mu) + (f" ± {fmt(ci)}" if ci and ci != float("inf") and mu != float("inf") else ""))
            else:
                row.append("–")
        L.append("| " + " | ".join(row) + " |")
    L.append("")
    if verdicts:
        L += ["## Hypothesis checks (automatic)", "", "| | check | evidence |", "|---|---|---|"]
        for n, ok, dd in verdicts:
            L.append(f"| {'✅' if ok else '❌'} | {n} | {dd} |")
        L.append("")
    L += ["## Plots", ""]
    for sname, fn in ts_plots:
        L.append(f"![{sname}]({fn})")
    for fn in bar_plots:
        L.append(f"![{fn}]({fn})")
    L += ["", "## Files", "", "`config.json` · `summary.json` · `summary.csv` · `raw_per_seed.csv` · `timeseries_seed1.csv.gz` · `trace_sample.jsonl.gz` (unbiased reservoir sample) · `run.log`", ""]
    open(os.path.join(d, "report.md"), "w").write("\n".join(L))


def run_many(ids, outdir, seeds=None, scale="standard"):
    out = []
    for i in ids:
        out.append(run_experiment(i, outdir, seeds, scale))
    return out
