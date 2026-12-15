"""Security & abuse scenarios (defensive, simulated): credential stuffing, algorithmic-cost DoS, slowloris,
cache-busting, enumeration (BOLA), synchronized retry herds, fail-open vs fail-closed auth."""
import bisect
import random
from collections import OrderedDict
from ..registry import experiment
from ..kit import World, api_world
from ..core import Req
from ..policies import TokenBucket, token_admit, gateway
from ..workload import constant, OpenLoop, ReqFactory
from ..resilience import RetryPolicy
from .common import *
from .level3_distributed import _zipf_cdf


def _cls(w, cls):
    h = w.m.h.get("ok." + cls)
    off = max(1.0, w.m.tot["off." + cls])
    return (100 * (h.n if h else 0) / off, (h.q(0.99) * 1000) if h and h.n else float("nan"))


# ================================================================ S01 credential stuffing
@experiment("S01", 7, "Credential stuffing on /login: per-IP limits vs account lockout vs layered defence",
            "A botnet that rotates >300 IPs at <1 req/s each slips under per-IP limits; account lockout stops the attack but locks out *legitimate* users (lockout-DoS); layered defence (IP reputation + soft lockout that spares trusted devices) protects both availability and accounts.",
            "none/per_ip: legit users starved by the flood; lockout: attack blocked but legit lockouts high; layered: lowest compromised accounts AND highest legit success.",
            lambda c: [{"name": n, "m": n} for n in ("none", "per_ip_1rps", "account_lockout", "global_90rps", "layered")],
            primary=("legit_ok_pct", "bot_processed_rps", "compromised_accounts", "legit_locked_pct"), plots=("good_rps",),
            verify=lambda a: [chk("per-IP limit is bypassed by rotating IPs (bot admission ≥90% of none)", g(a, "per_ip_1rps", "bot_admitted_rps") > 0.9 * g(a, "none", "bot_admitted_rps"), f"{g(a,'per_ip_1rps','bot_admitted_rps'):.0f} vs {g(a,'none','bot_admitted_rps'):.0f} admitted/s"),
                              chk("lockout causes legit lock-outs (>5%)", g(a, "account_lockout", "legit_locked_pct") > 5, f"{g(a,'account_lockout','legit_locked_pct'):.0f}%"),
                              chk("layered: best legit success", g(a, "layered", "legit_ok_pct") >= max(g(a, x, "legit_ok_pct") for x in ("none", "per_ip_1rps", "account_lockout", "global_90rps")) - 1, f"{g(a,'layered','legit_ok_pct'):.0f}%"),
                              chk("layered halves compromised accounts vs none", g(a, "layered", "compromised_accounts") * 2 <= g(a, "none", "compromised_accounts"), f"{g(a,'layered','compromised_accounts'):.0f} vs {g(a,'none','compromised_accounts'):.0f}")])
def s01(v, seed, ctx):
    """Login = 100 ms hashing, 8 workers (80 rps). Legit 30 rps (8% typos, from 100 trusted IPs). Bot 300 rps over 400 IPs (0.75 rps/IP), hit-rate 0.3%."""
    D, m = ctx.d(180, lo=150), v["m"]       # IP reputation needs ~30 s to learn: keep runs long even in quick mode
    w, s = api_world(seed, D, workers=8, svc=0.1, qcap=100)
    rng = random.Random(seed * 3 + 1)
    st = dict(fails={}, locked={}, ipn={}, ipf={}, ipblock={}, bot=0, bot_valid=0, legit_locked=0, legit_total=0)
    ipb, gb = {}, TokenBucket(90, 20)

    def admit(req, svc):
        ip, acct, valid, trusted = req.meta
        now, bot = w.sim.now, req.cls == "bot"
        if not bot:
            st["legit_total"] += 1
        if m in ("account_lockout", "layered") and st["locked"].get(acct, -1) > now:
            if m == "account_lockout" or not trusted:
                if not bot:
                    st["legit_locked"] += 1
                return False
        if m == "layered" and st["ipblock"].get(ip, -1) > now:
            return False
        if m in ("per_ip_1rps", "layered"):
            b = ipb.get(ip) or ipb.setdefault(ip, TokenBucket(1.0, 5))
            if not b.allow(now):
                return False
        if m == "global_90rps" and not gb.allow(now):
            return False
        if bot:
            st["bot_admitted"] = st.get("bot_admitted", 0) + 1
        if not valid and m in ("account_lockout", "layered"):
            f = st["fails"][acct] = st["fails"].get(acct, 0) + 1
            if f >= 5:
                st["locked"][acct], st["fails"][acct] = now + 60, 0
        if m == "layered":
            n = st["ipn"][ip] = st["ipn"].get(ip, 0) + 1
            f = st["ipf"][ip] = st["ipf"].get(ip, 0) + (0 if valid else 1)
            if n >= 20 and f / n > 0.9:
                st["ipblock"][ip] = now + 300
        return True
    s.admit = admit
    cl = w.client(s.submit, timeout=2.0)
    fl, fb = ReqFactory(classes=[("legit", 1, 1)], seed=seed), ReqFactory(classes=[("bot", 1, 2)], seed=seed + 1)

    def fire_legit():
        r = fl.make(w.sim.now)
        r.meta = (rng.randrange(100), rng.randrange(1000), rng.random() > 0.08, True)
        cl.call(r)

    def bot_done(req, outcome, lat):                    # an attempt only "counts" if the login service actually verified it
        if outcome == "ok":
            st["bot"] += 1
            st["bot_valid"] += req.meta[2]

    def fire_bot():
        r = fb.make(w.sim.now)
        r.meta = (1000 + rng.randrange(400), rng.randrange(1000), rng.random() < 0.003, False)
        cl.call(r, bot_done)
    OpenLoop(w.sim, constant(30), fire_legit, D, True, seed).start()
    OpenLoop(w.sim, constant(300), fire_bot, D, True, seed + 99).start()
    w.run()
    ok, p99 = _cls(w, "legit")
    return w.result(extra={"legit_ok_pct": ok, "legit_p99_ms": p99, "bot_processed_rps": st["bot"] / D, "bot_admitted_rps": st.get("bot_admitted", 0) / D, "compromised_accounts": float(st["bot_valid"]),
                           "legit_locked_pct": 100 * st["legit_locked"] / max(1, st["legit_total"])})


# ================================================================ S02 algorithmic-complexity DoS
@experiment("S02", 7, "Algorithmic-complexity DoS (expensive GraphQL-style queries): request-count vs cost-based limiting",
            "A client sending few but very expensive requests is invisible to request-rate limits; limiting by *cost units* (and rejecting over-complex queries) protects other tenants.",
            "request-count limit: legit still starved; cost-based limit + max-complexity cap: legit ≈100%.",
            lambda c: [{"name": n, "m": n} for n in ("none", "rps_limit_25_per_client", "cost_limit_40_units_per_client", "cost_limit+max_complexity_10")],
            primary=("legit_ok_pct", "legit_p99_ms", "attacker_cost_share_pct"), plots=("p99_ms",),
            verify=lambda a: [chk("request-count limiting does not help (|Δ| < 5 pts vs no limit)", abs(g(a, "rps_limit_25_per_client", "legit_ok_pct") - g(a, "none", "legit_ok_pct")) < 5, f"{g(a,'rps_limit_25_per_client','legit_ok_pct'):.0f}% vs {g(a,'none','legit_ok_pct'):.0f}%"),
                              chk("cost-based limiting restores service (>95% and ≥10 pts better)", g(a, "cost_limit_40_units_per_client", "legit_ok_pct") > max(95, g(a, "none", "legit_ok_pct") + 10), f"{g(a,'cost_limit_40_units_per_client','legit_ok_pct'):.0f}%"),
                              chk("max-complexity cap also OK (>95%)", g(a, "cost_limit+max_complexity_10", "legit_ok_pct") > 95, "")])
def s02(v, seed, ctx):
    """Capacity 500 cost-units/s. 20 legit clients × 20 rps × cost 1 = 400 u/s. Attacker: 8 rps × cost 40 = 320 u/s (only 2% of requests, 44% of load)."""
    D, m = ctx.d(120), v["m"]
    cap = {"rps_limit_25_per_client": lambda: token_admit(25, 10, key=lambda r: r.tenant),
           "cost_limit_40_units_per_client": lambda: token_admit(40, 40, key=lambda r: r.tenant, cost_aware=True),
           "cost_limit+max_complexity_10": lambda: token_admit(40, 40, key=lambda r: r.tenant, cost_aware=True)}.get(m)
    base = cap() if cap else None
    if m == "cost_limit+max_complexity_10":
        inner = base
        adm = lambda req, svc: req.cost <= 10 and inner(req, svc)
        adm.sim = None
    else:
        adm = base
    w, s = api_world(seed, D, workers=WORKERS, svc=exp_dist(), qcap=100, admit=adm)
    if base is not None:
        base.sim = w.sim
    cl = w.client(s.submit, timeout=1.0)
    legit = ReqFactory(classes=[("legit", 1, 1)], tenants=[(f"c{i}", 1) for i in range(20)], seed=seed)
    bot = ReqFactory(classes=[("attacker", 1, 2)], tenants=[("evil", 1)], size=40.0, seed=seed)
    OpenLoop(w.sim, constant(400), lambda: cl.call(legit.make(w.sim.now)), D, True, seed).start()
    OpenLoop(w.sim, constant(8), lambda: cl.call(bot.make(w.sim.now)), D, True, seed + 5).start()
    w.run()
    ok, p99 = _cls(w, "legit")
    return w.result(extra={"legit_ok_pct": ok, "legit_p99_ms": p99, "attacker_cost_share_pct": 100 * 320 / 720})


# ================================================================ S03 slowloris
@experiment("S03", 7, "Slowloris-style connection exhaustion: header timeouts, per-IP caps, async front-ends",
            "A handful of slow clients can pin a fixed pool of connection slots; short server-side read timeouts, per-IP connection caps or an event-driven front-end with a large slot budget neutralise it.",
            "no defence: legit starved; each defence restores legit >95%; timeout shortens attacker slot occupancy.",
            lambda c: [{"name": n, "m": n} for n in ("no_defence", "read_timeout_5s", "read_timeout_1s", "per_ip_conn_cap_5", "async_frontend_10k_slots")],
            primary=("legit_ok_pct", "legit_p99_ms", "util_pct"), plots=("util", "p99_ms"),
            verify=lambda a: [chk("undefended pool is starved (<50% legit)", g(a, "no_defence", "legit_ok_pct") < 50, f"{g(a,'no_defence','legit_ok_pct'):.0f}%"),
                              chk("5 s read-timeout restores legit service (>95%)", g(a, "read_timeout_5s", "legit_ok_pct") > 95, ""),
                              chk("per-IP cap and async front-end also work (>90%)", min(g(a, "per_ip_conn_cap_5", "legit_ok_pct"), g(a, "async_frontend_10k_slots", "legit_ok_pct")) > 90, "")])
def s03(v, seed, ctx):
    """200 connection slots. Legit: 100 rps × 20 ms. Attacker: 20 new conns/s from 30 IPs, each held ~30 s."""
    D, m = ctx.d(120), v["m"]
    slots = 10000 if m.startswith("async") else 200
    w, s = api_world(seed, D, workers=slots, svc=exp_dist(), qcap=100)
    inflight, rng = {}, random.Random(seed)

    def target(req, cb):
        if req.cls == "bot":
            if m.startswith("read_timeout"):
                req.cost = min(req.cost, (5.0 if m.endswith("5s") else 1.0) / SVC_MEAN)
            ip = req.meta
            if m == "per_ip_conn_cap_5":
                if inflight.get(ip, 0) >= 5:
                    return w.sim.after(0, cb, req, "rejected")
                inflight[ip] = inflight.get(ip, 0) + 1
                return s.submit(req, lambda r, st: (inflight.__setitem__(ip, inflight[ip] - 1), cb(r, st)))
        s.submit(req, cb)
    cl = w.client(target, timeout=1.0)
    clb = w.client(target)                       # attackers never time out on their side
    fl, fb = ReqFactory(classes=[("legit", 1, 1)], seed=seed), ReqFactory(classes=[("bot", 1, 2)], size=30.0 / SVC_MEAN, seed=seed)

    def fire_bot():
        r = fb.make(w.sim.now)
        r.meta = rng.randrange(30)
        clb.call(r)
    OpenLoop(w.sim, constant(100), lambda: cl.call(fl.make(w.sim.now)), D, True, seed).start()
    OpenLoop(w.sim, constant(20), fire_bot, D, True, seed + 7).start()
    w.run()
    ok, p99 = _cls(w, "legit")
    return w.result(extra={"legit_ok_pct": ok, "legit_p99_ms": p99})


# ================================================================ S04 cache busting
@experiment("S04", 7, "Cache-busting attack (random query params): cache-key normalisation and miss-rate limiting",
            "Appending unique junk parameters defeats the cache and routes attacker traffic to the database; canonicalising cache keys (ignore unknown params) or limiting uncached requests per client removes the amplification.",
            "none: DB saturated, legit hit hard; normalise_keys: attacker collapses to one cached key; miss-limit: bounds DB load.",
            lambda c: [{"name": n, "m": n} for n in ("no_protection", "normalise_cache_keys", "limit_misses_per_client_20rps", "both")],
            primary=("legit_ok_pct", "db_rps", "legit_p99_ms"), plots=("queue", "p99_ms"),
            verify=lambda a: [chk("attack overloads the DB (≥1.5× capacity) and hurts legit users (<90%)", g(a, "no_protection", "db_rps") > 750 and g(a, "no_protection", "legit_ok_pct") < 90, f"DB {g(a,'no_protection','db_rps'):.0f} rps vs 500 capacity; legit {g(a,'no_protection','legit_ok_pct'):.0f}%"),
                              chk("normalising keys restores service (>95%)", g(a, "normalise_cache_keys", "legit_ok_pct") > 95, ""),
                              chk("DB load collapses with normalisation (<½)", g(a, "normalise_cache_keys", "db_rps") < 0.5 * g(a, "no_protection", "db_rps"), "")])
def s04(v, seed, ctx):
    D, m = ctx.d(120), v["m"]
    N, cdf = 20000, _zipf_cdf(20000)
    w = World(seed, D)
    db = w.service("db", workers=10, svc=exp_dist(), qcap=100)
    app = w.service("app", main=True, workers=300, svc=0.002)
    cache, rng, missb = OrderedDict(), w.sim.rng, {}

    def handler(req, done):
        if req.cls == "bot":
            k = "BOT_X" if m in ("normalise_cache_keys", "both") else ("bust", req.id)
        else:
            k = bisect.bisect_left(cdf, rng.random() * cdf[-1])
        if k in cache:
            cache.move_to_end(k)
            return done("ok")
        if m in ("limit_misses_per_client_20rps", "both"):
            b = missb.get(req.tenant) or missb.setdefault(req.tenant, TokenBucket(20, 20))
            if not b.allow(w.sim.now):
                return done("error")

        def back(r, st):
            if st == "ok":
                cache[k] = 1
                if len(cache) > 4000:
                    cache.popitem(last=False)
            done(st)
        db.submit(Req(0, w.sim.now), back)
    app.handler = handler
    cl = w.client(app.submit, timeout=1.0)
    fl = ReqFactory(classes=[("legit", 1, 1)], tenants=[(f"u{i}", 1) for i in range(50)], seed=seed)
    fb = ReqFactory(classes=[("bot", 1, 2)], tenants=[("scraper", 1)], seed=seed)
    OpenLoop(w.sim, constant(400), lambda: cl.call(fl.make(w.sim.now)), D, True, seed).start()
    OpenLoop(w.sim, constant(650), lambda: cl.call(fb.make(w.sim.now)), D, True, seed + 3).start()
    w.run()
    ok, p99 = _cls(w, "legit")
    r = w.result(extra={"legit_ok_pct": ok, "legit_p99_ms": p99, "db_rps": w.m.tot["db.arr"] / D})
    r.series["queue"] = w.m.gseries("q.db", w.nbins())
    return r


# ================================================================ S05 enumeration / BOLA
@experiment("S05", 7, "Object-ID enumeration (BOLA/IDOR) — defence-in-depth vs root-cause fix",
            "Rate limits and anomaly detection only *slow* an enumeration attack (records leak until detection); only the root-cause authorisation check reduces leakage to zero.",
            "exposed records: none ≫ rate_limit > sequential_detector ≫ object_authz (=0).",
            lambda c: [{"name": n, "m": n} for n in ("no_controls", "rate_limit_20rps_per_token", "sequential_id_detector_blocks_after_25", "object_level_authz")],
            primary=("records_exposed", "attacker_requests", "detect_time_s"), plots=("exposed_cum",), kind="analytic",
            verify=lambda a: [chk("rate limit leaks less than no controls", g(a, "rate_limit_20rps_per_token", "records_exposed") < 0.2 * g(a, "no_controls", "records_exposed"), ""),
                              chk("sequential detector leaks ≤ 100 records", g(a, "sequential_id_detector_blocks_after_25", "records_exposed") <= 100, f"{g(a,'sequential_id_detector_blocks_after_25','records_exposed'):.0f}"),
                              chk("object-level authorisation leaks 0 (root cause)", g(a, "object_level_authz", "records_exposed") == 0, "")])
def s05(v, seed, ctx):
    """Attacker holds one valid token and walks /api/items/{id} sequentially at 200 req/s for 120 s. 80% of ids exist, none belong to the attacker."""
    from ..registry import Result
    rng, D, m = random.Random(seed), 120, v["m"]
    exposed, reqs, cum, detect = 0, 0, [], float("inf")
    tb = TokenBucket(20, 20)
    seq_run, last_id, blocked = 0, -1, False
    t, i = 0.0, rng.randrange(1000)
    while t < D:
        t += rng.expovariate(200)
        i += 1
        reqs += 1
        if m == "rate_limit_20rps_per_token" and not tb.allow(t):
            continue
        if m == "sequential_id_detector_blocks_after_25":
            seq_run = seq_run + 1 if i == last_id + 1 else 1
            last_id = i
            if seq_run >= 25 and not blocked:
                blocked, detect = True, t
            if blocked:
                continue
        if m == "object_level_authz":
            continue                                       # 403: object not owned by token
        if rng.random() < 0.8:
            exposed += 1
        if int(t) >= len(cum):
            cum.append(exposed)
    while len(cum) < D:
        cum.append(exposed)
    return Result({"records_exposed": float(exposed), "attacker_requests": float(reqs), "detect_time_s": detect}, {"exposed_cum": cum})


# ================================================================ S06 synchronized retry herd
@experiment("S06", 7, "Rate-limit window herd: naive Retry-After alignment vs jittered Retry-After",
            "When every throttled client retries exactly at the next window boundary, rejected load re-arrives as a synchronized burst, wasting the new window's quota on stale requests; adding jitter to Retry-After spreads it out.",
            "aligned retries: higher peak-to-mean attempt rate and lower success than jittered; both worse than ideal.",
            lambda c: [{"name": "retry_aligned_to_window", "k": "aligned"}, {"name": "retry_aligned+jitter", "k": "aligned_jitter"}, {"name": "retry_expjit", "k": "expjit"}],
            primary=("ok_pct", "peak_to_mean_attempts", "p99_ms"), plots=("attempts_rps", "ok_rps"),
            verify=lambda a: [chk("aligned retries are burstier (peak/mean higher)", g(a, "retry_aligned_to_window", "peak_to_mean_attempts") > g(a, "retry_aligned+jitter", "peak_to_mean_attempts"),
                                  f"{g(a,'retry_aligned_to_window','peak_to_mean_attempts'):.2f} vs {g(a,'retry_aligned+jitter','peak_to_mean_attempts'):.2f}"),
                              chk("jitter does not lose success", g(a, "retry_aligned+jitter", "ok_pct") >= g(a, "retry_aligned_to_window", "ok_pct") - 1, "")])
def s06(v, seed, ctx):
    """Fixed-window limiter: 300 requests per 1 s window. Offered 420 rps Poisson; clients retry up to 6 times."""
    D = ctx.d(120, lo=60)
    cnt = {}

    def adm(req, svc):
        wdw = int(w.sim.now)
        cnt[wdw] = cnt.get(wdw, 0) + 1
        return cnt[wdw] <= 300
    w, s = api_world(seed, D, workers=50, svc=0.005, qcap=50, admit=adm, bin_s=0.1)
    w.open(constant(420), w.client(s.submit, timeout=3.0, retry=RetryPolicy(v["k"], 7, base=0.1, cap=3.0)))
    w.run()
    r = w.result()
    att = r.series["attempts_rps"]
    r.scalars["peak_to_mean_attempts"] = max(att) / (sum(att) / len(att))
    return r


# ================================================================ S07 fail-open vs fail-closed
@experiment("S07", 7, "AuthN dependency outage: fail-closed vs fail-open vs local token verification",
            "When the identity provider degrades, fail-closed protects security but destroys availability; fail-open keeps the lights on but accepts unauthenticated calls; verifying signed tokens locally (cached keys) gives both — at the cost of revocation lag.",
            "fail_closed: legit availability collapses during the IdP incident; fail_open: unauthorised requests accepted; local_jwt: ≈100% availability and only revoked-token leakage.",
            lambda c: [{"name": "fail_closed", "m": "closed"}, {"name": "fail_open", "m": "open"}, {"name": "local_jwt_verification", "m": "local"}],
            primary=("win_ok_pct", "legit_ok_pct", "unauthorised_accepted", "p99_ms"), plots=("ok_rps", "p99_ms"),
            verify=lambda a: [chk("fail-closed loses availability inside the IdP-incident window (<70%)", g(a, "fail_closed", "win_ok_pct") < 70, f"{g(a,'fail_closed','win_ok_pct'):.0f}% in window ({g(a,'fail_closed','legit_ok_pct'):.0f}% whole-run, diluted by run length)"),
                              chk("fail-open leaks the most unauthorised requests", g(a, "fail_open", "unauthorised_accepted") > 5 * max(1, g(a, "local_jwt_verification", "unauthorised_accepted")),
                                  f"{g(a,'fail_open','unauthorised_accepted'):.0f} vs {g(a,'local_jwt_verification','unauthorised_accepted'):.0f}"),
                              chk("local verification: availability >95% inside the window", g(a, "local_jwt_verification", "win_ok_pct") > 95, "")])
def s07(v, seed, ctx):
    D, t1, t2, m = ctx.d(180, lo=120), 40.0, 100.0, v["m"]
    w = World(seed, D)
    auth = w.service("auth", workers=20, svc={"type": "exp", "mean": 0.010})
    api = w.service("api", main=True, workers=100, svc=0.005)
    w.sim.at(t1, setattr, auth, "speed", 0.02)           # IdP 50× slower
    w.sim.at(t2, setattr, auth, "speed", 1.0)
    from ..resilience import Client
    from ..metrics import Metrics
    ac = Client(w.sim, Metrics(per_bin_latency=False), auth.submit, timeout=0.1)
    leak = [0]
    rng = random.Random(seed)

    def handler(req, done):
        bad = req.cls == "attacker"
        if m == "local":
            if bad and rng.random() < 0.02:               # revoked-but-signed tokens still pass until TTL
                leak[0] += 1
            return done("error" if bad and False else "ok")
        ac.call(Req(0, w.sim.now), lambda r, o, l: _after(o, bad, done))

    def _after(o, bad, done):
        if o == "ok":
            return done("error" if bad else "ok")           # IdP answered: invalid token rejected
        if m == "open":
            leak[0] += bad
            return done("ok")
        done("error")                                       # fail closed
    api.handler = handler
    cl = w.client(api.submit, timeout=1.0)
    fl = ReqFactory(classes=[("legit", 0.95, 1), ("attacker", 0.05, 2)], seed=seed)
    w.open(constant(300), cl, fl)
    w.run()
    ok, p99 = _cls(w, "legit")
    return w.result(extra={"legit_ok_pct": ok, "legit_p99_ms": p99, "unauthorised_accepted": float(leak[0])},
                    markers=[(t1, "IdP degrades"), (t2, "IdP healthy")], window=(t1, t2))
