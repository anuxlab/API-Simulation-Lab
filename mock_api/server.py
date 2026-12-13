#!/usr/bin/env python3
"""Mock API with real, injectable production bottlenecks (stdlib only). Runs on a GitHub runner next to the load generator.

  python mock_api/server.py --port 8080 --workers 8 --service-ms 20 --max-queue 64 [--secure 1]

Capacity model (what the simulator's E34 digital twin predicts):
  * `workers` concurrent request slots (semaphore); each request sleeps ~Exp(service_ms) while holding a slot.
  * at most `max_queue` requests may wait for a slot; beyond that the server answers 503 immediately.
Endpoints:
  GET  /health                       liveness
  GET  /api/work                     the capacity-limited endpoint used for load sweeps
  GET  /api/flaky?p=0.2              random 500s
  GET  /api/limited                  token bucket 50 rps -> 429 + Retry-After
  GET  /api/items/<id>               object fetch   (secure mode: requires Bearer token and ownership => no BOLA)
  POST /api/login                    {"user","password"} (secure mode: lockout after 5 failures)
  POST /api/echo                     echoes body    (secure mode: 413 above 64 KiB)
  GET  /api/boom                     raises an error (vulnerable mode leaks a stack trace)
  GET  /metrics                      JSON counters
The VULNERABLE mode (default) exists ONLY so the defensive probe in security/probe.py has something to find. Never expose it.
"""
import argparse
import json
import random
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CFG = {}
ST = {"lock": threading.Lock(), "waiting": 0, "inflight": 0, "served": 0, "rej503": 0, "rej429": 0, "err500": 0,
      "tokens": 50.0, "tok_t": time.time(), "fails": {}, "locked": {}}
SEM = None


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "mock"
    sys_version = ""

    def log_message(self, *a):
        pass

    def version_string(self):
        return "mock-api/1.0 (python)" if not CFG["secure"] else "api"

    def _send(self, code, obj, headers=None):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        if CFG["secure"]:
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _user(self):
        a = self.headers.get("Authorization", "")
        return a[7:] if a.startswith("Bearer ") else None

    def _work(self):
        with ST["lock"]:
            if ST["waiting"] >= CFG["max_queue"]:
                ST["rej503"] += 1
                return False
            ST["waiting"] += 1
        SEM.acquire()
        with ST["lock"]:
            ST["waiting"] -= 1
            ST["inflight"] += 1
        try:
            time.sleep(random.expovariate(1.0 / (CFG["service_ms"] / 1000.0)))
        finally:
            SEM.release()
            with ST["lock"]:
                ST["inflight"] -= 1
                ST["served"] += 1
        return True

    def do_GET(self):
        p = self.path.split("?")[0]
        q = dict(kv.split("=", 1) for kv in self.path.split("?")[1].split("&")) if "?" in self.path else {}
        try:
            if p == "/health":
                return self._send(200, {"ok": True})
            if p == "/metrics":
                with ST["lock"]:
                    return self._send(200, {k: v for k, v in ST.items() if k in ("waiting", "inflight", "served", "rej503", "rej429", "err500")})
            if p == "/api/work":
                return self._send(200, {"ok": True}) if self._work() else self._send(503, {"error": "overloaded"}, {"Retry-After": "1"})
            if p == "/api/flaky":
                if random.random() < float(q.get("p", "0.2")):
                    ST["err500"] += 1
                    return self._send(500, {"error": "boom"})
                return self._send(200, {"ok": True})
            if p == "/api/limited":
                with ST["lock"]:
                    now = time.time()
                    ST["tokens"] = min(50.0, ST["tokens"] + (now - ST["tok_t"]) * 50.0)
                    ST["tok_t"] = now
                    ok = ST["tokens"] >= 1
                    ST["tokens"] -= 1 if ok else 0
                    if not ok:
                        ST["rej429"] += 1
                return self._send(200, {"ok": True}) if ok else self._send(429, {"error": "rate limited"}, {"Retry-After": "1"})
            if p.startswith("/api/items/"):
                iid = int(p.rsplit("/", 1)[1])
                owner = f"user{iid % 10}"
                if CFG["secure"]:
                    u = self._user()
                    if not u:
                        return self._send(401, {"error": "unauthenticated"})
                    if u != owner:
                        return self._send(403, {"error": "forbidden"})
                return self._send(200, {"id": iid, "owner": owner, "secret": f"record-{iid}"})
            if p == "/api/boom":
                raise RuntimeError("database password=hunter2 at 10.0.0.5")
            return self._send(404, {"error": "not found"})
        except Exception:
            ST["err500"] += 1
            if CFG["secure"]:
                return self._send(500, {"error": "internal error"})
            return self._send(500, {"error": "internal error", "debug": traceback.format_exc()})

    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        if CFG["secure"] and n > 64 * 1024:
            self.rfile.read(min(n, 1 << 20))
            return self._send(413, {"error": "payload too large"})
        body = self.rfile.read(n) if n else b""
        if self.path == "/api/echo":
            return self._send(200, {"bytes": len(body)})
        if self.path == "/api/login":
            try:
                d = json.loads(body or b"{}")
            except Exception:
                return self._send(400, {"error": "bad json"})
            u = d.get("user", "")
            now = time.time()
            if CFG["secure"] and ST["locked"].get(u, 0) > now:
                ST["rej429"] += 1
                return self._send(429, {"error": "locked"}, {"Retry-After": "60"})
            if d.get("password") == "correct-horse":
                return self._send(200, {"token": u})
            if CFG["secure"]:
                ST["fails"][u] = ST["fails"].get(u, 0) + 1
                if ST["fails"][u] >= 5:
                    ST["locked"][u], ST["fails"][u] = now + 60, 0
            return self._send(401, {"error": "invalid credentials"})
        return self._send(404, {"error": "not found"})


def main():
    global SEM
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--service-ms", type=float, default=20.0)
    ap.add_argument("--max-queue", type=int, default=64)
    ap.add_argument("--secure", type=int, default=0)
    a = ap.parse_args()
    CFG.update(workers=a.workers, service_ms=a.service_ms, max_queue=a.max_queue, secure=bool(a.secure))
    SEM = threading.Semaphore(a.workers)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), H)
    srv.daemon_threads = True
    srv.request_queue_size = 1024
    print(f"mock-api on 127.0.0.1:{a.port} workers={a.workers} service_ms={a.service_ms} max_queue={a.max_queue} secure={a.secure}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
