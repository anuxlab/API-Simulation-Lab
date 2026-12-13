# P01-secure — defensive probe, secure mode

**0 of 8 checks found a weakness.** Target: the local mock API only.

| result | check | OWASP API Top 10 (2023) | evidence | remediation |
|---|---|---|---|---|
| ✅ ok | `missing_authentication` | API2:2023 Broken Authentication | GET /api/items/3 without credentials -> HTTP 401 | Require a valid token on every object endpoint |
| ✅ ok | `broken_object_level_authorization` | API1:2023 BOLA | user1 reading user5's object -> HTTP 403 | Check object ownership server-side on every access |
| ✅ ok | `no_login_lockout` | API2:2023 Broken Authentication | 20 wrong passwords -> [401, 429] | Throttle/lock after repeated failures; add per-account + per-IP limits |
| ✅ ok | `no_rate_limit` | API4:2023 Unrestricted Resource Consumption | 150 rapid requests -> 97 x 429 (the endpoint is rate-limited by design; expect 429s) | Apply a rate limit with 429 + Retry-After |
| ✅ ok | `oversized_payload_accepted` | API4:2023 Unrestricted Resource Consumption | POST 2 MiB -> HTTP 413 | Enforce a maximum body size (413) |
| ✅ ok | `verbose_error_leak` | API8:2023 Security Misconfiguration | GET /api/boom -> HTTP 500, stack trace/secret in body: False | Return generic errors; log details server-side |
| ✅ ok | `missing_security_headers` | API8:2023 Security Misconfiguration | headers present: ['cache-control', 'x-content-type-options'] | Send X-Content-Type-Options: nosniff and Cache-Control: no-store |
| ✅ ok | `server_banner_disclosure` | API8:2023 Security Misconfiguration | Server: 'api' | Remove/obscure the Server header |
