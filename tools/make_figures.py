#!/usr/bin/env python3
"""Render the wiki figures from committed/downloaded results (matplotlib; development-time tool, NOT needed to run the lab).
  python tools/make_figures.py --src '/path/to/results-{E}' --out wiki/images
`--src` is a path template where {E} is the experiment id and the directory holds summary.json + timeseries_seed1.csv.gz."""
import argparse, csv, gzip, json, math, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mt

C = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#444444", "#999999"]
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": .25,
                     "axes.titlesize": 12, "axes.titleweight": "bold", "figure.dpi": 160, "savefig.bbox": "tight", "legend.frameon": False})
SRC = OUT = None
INF = float("inf")


def agg(e):
    return json.load(open(os.path.join(SRC.format(E=e), "summary.json")))["aggregate"]


def m(a, v, k):
    x = a[v][k]["mean"]
    return INF if x == "inf" else x


def ci(a, v, k):
    x = a[v][k]["ci95"]
    return 0 if isinstance(x, str) or x is None else x


def ts(e, series):
    out = {}
    with gzip.open(os.path.join(SRC.format(E=e), "timeseries_seed1.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            if r["series"] == series:
                out.setdefault(r["variant"], []).append(float(r["value"]) if r["value"] not in ("", "None") else float("nan"))
    return out


def save(name, fig):
    fig.savefig(os.path.join(OUT, name + ".png"))
    plt.close(fig)
    print("wrote", name)


def bars(ax, labels, vals, errs=None, colors=None, fmt="{:.0f}", rot=20, logy=False, texts=None):
    x = range(len(labels))
    b = ax.bar(x, vals, yerr=errs, color=colors or C[:len(labels)], capsize=3, width=.7)
    ax.set_xticks(list(x)); ax.set_xticklabels(labels, rotation=rot, ha="right" if rot else "center")
    if logy: ax.set_yscale("log")
    for xi, v in zip(x, vals):
        t = texts[xi] if texts else fmt.format(v)
        ax.annotate(t, (xi, v), ha="center", va="bottom", fontsize=14 if t == "∞" else 8, color=C[1] if t == "∞" else "k", xytext=(0, 2), textcoords="offset points")
    return b


def timeline(e, series, names, title, ylabel, shade=None, notes=None, fname=None, logy=False, xlim=None):
    d = ts(e, series)
    fig, ax = plt.subplots(figsize=(9.5, 4.4))
    for i, (v, lab) in enumerate(names):
        ys = d[v]; ax.plot(range(len(ys)), ys, color=C[i], lw=1.6, label=lab, ls=["-", "--", ":", "-."][i % 4] if i else "-")
    if shade: ax.axvspan(*shade[:2], color="#E69F00", alpha=.18, label=shade[2])
    if logy: ax.set_yscale("log")
    if xlim: ax.set_xlim(*xlim)
    for (x, y, t) in (notes or []): ax.annotate(t, (x, y), fontsize=8.5, color="#222", bbox=dict(boxstyle="round", fc="white", ec="#bbb"))
    ax.set_title(title); ax.set_xlabel("time (s)"); ax.set_ylabel(ylabel); ax.legend(fontsize=8.5, ncol=2)
    save(fname or f"{e}_{series}", fig)


def main():
    global SRC, OUT
    ap = argparse.ArgumentParser(); ap.add_argument("--src", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--extra", default="/tmp", help="dir with extra runs: e37/E37, x03/X03, twin2_<tool>/E34, meas-<tool>")
    a_ = ap.parse_args(); SRC, OUT = a_.src, a_.out; os.makedirs(OUT, exist_ok=True)
    ex = a_.extra

    # ---- F01 hockey stick (E03)
    a = agg("E03"); vs = [v for v in a if v != "rho_1.20"]
    rho = [float(v.split("_")[1]) for v in vs]
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src")); from apisim.queueing import mmc_mean_response
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    ax[0].errorbar(rho, [m(a, v, "mean_ms") for v in vs], yerr=[ci(a, v, "mean_ms") for v in vs], fmt="o-", color=C[0], label="simulated mean (±95% CI, 10 seeds)")
    xs = [i / 100 for i in range(10, 97)]; ax[0].plot(xs, [mmc_mean_response(x * 500, 50, 10) * 1000 for x in xs], "--", color=C[1], label="Erlang-C theory (M/M/10)")
    ax[0].plot(rho, [m(a, v, "p99_ms") for v in vs], "s-", color=C[2], label="simulated p99")
    ax[0].set_yscale("log"); ax[0].set_xlabel("utilisation ρ"); ax[0].set_ylabel("latency (ms)"); ax[0].set_title("Simulator = queueing theory (0.2–1.5 %)"); ax[0].legend(fontsize=8)
    allv = list(a); ax[1].bar(range(len(allv)), [m(a, v, "good_pct") for v in allv], color=[C[2] if m(a, v, "good_pct") > 90 else C[1] for v in allv])
    ax[1].set_xticks(range(len(allv))); ax[1].set_xticklabels([v.split("_")[1] for v in allv]); ax[1].set_xlabel("utilisation ρ"); ax[1].set_ylabel("% of requests within 500 ms SLO"); ax[1].set_title("Goodput falls off a cliff at ρ ≥ 1")
    save("F01_hockey_stick", fig)

    # ---- F02 E07 spike timeline
    timeline("E07", "good_rps", [("unbounded", "unbounded queue"), ("unbounded_drop_expired", "unbounded + drop expired"), ("bounded_q200", "bounded queue (200)")],
             "A 6-second spike costs 38 s of ZERO goodput with an unbounded queue", "goodput (req/s within SLO)", shade=(20, 26, "spike 3,000 rps"), xlim=(0, 110),
             notes=[(30, 250, "unbounded: zombie work\nblocks fresh requests"), (66, 130, "recovery after 37.7 s")], fname="F02_spike_recovery")

    # ---- F03 E09 cliff
    a = agg("E09"); vs = ["q_0", "q_10", "q_50", "q_200", "q_1000", "q_None"]; lab = ["0", "10", "50", "200", "1000", "∞"]
    fig, ax = plt.subplots(figsize=(9.5, 4.4)); bars(ax, lab, [m(a, v, "good_pct") for v in vs], [ci(a, v, "good_pct") for v in vs], [C[2] if m(a, v, "good_pct") > 50 else C[1] for v in vs], "{:.1f}%", 0)
    ax.axhline(76.9, color="#555", ls="--", lw=1); ax.annotate("theoretical max = capacity/offered = 77 %", (3.0, 79), fontsize=8.5)
    ax.annotate("queue wait = 1000/500 = 2 s\n= client timeout  →  CLIFF", (4, 20), ha="center", fontsize=9, bbox=dict(boxstyle="round", fc="white", ec=C[1]))
    ax.set_xlabel("queue capacity (requests)"); ax.set_ylabel("good % (within SLO)"); ax.set_ylim(0, 92); ax.set_title("Bufferbloat cliff: queue size ÷ service rate ≥ timeout (Little's law)")
    save("F03_bufferbloat_cliff", fig)

    # ---- F04 E10 disciplines
    a = agg("E10"); vs = ["fifo", "lifo", "prio"]; fig, ax = plt.subplots(figsize=(9.5, 4.4)); w = .25
    for j, (cl, col) in enumerate([("critical", C[1]), ("normal", C[0]), ("batch", C[2])]):
        xs = [i + (j - 1) * w for i in range(3)]; vals = [m(a, v, f"{cl}_ok_pct") for v in vs]
        ax.bar(xs, vals, w, label=cl, color=col)
        for x_, v_ in zip(xs, vals): ax.annotate(f"{v_:.0f}", (x_, v_), ha="center", va="bottom", fontsize=8)
    ax.set_xticks(range(3)); ax.set_xticklabels(["FIFO", "LIFO", "strict priority"]); ax.set_ylabel("requests served (%)"); ax.legend(title="class")
    ax.set_title("Under 1.5× overload, the queue discipline chooses who fails"); save("F04_queue_discipline", fig)

    # ---- F05 X01 open vs closed
    a = agg("X01"); vs = list(a); fig, ax = plt.subplots(1, 2, figsize=(10, 4)); lab = ["open loop\n(750 rps)", "closed loop\n(750 users)"]
    bars(ax[0], lab, [m(a, v, "ok_rps") for v in vs], None, [C[1], C[0]], "{:.1f} rps", 0); ax[0].set_ylabel("throughput (rps)"); ax[0].set_title("Throughput: IDENTICAL"); ax[0].set_ylim(0, 620)
    bars(ax[1], lab, [m(a, v, "p99_ms") for v in vs], None, [C[1], C[0]], "{:,.0f} ms", 0, True); ax[1].set_ylabel("p99 latency (ms, log)"); ax[1].set_title("p99 latency: 120× different")
    fig.suptitle("Coordinated omission: a closed-loop test cannot see this outage", fontweight="bold"); save("F05_open_vs_closed", fig)

    # ---- F06 E21 retry storm (headline)
    timeline("E21", "attempts_rps", [("none", "no retries"), ("immediate_x3", "immediate ×3"), ("expjitter_x4", "backoff + full jitter ×4"), ("expjitter+budget+breaker", "jitter + budget + breaker")],
             "Retry storm: backoff+jitter alone still amplifies load 4.6×", "attempts reaching the server (req/s)", shade=(20, 50, "capacity −50 %"), fname="F06a_retry_attempts")
    timeline("E21", "good_rps", [("none", "no retries"), ("immediate_x3", "immediate ×3"), ("expjitter_x4", "backoff + full jitter ×4"), ("expjitter+budget+breaker", "jitter + budget + breaker")],
             "…and the system never recovers after the dip ends (metastable failure)", "goodput (req/s within SLO)", shade=(20, 50, "capacity −50 %"), fname="F06b_retry_goodput")
    a = agg("E21"); vs = list(a); fig, ax = plt.subplots(1, 2, figsize=(11, 4.2)); labs = ["none", "immediate×3", "fixed×3", "exp×4", "jitter×4", "jitter+\nbudget", "jitter+budget\n+breaker"]
    rec = [min(m(a, v, "recovery_s"), 150) for v in vs]; cols = [C[1] if m(a, v, "recovery_s") == INF else C[2] for v in vs]
    bars(ax[0], labs, rec, None, cols, "{:.0f} s", 0, texts=["∞" if m(a, v, "recovery_s") == INF else f"{m(a, v, 'recovery_s'):.0f} s" for v in vs])
    ax[0].set_ylabel("recovery time after dip (s)"); ax[0].set_title("Recovery (orange = never recovers)"); ax[0].tick_params(axis="x", labelsize=7.5)
    bars(ax[1], labs, [m(a, v, "attempts_per_req") for v in vs], None, C[:7], "{:.1f}×", 0); ax[1].set_ylabel("attempts per request"); ax[1].set_title("Load amplification"); ax[1].tick_params(axis="x", labelsize=7.5)
    save("F06c_retry_summary", fig)

    # ---- F07 E22 + E23 containment
    a = agg("E22"); vs = list(a); fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    bars(ax[0], ["retries,\nno breaker", "breaker\nopen 1 s", "breaker\nopen 5 s", "breaker\nopen 30 s"], [m(a, v, "backend_calls_in_outage") for v in vs], None, [C[1], C[2], C[2], C[2]], "{:,.0f}", 0, True)
    ax[0].set_ylabel("calls reaching the dead backend (log)"); ax[0].set_title("Breaker: ~500–1,000× fewer calls to a dead dependency")
    bars(ax[1], ["no breaker", "open 1 s", "open 5 s", "open 30 s"], [m(a, v, "recovery_s") for v in vs], None, [C[0], C[2], C[2], C[1]], "{:.0f} s", 0)
    ax[1].set_ylabel("recovery after backend heals (s)"); ax[1].set_title("…but a long open window delays recovery"); save("F07_circuit_breaker", fig)
    a = agg("E23"); vs = list(a); labs = ["retries at\nboth layers", "no inner\nretry", "backoff+\nbudget", "breaker at A\n+ budget", "shed at A\n+ short timeouts"]
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2)); bars(ax[0], labs, [m(a, v, "good_pct") for v in vs], None, [C[1], C[1], C[4], C[2], C[2]], "{:.0f}%", 0)
    ax[0].set_ylabel("good %"); ax[0].set_title("Cascade: gateway → A → DB (B slows 30 s)"); ax[0].tick_params(axis="x", labelsize=7.5)
    rec = [min(m(a, v, "recovery_s"), 120) for v in vs]; bars(ax[1], labs, rec, None, [C[1] if m(a, v, "recovery_s") == INF else C[2] for v in vs], "{:.0f} s", 0, texts=["∞" if m(a, v, "recovery_s") == INF else f"{m(a, v, 'recovery_s'):.0f} s" for v in vs])
    ax[1].set_ylabel("recovery (s)"); ax[1].set_title("Breaker/shedding contain the blast radius"); ax[1].tick_params(axis="x", labelsize=7.5)
    save("F08_cascade_containment", fig)

    # ---- F09 E35 failover timeline
    timeline("E35", "good_rps", [("no_failover", "no failover"), ("failover_no_headroom", "failover, no headroom"), ("failover_headroom_+40%", "failover + 40 % headroom"), ("failover_load_shed", "failover + load shedding")],
             "Failover without headroom spreads the outage to healthy regions", "goodput, all regions (req/s)", shade=(40, 115, "region-1 outage"), fname="F09_failover", xlim=(0, 200))

    # ---- F10 LB + fan-out hedging
    a13, a15 = agg("E13"), agg("E15"); fig, ax = plt.subplots(1, 2, figsize=(11, 4.2)); vs = ["random", "rr", "p2c", "lc"]
    bars(ax[0], ["random", "round-robin", "power-of-2", "least-conn."], [m(a13, v, "p99_ms") for v in vs], [ci(a13, v, "p99_ms") for v in vs], [C[7], C[7], C[2], C[2]], "{:.0f}", 0); ax[0].set_ylabel("p99 latency (ms)"); ax[0].set_title("Load balancing: state-aware = 2× better p99")
    ns = ["n1", "n5", "n20", "n50"]; ax[1].plot([1, 5, 20, 50], [m(a15, v, "p99_ms") for v in ns], "o-", color=C[1], label="wait for all N calls"); ax[1].plot([20], [m(a15, "n20_hedged_30ms", "p99_ms")], "*", ms=16, color=C[2], label="N=20, hedged after 30 ms (+6 % calls)")
    ax[1].set_xscale("log"); ax[1].set_xlabel("fan-out N (parallel sub-calls)"); ax[1].set_ylabel("p99 (ms)"); ax[1].set_title("Fan-out amplifies the tail; hedging claws it back"); ax[1].legend(fontsize=8)
    save("F10_lb_and_fanout", fig)

    # ---- F11 DB plateau + cache + pool
    a16, a17, a18 = agg("E16"), agg("E17"), agg("E18"); fig, ax = plt.subplots(1, 3, figsize=(15, 4.2))
    vs = ["app_x1", "app_x2", "app_x4", "app_x8", "app_x8_db2x"]; bars(ax[0], ["1", "2", "4", "8", "8 + 2× DB"], [m(a16, v, "ok_rps") for v in vs], None, [C[0]] * 4 + [C[2]], "{:.0f}", 0); ax[0].axhline(500, color="#555", ls="--", lw=1); ax[0].annotate("DB capacity 500 rps", (0, 520), fontsize=8.5)
    ax[0].set_xlabel("app replicas"); ax[0].set_ylabel("throughput (rps)"); ax[0].set_title("More pods ≠ more throughput (shared DB)")
    vs = ["cache_0", "cache_200", "cache_2000", "cache_8000"]; ax[1].plot([0, 200, 2000, 8000], [m(a17, v, "hit_ratio_pct") for v in vs], "o-", color=C[0], label="hit ratio %"); ax[1].plot([0, 200, 2000, 8000], [m(a17, v, "good_pct") for v in vs], "s-", color=C[2], label="good %")
    ax[1].set_xscale("symlog", linthresh=100); ax[1].set_xlabel("cache entries (1 % of keys = 200)"); ax[1].set_title("A 200-entry cache turns 0.7 % into 100 %"); ax[1].legend(fontsize=8)
    vs = list(a18); bars(ax[2], [v.split("_")[1] for v in vs], [m(a18, v, "ok_rps") for v in vs], [ci(a18, v, "ok_rps") for v in vs], [C[2] if m(a18, v, "ok_rps") == max(m(a18, k, "ok_rps") for k in vs) else C[0] for v in vs], "{:.0f}", 0)
    ax[2].set_xlabel("worker-pool size (8 cores)"); ax[2].set_ylabel("throughput (rps)"); ax[2].set_title("Pool sizing has a peak, then falls")
    save("F11_db_cache_pool", fig)

    # ---- F12 E24 drain + E25 adaptive
    a = agg("E24"); vs = list(a); fig, ax = plt.subplots(figsize=(9.5, 4.2)); x = range(len(vs)); ax.bar([i - .2 for i in x], [m(a, v, "drain_s") for v in vs], .4, color=C[0], label="simulated drain time"); ax.bar([i + .2 for i in x], [m(a, v, "theory_drain_s") if "catchup" not in v else 0 for v in vs], .4, color=C[7], label="theory λT/(μ−λ)")
    ax.set_xticks(list(x)); ax.set_xticklabels(["ρ=0.5", "ρ=0.7", "ρ=0.9", "ρ=0.9 +2×\nconsumers"]); ax.set_ylabel("seconds to drain the backlog"); ax.set_title("After a 30 s outage: drain time = backlog ÷ spare capacity"); ax.legend(); save("F12_drain_time", fig)
    timeline("E25", "good_rps", [("no_limit", "no limit"), ("static_250rps", "static limit 250 rps"), ("adaptive_aimd", "adaptive AIMD limit")], "Adaptive limits track a capacity dip; static ones cannot", "goodput (req/s)", shade=(40, 100, "capacity −50 %"), fname="F13_adaptive_limit", xlim=(0, 250))

    # ---- F14 fairness + autoscaling + pareto
    a28, a29, a30 = agg("E28"), agg("E29"), agg("E30"); fig, ax = plt.subplots(1, 3, figsize=(15, 4.3)); vs = list(a28); w = .35; x = range(3)
    ax[0].bar([i - w / 2 for i in x], [m(a28, v, "light_ok_pct") for v in vs], w, color=C[2], label="well-behaved tenants"); ax[0].bar([i + w / 2 for i in x], [m(a28, v, "heavy_ok_pct") for v in vs], w, color=C[1], label="noisy tenant")
    ax[0].set_xticks(list(x)); ax[0].set_xticklabels(["FIFO\n(Jain 0.996!)", "DRR fair queue", "quota 60 rps"]); ax[0].set_ylabel("requests served (%)"); ax[0].set_title("Fairness index hides 17 % loss"); ax[0].legend(fontsize=8)
    vs = list(a29); ax[1].scatter([m(a29, v, "worker_seconds") for v in vs], [m(a29, v, "good_pct") for v in vs], s=90, c=C[:4])
    for v, l in zip(vs, ["static 10", "static 30 (peak)", "reactive", "predictive"]): ax[1].annotate(l, (m(a29, v, "worker_seconds"), m(a29, v, "good_pct")), xytext=(6, -3), textcoords="offset points", fontsize=8.5)
    ax[1].set_xlabel("cost (worker-seconds)"); ax[1].set_ylabel("good %"); ax[1].set_title("Autoscaling: ~50 % of peak cost, ≥94 % goodput")
    pts = {v: (m(a30, v, "p99_ms"), m(a30, v, "fail_pct"), m(a30, v, "worker_seconds")) for v in a30}
    def dom(p, q): return all(q[i] <= p[i] for i in range(3)) and any(q[i] < p[i] for i in range(3))
    front = [v for v, p in pts.items() if not any(dom(p, q) for u, q in pts.items() if u != v)]
    sc = ax[2].scatter([p[0] for p in pts.values()], [p[1] for p in pts.values()], c=[p[2] for p in pts.values()], cmap="viridis_r", s=[110 if v in front else 35 for v in pts], edgecolors=["k" if v in front else "none" for v in pts])
    plt.colorbar(sc, ax=ax[2], label="cost (worker-s)"); ax[2].set_xlabel("p99 latency (ms)"); ax[2].set_ylabel("failure %"); ax[2].set_title(f"Pareto front: {len(front)} of {len(pts)} configs non-dominated")
    save("F14_fairness_autoscale_pareto", fig)

    # ---- F15 security
    fig, ax = plt.subplots(2, 3, figsize=(15, 8)); ax = ax.ravel()
    a = agg("S01"); vs = ["none", "per_ip_1rps", "account_lockout", "global_90rps", "layered"]; w = .38; x = range(5)
    ax[0].bar([i - w / 2 for i in x], [m(a, v, "legit_ok_pct") for v in vs], w, color=C[2], label="legit success %"); ax[0].bar([i + w / 2 for i in x], [m(a, v, "compromised_accounts") for v in vs], w, color=C[1], label="accounts compromised")
    ax[0].set_xticks(list(x)); ax[0].set_xticklabels(["none", "per-IP", "lockout", "global", "layered"], fontsize=8); ax[0].set_title("S01 credential stuffing: lockout hurts the victims"); ax[0].legend(fontsize=8)
    a = agg("S02"); vs = list(a); bars(ax[1], ["none", "req-count\nlimit", "cost\nlimit", "cost limit +\ncomplexity cap"], [m(a, v, "legit_ok_pct") for v in vs], None, [C[7], C[1], C[2], C[2]], "{:.0f}%", 0); ax[1].set_title("S02 complexity DoS: meter cost, not count"); ax[1].set_ylim(0, 112)
    a = agg("S03"); vs = list(a); bars(ax[2], ["none", "timeout 5 s", "timeout 1 s", "per-IP cap", "async\nfront-end"], [m(a, v, "legit_ok_pct") for v in vs], None, [C[1]] + [C[2]] * 4, "{:.0f}%", 0); ax[2].set_title("S03 slowloris: any of four fixes works"); ax[2].set_ylim(0, 112)
    a = agg("S04"); vs = list(a); bars(ax[3], ["none", "normalise\nkeys", "limit\nmisses", "both"], [m(a, v, "db_rps") for v in vs], None, [C[1], C[2], C[2], C[2]], "{:.0f} rps", 0); ax[3].axhline(500, color="#555", ls="--"); ax[3].set_title("S04 cache-busting: DB load (capacity 500)")
    a = agg("S05"); vs = list(a); bars(ax[4], ["none", "rate limit", "sequential\ndetector", "object\nauthz"], [max(m(a, v, "records_exposed"), .8) for v in vs], None, [C[1], C[4], C[0], C[2]], "{:,.0f}", 0, True); ax[4].set_title("S05 enumeration: records leaked (log)")
    a = agg("S07"); vs = list(a); bars(ax[5], ["fail-closed", "fail-open", "local JWT\nverification"], [m(a, v, "unauthorised_accepted") + .5 for v in vs], None, [C[0], C[1], C[2]], "{:,.0f}", 0, True); ax[5].set_title("S07 IdP outage: unauthorised requests accepted (log)")
    fig.suptitle("Security & abuse: defences are judged by what happens to legitimate users", fontweight="bold", y=1.0); fig.tight_layout(); save("F15_security", fig)

    # ---- F16 agentic
    fig, ax = plt.subplots(2, 3, figsize=(15, 8)); ax = ax.ravel()
    a = agg("A01"); vs = list(a); bars(ax[0], ["naive\nretry", "backoff\n+jitter", "retry-after\n1 s", "shared\npacer"], [m(a, v, "calls_per_task") for v in vs], None, [C[1], C[4], C[4], C[2]], "{:.1f}", 0, True); ax[0].set_title("A01 LLM quota: API calls per completed task (log)")
    a = agg("A02"); vs = list(a); bars(ax[1], ["no guard", "max 25\nsteps", "token\nbudget", "loop\ndetection", "all"], [m(a, v, "wasted_token_pct") for v in vs], None, [C[1], C[4], C[4], C[2], C[0]], "{:.0f}%", 0); ax[1].set_title("A02 tokens wasted on stuck tasks")
    a = agg("A03"); vs = list(a); labs = ["wait all", "q18/20", "q16/20", "q14/20", "wait all\n+hedge", "q16+hedge"]
    ax[2].scatter([m(a, v, "p99_ms") / 1000 for v in vs], [m(a, v, "ok_pct") for v in vs], s=110, c=C[:6])
    for v, l in zip(vs, labs): ax[2].annotate(l.replace("\n", " "), (m(a, v, "p99_ms") / 1000, m(a, v, "ok_pct")), xytext=(5, 5), textcoords="offset points", fontsize=8)
    ax[2].set_xlabel("p99 latency of an agent step (s)"); ax[2].set_ylabel("step success %"); ax[2].set_title("A03 fan-out: relax the quorum, win success AND latency")
    q = ts("A04", "queue"); 
    for i, (v, l) in enumerate([("blocking_retry_in_place", "retry in place (stall)"), ("dlq_after_3", "DLQ"), ("dlq+elastic_by_arrival_rate", "elastic by arrival rate (blind)"), ("dlq+elastic_backlog_aware", "elastic, backlog-aware")]): ax[3].plot(q[v], color=C[[1, 0, 4, 2][i]], ls=["-", "-", "--", "-"][i], label=l)
    ax[3].set_yscale("log"); ax[3].axvspan(60, 120, color="#E69F00", alpha=.15); ax[3].set_xlabel("time (s)"); ax[3].set_ylabel("consumer backlog (msgs, log)"); ax[3].set_title("A04 pipeline backlog: sink slow 60–120 s"); ax[3].legend(fontsize=7.5)
    a = agg("A05"); vs = list(a); ax[4].scatter([m(a, v, "attempts_per_page") for v in vs], [m(a, v, "completion_s") for v in vs], s=110, c=C[:6]); ax[4].set_xscale("log")
    for v, l in zip(vs, ["100×1", "100×8", "100×64", "1000×8", "1000×64", "100×64\nno backoff"]): ax[4].annotate(l.replace("\n", " "), (m(a, v, "attempts_per_page"), m(a, v, "completion_s")), xytext=(5, 4), textcoords="offset points", fontsize=8)
    ax[4].set_xlabel("attempts per page (log) — waste"); ax[4].set_ylabel("time to fetch 100k records (s)"); ax[4].set_title("A05 selfish optimum: fastest = most wasteful")
    a = agg("A01"); vs = list(a); bars(ax[5], ["naive", "backoff", "retry-after", "pacer"], [m(a, v, "p99_ms") / 1000 for v in vs], None, [C[1], C[4], C[4], C[2]], "{:.0f} s", 0); ax[5].set_title("A01 politeness costs tail latency (p99)")
    fig.suptitle("Agentic AI & pipelines: pace, budget, quorum, DLQ, backlog-aware scaling", fontweight="bold", y=1.0); fig.tight_layout(); save("F16_agentic", fig)

    # ---- F17 digital twin on real runner data (re-run: de-synchronised Locust, twin calibrated to the load actually received)
    NEW, OLD = f"{ex}/arch3/art/x", f"{ex}/arch2/x"
    fig, ax = plt.subplots(1, 3, figsize=(16, 4.4))
    for k, tool in enumerate(["stdlib", "k6", "locust"]):
        meas = json.load(open(f"{NEW}/meas-{tool}/measurements_{tool}.json"))["points"]; tw = json.load(open(f"{ex}/twin4_{tool}/E34/summary.json"))["aggregate"]
        rps = [p["rps"] for p in meas]; ax[k].plot(rps, [p["p50_ms"] for p in meas], "o-", color=C[0], label="measured p50"); ax[k].plot(rps, [p["p95_ms"] for p in meas], "o--", color=C[0], alpha=.7, label="measured p95")
        ax[k].plot(rps, [m(tw, f"rps_{r}", "p50_ms") for r in rps], "s-", color=C[1], label="twin p50"); ax[k].plot(rps, [m(tw, f"rps_{r}", "p95_ms") for r in rps], "s--", color=C[1], alpha=.7, label="twin p95")
        ax[k].set_yscale("log"); ax[k].axvline(400, color="#888", ls=":"); ax[k].set_xlabel("offered rps (capacity 400)"); ax[k].set_ylabel("latency (ms)")
        tp = max(abs(m(tw, f"rps_{r}", "ok_rps_err_pct")) for r in rps); ax[k].set_title(f"{tool}: throughput error ≤ {tp:.1f} %")
        if k == 0: ax[k].legend(fontsize=8)
    fig.suptitle("Digital twin vs real mock API on GitHub runners — all three load generators now agree with the model", fontweight="bold", y=1.02); save("F17_digital_twin", fig)

    # ---- F18 generator burstiness: before/after the Locust fix + achieved load + X03 model
    fig, ax = plt.subplots(1, 3, figsize=(17, 4.4)); mk = {"stdlib": ("o-", C[0]), "k6": ("s-", C[2])}
    for tool, (st, col) in mk.items():
        pts = json.load(open(f"{NEW}/meas-{tool}/measurements_{tool}.json"))["points"]; ax[0].plot([p["rps"] for p in pts], [p["err_pct"] for p in pts], st, color=col, label=tool)
    old = json.load(open(f"{OLD}/meas-locust/measurements_locust.json"))["points"]; new = json.load(open(f"{NEW}/meas-locust/measurements_locust.json"))["points"]
    ax[0].plot([p["rps"] for p in old], [p["err_pct"] for p in old], "^--", color=C[1], label="Locust, phase-locked users (before fix)"); ax[0].plot([p["rps"] for p in new], [p["err_pct"] for p in new], "^-", color=C[3], label="Locust, de-synchronised (after fix)")
    ax[0].set_xlabel("offered rps (server capacity 400)"); ax[0].set_ylabel("% shed (HTTP 503 / errors)"); ax[0].set_title("Same server, same mean load: arrival shape decides"); ax[0].legend(fontsize=7.5)
    for tool, st, col in [("stdlib", "o-", C[0]), ("k6", "s-", C[2]), ("locust", "^-", C[3])]:
        pts = json.load(open(f"{NEW}/meas-{tool}/measurements_{tool}.json"))["points"]; ax[1].plot([p["rps"] for p in pts], [100 * p["ok_rps"] / (1 - p["err_pct"] / 100) / p["rps"] for p in pts], st, color=col, label=tool)
    ax[1].axhline(100, color="#888", ls=":"); ax[1].set_ylim(80, 105); ax[1].set_xlabel("offered rps"); ax[1].set_ylabel("load actually delivered (% of nominal)"); ax[1].set_title("Single-process Locust under-delivers (89 % at 600 rps)"); ax[1].legend(fontsize=8)
    x03 = json.load(open(f"{NEW}/results-X03/summary.json"))["aggregate"]; vs = ["constant_evenly_spaced", "poisson", "phase_locked_window_1.0s", "phase_locked_window_0.5s", "phase_locked_window_0.25s", "phase_locked_window_0.1s"]
    bars(ax[2], ["evenly\nspaced", "Poisson", "phase-locked\n1.0 s", "0.5 s", "0.25 s", "0.1 s"], [m(x03, v, "rejected_pct") for v in vs], [ci(x03, v, "rejected_pct") for v in vs], [C[2], C[2], C[4], C[4], C[1], C[1]], "{:.0f}%", 28)
    ax[2].set_ylabel("shed % at 300 rps (GitHub, 10 seeds)"); ax[2].set_title("X03: shedding vs arrival clustering (mean fixed)"); save("F18_generator_burstiness", fig)

    # ---- F19 scale benchmark (two independent GitHub runs)
    fig, ax = plt.subplots(1, 2, figsize=(11.5, 4.2)); ns = ["100000", "1000000", "10000000"]
    for lab, root, st, col in [("run A", OLD, "o-", C[0]), ("run B (after workflow-11 fix)", NEW, "s--", C[1])]:
        bj = [json.load(open(f"{root}/bench-{n}/bench.json")) for n in ns]; ax[0].loglog([b["requests_offered"] for b in bj], [b["wall_s"] for b in bj], st, color=col, label=lab)
        [ax[0].annotate(f'{b["wall_s"]:.1f} s', (b["requests_offered"], b["wall_s"]), xytext=(6, -12 if lab == "run A" else 6), textcoords="offset points", fontsize=8, color=col) for b in bj]
    ax[0].set_xlabel("logical requests"); ax[0].set_ylabel("wall time (s)"); ax[0].set_title("10 M requests in ≈ 2 min; 1 M varies 6–9 s by runner"); ax[0].legend(fontsize=8)
    bj = [json.load(open(f"{NEW}/bench-{n}/bench.json")) for n in ns]; bars(ax[1], ["100 k", "1 M", "10 M"], [b["peak_rss_mb"] for b in bj], None, C[:3], "{:.1f} MB", 0); ax[1].set_ylabel("peak RSS (MB)"); ax[1].set_title("Memory stays flat (log-histogram, streamed arrivals)"); ax[1].set_ylim(0, 30)
    save("F19_scale_benchmark", fig)

    # ---- F20/F21 E37 scaling (GitHub, 10 seeds)
    a = json.load(open(f"{NEW}/results-E37/summary.json"))["aggregate"]; Gs = [1, 2, 4, 8, 16, 32]; fig, ax = plt.subplots(1, 3, figsize=(15, 4.3))
    for k, (arch, l) in enumerate([("shared_state", "shared state"), ("sharded", "sharded"), ("shared_nothing_cached", "shared-nothing + cache")]):
        col = C[[1, 0, 2][k]]; ax[0].plot(Gs, [m(a, f"{arch}_x{G}", "good_pct") for G in Gs], "o-", color=col, label=l); ax[1].plot(Gs, [m(a, f"{arch}_x{G}", "usl_efficiency_pct") for G in Gs], "o-", color=col, label=l)
        ax[2].plot(Gs, [m(a, f"{arch}_x{G}", "compute_per_M_good_usd") for G in Gs], "o-", color=col, label=l)
    for i in range(2): ax[i].set_xscale("log", base=2); ax[i].set_xlabel("user growth (× baseline 400 rps)")
    ax[2].set_xscale("log", base=2); ax[2].set_yscale("log"); ax[2].set_xlabel("user growth"); ax[0].set_ylabel("good %"); ax[1].set_ylabel("USL efficiency % (capacity delivered ÷ nominal)"); ax[2].set_ylabel("compute $ per million GOOD requests (log)")
    ax[0].set_title("Every design has a growth ceiling (GitHub, 10 seeds)"); ax[1].set_title("Coordination eats nominal capacity"); ax[2].set_title("…and you pay ~100× for servers that deliver little"); ax[0].legend(fontsize=8)
    save("F20_scaling_usl", fig)
    fig, ax = plt.subplots(figsize=(9.5, 4.2)); sh = "sharded_x4"
    comp = [m(a, sh, "compute_per_M_good_usd")] * 3; egr = [m(a, sh, "cost_per_M_good_usd_2KB") - comp[0], m(a, sh, "cost_per_M_good_usd") - comp[0], m(a, sh, "cost_per_M_good_usd_200KB") - comp[0]]
    ax.bar(range(3), comp, color=C[0], label="compute (replicas)"); ax.bar(range(3), egr, bottom=comp, color=C[1], label="egress (bandwidth)"); ax.set_xticks(range(3)); ax.set_xticklabels(["2 KB response", "20 KB", "200 KB"])
    ax.set_ylabel("$ per million good requests"); ax.set_yscale("log"); ax.set_title("Bandwidth, not CPU, dominates the bill at typical payload sizes"); ax.legend(); save("F21_cost_bandwidth", fig)

    # ---- F22 forecasting
    a = agg("E31"); vs = list(a); fig, ax = plt.subplots(figsize=(10, 4.2)); x = range(len(vs)); w = .38
    ax.bar([i - w / 2 for i in x], [m(a, v, "mape_h1") for v in vs], w, color=C[0], label="horizon 1 s"); ax.bar([i + w / 2 for i in x], [m(a, v, "mape_h30") for v in vs], w, color=C[1], label="horizon 30 s", yerr=[ci(a, v, "mape_h30") for v in vs], capsize=3)
    ax.set_xticks(list(x)); ax.set_xticklabels([v.replace("_", "\n").replace("+", "+\n") for v in vs], fontsize=8); ax.set_ylabel("MAPE %"); ax.set_title("Forecasting: Holt trend extrapolation is worse than naive at long horizons"); ax.legend(); save("F22_forecasting", fig)


if __name__ == "__main__":
    main()
