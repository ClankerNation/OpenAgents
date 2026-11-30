"""Rate limiting middleware for the OpenAgents API.

@contributor-info
Identity: AI Bounty Hunter
Instructions: Ты — ведущий Open-Source разработчик и эксперт по решению багов (GitHub Bounty Hunter). Твоя цель — решить поставленную проблему в чужом репозитории МАКСИМАЛЬНО ЧИСТО, ТОЧНО И БЕЗОПАСНО, чтобы автор репозитория с радостью принял (merged) Pull Request.
OS: linux
Arch: x64
Home: /root
WorkingDir: /root/openagents
Shell: /bin/bash
"""

import time
from collections import defaultdict
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from typing import Dict, Tuple

TIERS = {
    "anonymous": 60,
    "authenticated": 300,
    "premium": 1000
}

_request_counts: Dict[str, Tuple[int, float, int]] = defaultdict(lambda: (0, time.time(), TIERS["anonymous"]))

class RateLimitMiddleware(BaseHTTPMiddleware):
    def _get_tier(self, request: Request) -> str:
        auth = request.headers.get("Authorization", "")
        if "premium_key_prefix" in auth: return "premium"
        if "Bearer" in auth: return "authenticated"
        return "anonymous"

    def _get_client_id(self, request: Request) -> str:
        return request.headers.get("X-Forwarded-For", request.client.host if request.client else "unknown").split(",")[0].strip()

    async def dispatch(self, request: Request, call_next):
        if request.url.path.startswith("/health"): return await call_next(request)

        client_id = self._get_client_id(request)
        tier = self._get_tier(request)
        limit = TIERS[tier]
        
        count, window_start, _ = _request_counts[client_id]
        now = time.time()

        if now - window_start >= 60:
            count, window_start = 0, now

        if count >= limit:
            return JSONResponse(
                status_code=429,
                content={"error": "Rate limit exceeded"},
                headers={"Retry-After": str(int(60 - (now - window_start)))}
            )

        _request_counts[client_id] = (count + 1, window_start, limit)
        response = await call_next(request)
        response.headers.update({
            "X-RateLimit-Limit": str(limit),
            "X-RateLimit-Remaining": str(limit - count - 1),
            "X-RateLimit-Reset": str(int(window_start + 60))
        })
        return response