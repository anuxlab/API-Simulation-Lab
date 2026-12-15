# P01-vulnerable — defensive probe, vulnerable mode

**7 of 8 checks found a weakness.** Target: the local mock API only.

| result | check | OWASP API Top 10 (2023) | evidence | remediation |
|---|---|---|---|---|
| ⚠️ WEAK | `missing_authentication` | API2:2023 Broken Authentication | GET /api/items/3 without credentials -> HTTP 200 | Require a valid token on every object endpoint |
| ⚠️ WEAK | `broken_object_level_authorization` | API1:2023 BOLA | user1 reading user5's object -> HTTP 200 | Check object ownership server-side on every access |
| ⚠️ WEAK | `no_login_lockout` | API2:2023 Broken Authentication | 20 wrong passwords -> [401] | Throttle/lock after repeated failures; add per-account + per-IP limits |
| ✅ ok | `no_rate_limit` | API4:2023 Unrestricted Resource Consumption | 150 rapid requests -> 96 x 429 (the endpoint is rate-limited by design; expect 429s) | Apply a rate limit with 429 + Retry-After |
| ⚠️ WEAK | `oversized_payload_accepted` | API4:2023 Unrestricted Resource Consumption | POST 2 MiB -> HTTP 200 | Enforce a maximum body size (413) |
| ⚠️ WEAK | `verbose_error_leak` | API8:2023 Security Misconfiguration | GET /api/boom -> HTTP 500, stack trace/secret in body: True | Return generic errors; log details server-side |
| ⚠️ WEAK | `missing_security_headers` | API8:2023 Security Misconfiguration | headers present: [] | Send X-Content-Type-Options: nosniff and Cache-Control: no-store |
| ⚠️ WEAK | `server_banner_disclosure` | API8:2023 Security Misconfiguration | Server: 'mock-api/1.0 (python)' | Remove/obscure the Server header |
