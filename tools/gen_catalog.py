#!/usr/bin/env python3
"""Generate docs/EXPERIMENT_CATALOG.md and per-level wiki pages straight from the experiment registry."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from apisim.experiments import load
from apisim.registry import REGISTRY, Ctx

LEVELS = {1: ("Level 1 — Fundamentals", "Request lifecycle, arrival processes, distributions, queueing theory.", "01-fundamentals"),
          2: ("Level 2 — Overload & queue management", "Spikes, goodput collapse, bufferbloat, disciplines, admission control, backpressure.", "02-overload-queues"),
          3: ("Level 3 — Distributed architecture", "Load balancing, fan-out, shared database, caching, stampede, pool sizing.", "03-distributed-architecture"),
          4: ("Level 4 — Resilience & failure simulation", "Failures, timeouts, retry storms, circuit breakers, cascades, recovery.", "04-resilience-failure-simulation"),
          5: ("Level 5 — Research: adaptive control & optimisation", "Adaptive limits, gray failure, EDF, fairness, autoscaling, Pareto search.", "05-research-optimization"),
          6: ("Level 6 — Frontier: intelligent systems", "Forecasting, Q-learning controllers, digital twin, multi-region, self-healing.", "06-intelligent-systems"),
          7: ("Level 7 — Security & abuse scenarios", "Credential stuffing, complexity DoS, slowloris, cache-busting, enumeration, retry herds, fail-open.", "07-security-abuse-simulation"),
          8: ("Level 8 — Agentic AI & data pipelines", "LLM rate limits, runaway loops, tool fan-out, poison messages, bulk fetching.", "09-agentic-and-pipelines"),
          9: ("Level 9 — Scaling & economics", "User growth, coordination overhead (USL), cost per good request.", "12-full-suite")}


def md_for(level, spec_ids, ctx, heading=True):
    t, desc, wf = LEVELS[level]
    L = [f"# {t}", "", desc, "", f"Run it: GitHub **Actions → `{wf}.yml` → Run workflow**, or locally `PYTHONPATH=src python -m apisim run L{level} --scale quick`.", ""]
    for i in spec_ids:
        s = REGISTRY[i]
        vs = s["variants"](ctx)
        L += [f"## {i} — {s['title']}", "", f"*kind:* `{s['kind']}` · *variants ({len(vs)}):* " + ", ".join(f"`{v['name']}`" for v in vs), "",
              f"**Hypothesis.** {s['hypothesis']}", "", f"**Expected outcome.** {s['expected']}", ""]
        if s["doc"]:
            L += [f"**Design / assumptions.** {s['doc']}", ""]
        L += [f"**Primary metrics:** {', '.join('`'+m+'`' for m in s['primary'])}", ""]
    return "\n".join(L) + "\n"


def main(out_dir):
    load()
    ctx = Ctx("standard")
    os.makedirs(out_dir, exist_ok=True)
    by = {}
    for k, v in sorted(REGISTRY.items()):
        by.setdefault(v["level"], []).append(k)
    allmd = ["# Experiment catalogue", "", f"{len(REGISTRY)} experiments · generated from the registry by `tools/gen_catalog.py`.", ""]
    for lv in sorted(by):
        page = md_for(lv, by[lv], ctx)
        open(os.path.join(out_dir, f"Experiments-Level-{lv}.md"), "w").write(page)
        allmd.append(page.replace("# ", "## ", 1))
    open(os.path.join(out_dir, "EXPERIMENT_CATALOG.md"), "w").write("\n".join(allmd))
    print({lv: len(v) for lv, v in by.items()}, "total", len(REGISTRY))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "docs/catalog")
