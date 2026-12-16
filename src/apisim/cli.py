import argparse
import json
import logging
import os
import sys
import time
from . import __version__


def load_all():
    from .experiments import load
    load()
    from .registry import REGISTRY
    return REGISTRY


def expand(tokens, reg):
    ids = []
    for t in tokens:
        for p in t.replace(",", " ").split():
            p = p.strip()
            if p.lower() == "all":
                ids += sorted(reg)
            elif p.upper().startswith("L") and p[1:].isdigit():
                ids += [k for k, v in sorted(reg.items()) if v["level"] == int(p[1:])]
            elif p in reg:
                ids.append(p)
            else:
                raise SystemExit(f"unknown experiment '{p}'. try: python -m apisim list")
    return list(dict.fromkeys(ids))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="apisim", description="API Simulation Lab simulator")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    r = sub.add_parser("run")
    r.add_argument("ids", nargs="+", help="IDs (E07 S02), level (L2) or 'all'")
    r.add_argument("--seeds", type=int, default=None)
    r.add_argument("--scale", choices=["quick", "standard", "full"], default="standard")
    r.add_argument("--out", default="results/runs/local")
    b = sub.add_parser("bench")
    b.add_argument("--requests", type=int, default=1000000)
    b.add_argument("--out", default="results/runs/local/bench")
    rp = sub.add_parser("report")
    rp.add_argument("--results", default="results")
    rp.add_argument("--readme", default="README.md")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", stream=sys.stdout)
    reg = load_all()
    if a.cmd == "list":
        print(f"{'ID':5} {'L':2} {'kind':7} title")
        for k, v in sorted(reg.items()):
            print(f"{k:5} {v['level']:<2} {v['kind']:7} {v['title']}")
        print(f"\n{len(reg)} experiments")
    elif a.cmd == "run":
        from .runner import run_many
        ids = expand(a.ids, reg)
        sums = run_many(ids, a.out, a.seeds, a.scale)
        bad = [(s["experiment"], v["check"]) for s in sums for v in s["verdicts"] if not v["pass"]]
        npass = sum(1 for s in sums for v in s["verdicts"] if v["pass"])
        print(f"\n== {len(sums)} experiments | checks passed {npass} | failed {len(bad)}")
        for b in bad:
            print("  FAILED CHECK:", b)
    elif a.cmd == "bench":
        from .bench import run_bench
        run_bench(a.requests, a.out)
    elif a.cmd == "report":
        from .report import build_index
        build_index(a.results, a.readme)


if __name__ == "__main__":
    main()
