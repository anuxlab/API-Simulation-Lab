#!/usr/bin/env python3
"""Defensive API security probe for the *local mock API* (stdlib only). Each check returns whether a weakness is PRESENT.
Intended workflow: run against the deliberately-vulnerable mode (expect findings) and the secure mode (expect none)."""
import argparse
import http.client
import json
import os
import time
from urllib.parse import urlparse

CHECKS = []


def check(name, owasp, fix):
    def deco(fn):
        CHECKS.append((name, owasp, fix, fn))
        return fn
    return deco


class C:
    def __init__(self, url):
        u = urlparse(url)
        self.h, self.p = u.hostname, u.port

    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection(self.h, self.p, timeout=10)
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse()
        data = r.read()
        hd = {k.lower(): v for k, v in r.getheaders()}
        c.close()
        return r.status, hd, data


@check("missing_authentication", "API2:2023 Broken Authentication", "Require a valid token on every object endpoint")
def t_noauth(c):
    s, _, _ = c.req("GET", "/api/items/3")
    return s == 200, f"GET /api/items/3 without credentials -> HTTP {s}"


@check("broken_object_level_authorization", "API1:2023 BOLA", "Check object ownership server-side on every access")
def t_bola(c):
    s, _, b = c.req("GET", "/api/items/5", headers={"Authorization": "Bearer user1"})   # item 5 belongs to user5
    return s == 200, f"user1 reading user5's object -> HTTP {s}"


@check("no_login_lockout", "API2:2023 Broken Authentication", "Throttle/lock after repeated failures; add per-account + per-IP limits")
def t_brute(c):
    codes = [c.req("POST", "/api/login", json.dumps({"user": "victim", "password": f"guess{i}"}), {"Content-Type": "application/json"})[0] for i in range(20)]
    return 429 not in codes, f"20 wrong passwords -> {sorted(set(codes))}"


@check("no_rate_limit", "API4:2023 Unrestricted Resource Consumption", "Apply a rate limit with 429 + Retry-After")
def t_rate(c):
    codes = [c.req("GET", "/api/limited")[0] for _ in range(150)]
    n429 = codes.count(429)
    return False if n429 > 0 else True, f"150 rapid requests -> {n429} x 429 (the endpoint is rate-limited by design; expect 429s)"


@check("oversized_payload_accepted", "API4:2023 Unrestricted Resource Consumption", "Enforce a maximum body size (413)")
def t_big(c):
    s, _, _ = c.req("POST", "/api/echo", b"A" * (2 * 1024 * 1024), {"Content-Type": "application/octet-stream"})
    return s == 200, f"POST 2 MiB -> HTTP {s}"


@check("verbose_error_leak", "API8:2023 Security Misconfiguration", "Return generic errors; log details server-side")
def t_err(c):
    s, _, b = c.req("GET", "/api/boom")
    leaked = b"Traceback" in b or b"hunter2" in b
    return leaked, f"GET /api/boom -> HTTP {s}, stack trace/secret in body: {leaked}"


@check("missing_security_headers", "API8:2023 Security Misconfiguration", "Send X-Content-Type-Options: nosniff and Cache-Control: no-store")
def t_hdr(c):
    _, h, _ = c.req("GET", "/health")
    return "x-content-type-options" not in h, f"headers present: {sorted(k for k in h if k.startswith(('x-', 'cache')))}"


@check("server_banner_disclosure", "API8:2023 Security Misconfiguration", "Remove/obscure the Server header")
def t_banner(c):
    _, h, _ = c.req("GET", "/health")
    sv = h.get("server", "")
    return "python" in sv.lower() or "mock" in sv.lower(), f"Server: {sv!r}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--mode", required=True, choices=["vulnerable", "secure"])
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    c = C(a.url)
    os.makedirs(a.out, exist_ok=True)
    rows = []
    for name, owasp, fix, fn in CHECKS:
        t0 = time.time()
        weak, ev = fn(c)
        rows.append({"check": name, "owasp": owasp, "weakness_present": bool(weak), "evidence": ev, "remediation": fix, "ms": round(1000 * (time.time() - t0))})
        print(("WEAK " if weak else "ok   "), name, "|", ev, flush=True)
    found = [r for r in rows if r["weakness_present"]]
    expected = a.mode == "vulnerable"
    verd = [{"check": f"{a.mode} mode behaves as designed: " + ("all 7 planted weaknesses detected" if expected else "no weaknesses detected"),
             "pass": (len(found) >= 7) if expected else (len(found) == 0), "detail": f"{len(found)}/{len(rows)} weaknesses present"}]
    eid = f"P01-{a.mode}"
    json.dump({"experiment": eid, "title": f"Defensive security probe of the mock API ({a.mode} mode)", "level": 10, "scale": "probe", "seeds": 1, "git_sha": os.environ.get("GITHUB_SHA", "local")[:12],
               "wall_s": round(sum(r["ms"] for r in rows) / 1000, 2), "verdicts": verd, "aggregate": {}, "findings": rows}, open(os.path.join(a.out, "summary.json"), "w"), indent=2)
    L = [f"# {eid} — defensive probe, {a.mode} mode", "", f"**{len(found)} of {len(rows)} checks found a weakness.** Target: the local mock API only.", "",
         "| result | check | OWASP API Top 10 (2023) | evidence | remediation |", "|---|---|---|---|---|"]
    L += [f"| {'⚠️ WEAK' if r['weakness_present'] else '✅ ok'} | `{r['check']}` | {r['owasp']} | {r['evidence']} | {r['remediation']} |" for r in rows]
    open(os.path.join(a.out, "report.md"), "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
