# Rate limiting

`RateLimitMiddleware` guards every route except `/health`.

## Behaviour

- Client identity: connection address. `X-Forwarded-For` is honoured only when the direct peer matches `TRUSTED_PROXIES` (CIDR or exact peer name); the right-most hop is used.
- Sliding window: counters are per-second buckets stored in SQLite and summed over the trailing window, so boundary bursts do not get a second budget.
- Persistence: `RATE_LIMIT_DB` (default `.ratelimit.db`); limits survive restarts.
- Per-endpoint limits: built-in defaults for `/api/auth` (10/60), `/api/payments` (30/60), `/api/agents` (60/60); override or extend with `RATE_LIMIT_ENDPOINTS` (`{"<prefix>": "<n>/<seconds>"}`). Longest prefix wins, `RATE_LIMIT_DEFAULT` is the fallback.
- Responses carry `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`; 429 also carries `Retry-After`, `limit` and `window_seconds`.

## Env

| var | default | meaning |
|---|---|---|
| `RATE_LIMIT_DEFAULT` | `100/60` | fallback rule |
| `RATE_LIMIT_ENDPOINTS` | `{}` | prefix → rule JSON |
| `TRUSTED_PROXIES` | empty | peers allowed to set XFF |
| `RATE_LIMIT_DB` | `.ratelimit.db` | SQLite path (`:memory:` in tests) |
