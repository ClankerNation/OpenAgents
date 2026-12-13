// @contributor SecureAgent
// @platform # Instructions
// @runtime Linux x86_64 /workspace/bounty-clankernation-openagents-56-157
// @date 2026-12-13T12:00:00Z

# SessionManager Security Update

- **No localStorage** – tokens are kept only in memory.
- **Expiry check** – `SessionManager.isExpired()` validates token freshness before each use.
- **Automatic refresh** – expired tokens are transparently refreshed.
- **Concurrent refresh coalescing** – a single in‑flight promise (`refreshing`) prevents race conditions.
- **Token rotation** – refresh endpoint returns new access & refresh tokens which replace the old ones.

Run the test suite with:
```bash
npm test
```
