"""Tests for the hardened rate limiting middleware.

Each test builds a throwaway app and a throwaway SQLite database, then drives
traffic through Starlette's TestClient.
"""
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.middleware.ratelimit import (
    RateLimitConfig,
    RateLimitMiddleware,
    RateLimitRule,
)


def make_app(tmp_path, *, default="100/60", endpoints=None, trusted=None, db_name="rl.db"):
    """App with the middleware and one trivial route per prefix we exercise."""
    app = FastAPI()

    @app.get("/ping")
    async def ping():
        return {"ok": True}

    @app.get("/health")
    async def health():
        return {"ok": "health"}

    @app.get("/api/agents/x")
    async def agents_x():
        return {"ok": "agents"}

    app.add_middleware(
        RateLimitMiddleware,
        config=RateLimitConfig(
            default_rule=RateLimitRule.parse(default),
            endpoint_rules={k: RateLimitRule.parse(v) for k, v in (endpoints or {}).items()},
            trusted_proxies=set(trusted or ()),
            db_path=str(tmp_path / db_name),
        ),
    )
    return app


def test_spoofed_forwarded_for_ignored_from_untrusted_peer(tmp_path):
    app = make_app(tmp_path, default="2/60", trusted=[])
    with TestClient(app) as client:
        assert client.get("/ping").status_code == 200
        # attacker rotates X-Forwarded-For, peer stays the same
        assert client.get("/ping", headers={"X-Forwarded-For": "1.1.1.1"}).status_code == 200
        assert client.get("/ping", headers={"X-Forwarded-For": "2.2.2.2"}).status_code == 429


def test_forwarded_for_honoured_from_trusted_proxy(tmp_path):
    app = make_app(tmp_path, default="1/60", trusted=["testclient"])
    with TestClient(app) as client:
        # distinct real clients behind the trusted proxy, each gets its bucket
        assert client.get("/ping", headers={"X-Forwarded-For": "9.9.9.9"}).status_code == 200
        assert client.get("/ping", headers={"X-Forwarded-For": "8.8.8.8"}).status_code == 200
        assert client.get("/ping", headers={"X-Forwarded-For": "9.9.9.9"}).status_code == 429


def test_limit_survives_restart(tmp_path):
    first = make_app(tmp_path, default="2/60")
    with TestClient(first) as client:
        assert client.get("/ping").status_code == 200
        assert client.get("/ping").status_code == 200
        assert client.get("/ping").status_code == 429

    # new process/app, same database file
    second = make_app(tmp_path, default="2/60")
    with TestClient(second) as client:
        assert client.get("/ping").status_code == 429


def test_sliding_window_frees_an_exact_slot(tmp_path):
    app = make_app(tmp_path, default="2/1")
    with TestClient(app) as client:
        assert client.get("/ping").status_code == 200
        assert client.get("/ping").status_code == 200
        assert client.get("/ping").status_code == 429

        time.sleep(1.1)

        # the old buckets have aged out of the one-second window; the full
        # budget is available again
        assert client.get("/ping").status_code == 200
        assert client.get("/ping").status_code == 200
        # and the next one is blocked again
        assert client.get("/ping").status_code == 429


def test_per_endpoint_override_and_longest_prefix(tmp_path):
    app = make_app(
        tmp_path,
        default="1/60",
        endpoints={"/api": "3/60", "/api/agents": "5/60"},
    )
    with TestClient(app) as client:
        # default prefix: one request only
        assert client.get("/ping").status_code == 200
        assert client.get("/ping").status_code == 429
        # /api/agents uses the longest matching prefix (5), independent bucket
        for _ in range(5):
            assert client.get("/api/agents/x").status_code == 200
        assert client.get("/api/agents/x").status_code == 429


def test_headers_report_rule_and_remaining(tmp_path):
    app = make_app(tmp_path, default="3/60")
    with TestClient(app) as client:
        r = client.get("/ping")
        assert r.headers["X-RateLimit-Limit"] == "3"
        assert r.headers["X-RateLimit-Remaining"] == "2"
        assert client.get("/ping").status_code == 200
        assert client.get("/ping").status_code == 200
        limited = client.get("/ping")
        assert limited.status_code == 429
        assert int(limited.headers["Retry-After"]) >= 1


def test_health_is_never_limited(tmp_path):
    app = make_app(tmp_path, default="1/60")
    with TestClient(app) as client:
        for _ in range(5):
            assert client.get("/health").status_code == 200
        assert client.get("/ping").status_code == 200


@pytest.mark.parametrize("spec,expected", [("10/60", (10, 60)), ("1/1", (1, 1))])
def test_rule_parsing(spec, expected):
    rule = RateLimitRule.parse(spec)
    assert (rule.requests, rule.window_seconds) == expected


def test_invalid_rule_specs():
    with pytest.raises(ValueError):
        RateLimitRule.parse("nonsense")
    with pytest.raises(ValueError):
        RateLimitRule.parse("0/60")
    with pytest.raises(ValueError):
        RateLimitRule(1, 0)


def test_code_defaults_apply_per_endpoint(tmp_path):
    app = FastAPI()

    @app.get("/api/auth/login")
    async def login():
        return {"ok": True}

    app.add_middleware(
        RateLimitMiddleware,
        config=RateLimitConfig(db_path=str(tmp_path / "d.db")),  # no explicit endpoint_rules
    )
    with TestClient(app) as client:
        for _ in range(10):
            assert client.get("/api/auth/login").status_code == 200
        assert client.get("/api/auth/login").status_code == 429


def test_reset_header_on_success_and_429(tmp_path):
    app = make_app(tmp_path, default="1/60")
    with TestClient(app) as client:
        r = client.get("/ping")
        assert int(r.headers["X-RateLimit-Reset"]) > 0
        limited = client.get("/ping")
        assert limited.status_code == 429
        assert limited.headers["X-RateLimit-Window"] == "60"
        assert int(limited.headers["X-RateLimit-Reset"]) > 0
