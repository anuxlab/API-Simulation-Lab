#!/usr/bin/env python3
"""Audit committed results: row counts, request conservation, SVG validity, hypothesis verdicts, E03-vs-Erlang-C.
Usage: python tools/audit_results.py [results/runs]"""
import csv, glob, json, os, sys
import xml.dom.minidom as md
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from apisim.queueing import mmc_mean_response

root = sys.argv[1] if len(sys.argv) > 1 else "results/runs"
bad = 0
print(f"{'run/exp':44}{'rows':>9}{'conserv.err':>12}{'svg':>5}{'checks':>8}")
for d in sorted(glob.glob(os.path.join(root, "*", "*"))):
    if not os.path.exists(os.path.join(d, "summary.json")):
        continue
    s = json.load(open(os.path.join(d, "summary.json")))
    if not os.path.exists(os.path.join(d, "raw_per_seed.csv")):
        continue
    c = json.load(open(os.path.join(d, "config.json")))
    rows = list(csv.DictReader(open(os.path.join(d, "raw_per_seed.csv"))))
    want = len(c["variants"]) * c["seeds"]
    err = 0.0
    for r in rows:
        try:
            tot = sum(float(r[k]) for k in ("ok_pct", "rejected_pct", "timeout_pct", "error_pct", "shed_pct", "breaker_pct", "inflight_end_pct"))
            err = max(err, abs(tot - 100))
        except (KeyError, ValueError):
            pass
    badsvg = 0
    for f in glob.glob(os.path.join(d, "*.svg")):
        try:
            md.parse(f)
        except Exception:
            badsvg += 1
    v = s.get("verdicts", [])
    ok = sum(1 for x in v if x["pass"])
    flag = "" if (len(rows) == want and err < 0.01 and not badsvg and ok == len(v)) else "  <-- CHECK"
    bad += bool(flag)
    print(f"{os.path.relpath(d, root):44}{len(rows):>4}/{want:<4}{err:>12.4f}{badsvg:>5}{ok:>4}/{len(v):<3}{flag}")
    if s["experiment"] == "E03":
        for var, a in s["aggregate"].items():
            rho = float(var.split("_")[1])
            th = mmc_mean_response(rho * 500, 50, 10) * 1000
            if th != float("inf"):
                print(f"    E03 {var}: sim {a['mean_ms']['mean']:.1f} ms vs Erlang-C {th:.1f} ms  ratio {a['mean_ms']['mean']/th:.3f}")
print("\nALL CLEAN" if not bad else f"\n{bad} experiment(s) need attention")
sys.exit(1 if bad else 0)
