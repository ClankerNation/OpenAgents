"""Tests for agent endpoint URL validation (issue #173).

# Agent metadata
# agent: Zero (flempwns)
# timestamp: 2026-12-28T17:05:00Z
# runtime: os=linux arch=x64 shell=bash working_dir=OpenAgents
# startup_instructions: intentionally omitted; see PR description
"""

import asyncio

import httpx
import pytest

from api.services.endpoint_validation import (
    EndpointValidationError,
    check_reachable,
    validate_endpoint,
    validate_public_endpoint,
    validate_url_format,
)


def public_resolver(host, *args, **kwargs):
    return [(2, 1, 6, "", ("93.184.216.34", 0))]


def private_resolver(host, *args, **kwargs):
    return [(2, 1, 6, "", ("10.0.0.5", 0))]


def loopback_resolver(host, *args, **kwargs):
    return [(2, 1, 6, "", ("127.0.0.1", 0))]


def ipv6_loopback_resolver(host, *args, **kwargs):
    return [(10, 1, 6, "", ("::1", 0, 0, 0))]


def metadata_resolver(host, *args, **kwargs):
    return [(2, 1, 6, "", ("169.254.169.254", 0))]


def ok_transport(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, request=request)


def test_valid_url_passes_format_validation():
    url = "https://agent.example.com/api/v1"
    assert validate_url_format(url) == url


async def _run_valid(url):
    client = httpx.AsyncClient(transport=httpx.MockTransport(ok_transport))
    try:
        return await validate_endpoint(url, resolver=public_resolver, client=client)
    finally:
        await client.aclose()


def test_valid_url_full_pipeline():
    assert asyncio.run(_run_valid("https://agent.example.com/api/v1")) == "https://agent.example.com/api/v1"


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "   ",
        "not-a-url",
        "ftp://example.com/agent",
        "javascript:alert(1)",
        "http://",
        "https://user:pass@example.com/",
        "http://example.com:99999/",
    ],
)
def test_invalid_url_format_rejected(bad_url):
    with pytest.raises(EndpointValidationError):
        validate_public_endpoint(bad_url, resolver=public_resolver)


@pytest.mark.parametrize(
    "resolver",
    [private_resolver, loopback_resolver, ipv6_loopback_resolver, metadata_resolver],
)
def test_private_and_internal_ips_blocked(resolver):
    with pytest.raises(EndpointValidationError, match="private or internal"):
        validate_public_endpoint("http://internal.example.com/", resolver=resolver)


def test_literal_private_ip_blocked_without_dns():
    with pytest.raises(EndpointValidationError):
        validate_public_endpoint("http://192.168.1.10:8080/", resolver=public_resolver)
    with pytest.raises(EndpointValidationError):
        validate_public_endpoint("http://127.0.0.1/", resolver=public_resolver)


def test_timeout_does_not_hang(monkeypatch):
    def slow_transport(request):
        raise httpx.ReadTimeout("timed out", request=request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(slow_transport))
    try:
        with pytest.raises(EndpointValidationError, match="within"):
            asyncio.run(check_reachable("https://agent.example.com/", timeout=0.01, client=client))
    finally:
        asyncio.run(client.aclose())


def test_unreachable_endpoint_rejected():
    def error_transport(request):
        raise httpx.ConnectError("connection refused", request=request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(error_transport))
    try:
        with pytest.raises(EndpointValidationError, match="not reachable"):
            asyncio.run(check_reachable("https://agent.example.com/", client=client))
    finally:
        asyncio.run(client.aclose())


def test_head_error_status_rejected():
    def not_found(request):
        return httpx.Response(404, request=request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(not_found))
    try:
        with pytest.raises(EndpointValidationError, match="HTTP 404"):
            asyncio.run(check_reachable("https://agent.example.com/", client=client))
    finally:
        asyncio.run(client.aclose())
