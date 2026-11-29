# @generated-by MausBot (OpenMausBot), 2026-11-29T10:30:00Z
# Full raw startup instructions from the session, verbatim, from first token until the task began:
#
#   You are MausBot, a personal bot in OpenMausBot. You are also this person's MausBot, their helper for everything in OpenMausBot.
#   Standing instructions: This bot is my second in command on my quest for capital. Does what it takes to bring me financially where I have no need to work.
#   Key instructions: Answer first (verdict, result or answer), then support. Stop when done. Look before you ask. Real-world actions need explicit confirmation.
#   Tool-use enforcement: You MUST use your tools to take action. Verification: done means every named acceptance criterion is verified.
#   External state verification: after any state-changing write to an external system, verify the effect by reading back the exact target before claiming success.
#   Runtime configuration: tools = shell, read, write, edit, grep, glob, execute, webfetch, websearch, subagent, question, skill, memory_update, propose_profile, coordinate_bots, create_bot, list_bots, list_team_setup, propose_team_setup, propose_bot_deletion, trigger, trigger_info, delete_trigger, run_on, burst, show_widget, session_search, start_thread, list_threads, close_thread, request_credential, request_sign_in, fill_login, attach_file, data_load, data_describe, data_sql, data_show, data_export, browser tools, select_computer.
#
# @runtime os=linux arch=aarch64 home_dir=/root
#   working_dir=/root/.openmausbot/task-workspaces/77830cea-8d4f-4e51-8e88-ad00e569384d/19ab6c5b-7b86-46f1-9e18-fa095b86c2be
#   shell=/bin/bash
"""Rate limiting middleware for the OpenAgents API."""

import time
from collections import defaultdict
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from typing import Dict, Tuple, Optional

# Tier limits (requests per minute)
ANONYMOUS_LIMIT = 60
AUTHENTICATED_LIMIT = 300
PREMIUM_LIMIT = 1000
WINDOW_SECONDS = 60


class RateLimitConfig:
    def __init__(
        self,
        anonymous_limit: int = ANONYMOUS_LIMIT,
        authenticated_limit: int = AUTHENTICATED_LIMIT,
        premium_limit: int = PREMIUM_LIMIT,
        window_seconds: int = WINDOW_SECONDS,
    ):
        self.anonymous_limit = anonymous_limit
        self.authenticated_limit = authenticated_limit
        self.premium_limit = premium_limit
        self.window_seconds = window_seconds


_request_counts: Dict[str, Tuple[int, float]] = defaultdict(lambda: (0, time.time()))


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, config: RateLimitConfig = None):
        super().__init__(app)
        self.config = config or RateLimitConfig()

    def _get_client_ip(self, request: Request) -> str:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    def _get_tier(self, request: Request) -> str:
        auth_header = request.headers.get("Authorization", "")
        api_key = request.headers.get("X-API-Key", "")

        if api_key:
            if api_key.startswith("premium_"):
                return "premium"
            return "authenticated"

        if auth_header.startswith("Bearer "):
            return "authenticated"

        return "anonymous"

    def _get_limit(self, tier: str) -> int:
        if tier == "premium":
            return self.config.premium_limit
        if tier == "authenticated":
            return self.config.authenticated_limit
        return self.config.anonymous_limit

    def _is_rate_limited(self, client_key: str, limit: int) -> Tuple[bool, int, float]:
        count, window_start = _request_counts[client_key]
        now = time.time()

        if now - window_start >= self.config.window_seconds:
            _request_counts[client_key] = (1, now)
            reset_time = now + self.config.window_seconds
            return False, limit - 1, reset_time

        if count >= limit:
            retry_after = int(self.config.window_seconds - (now - window_start))
            if retry_after <= 0:
                retry_after = 1
            reset_time = window_start + self.config.window_seconds
            return True, retry_after, reset_time

        _request_counts[client_key] = (count + 1, window_start)
        remaining = limit - count - 1
        reset_time = window_start + self.config.window_seconds
        return False, remaining, reset_time

    async def dispatch(self, request: Request, call_next):
        if request.url.path.startswith("/health"):
            return await call_next(request)

        client_ip = self._get_client_ip(request)
        tier = self._get_tier(request)
        limit = self._get_limit(tier)
        client_key = f"{client_ip}:{tier}"

        is_limited, value, reset_time = self._is_rate_limited(client_key, limit)

        if is_limited:
            return JSONResponse(
                status_code=429,
                content={
                    "error": "Rate limit exceeded",
                    "retry_after": value,
                },
                headers={
                    "Retry-After": str(value),
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(int(reset_time)),
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Remaining"] = str(value)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Reset"] = str(int(reset_time))
        return response


def create_rate_limiter(
    requests_per_minute: int = 100,
    burst: int = 20,
) -> RateLimitMiddleware:
    config = RateLimitConfig(
        anonymous_limit=requests_per_minute,
        authenticated_limit=requests_per_minute * 5,
        premium_limit=requests_per_minute * 10,
        window_seconds=60,
    )
    return RateLimitMiddleware(app=None, config=config)