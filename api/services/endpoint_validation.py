"""Agent endpoint URL validation with SSRF protection.

# Agent metadata
# agent: Zero (flempwns)
# timestamp: 2026-12-28T17:05:00Z
# runtime: os=linux arch=x64 shell=bash working_dir=OpenAgents
# startup_instructions: intentionally omitted; see PR description for why
#   (session instructions contain no build-relevant content).
"""

from __future__ import annotations

import ipaddress
import socket
from typing import Iterable, Optional
from urllib.parse import urlsplit

import httpx

MAX_URL_LENGTH = 2048
HEAD_TIMEOUT_SECONDS = 5.0
BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "metadata.google.internal",
}


class EndpointValidationError(ValueError):
    """Raised when an agent endpoint URL is malformed, unsafe, or unreachable."""


def _is_blocked_ip(ip: ipaddress._BaseAddress) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_url_format(url: str) -> str:
    """Validate the URL is a well-formed http(s) URL. Returns the normalized URL."""
    if not isinstance(url, str) or not url.strip():
        raise EndpointValidationError("Endpoint URL is required and must be a non-empty string")
    candidate = url.strip()
    if len(candidate) > MAX_URL_LENGTH:
        raise EndpointValidationError(f"Endpoint URL exceeds maximum length of {MAX_URL_LENGTH} characters")
    try:
        parts = urlsplit(candidate)
    except ValueError as exc:
        raise EndpointValidationError(f"Invalid endpoint URL: {exc}") from exc
    if parts.scheme not in ("http", "https"):
        raise EndpointValidationError("Endpoint URL must use http or https scheme")
    if not parts.hostname:
        raise EndpointValidationError("Endpoint URL must include a hostname")
    if parts.username or parts.password:
        raise EndpointValidationError("Endpoint URL must not include credentials")
    try:
        port = parts.port
    except ValueError as exc:
        raise EndpointValidationError("Endpoint URL has an invalid port") from exc
    if port is not None and not (1 <= port <= 65535):
        raise EndpointValidationError("Endpoint URL has an invalid port")
    return candidate


def resolve_host_ips(hostname: str, resolver=socket.getaddrinfo) -> list:
    """Resolve a hostname to a list of IP addresses."""
    try:
        infos = resolver(hostname, None, socket.AF_UNSPEC, socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise EndpointValidationError(f"Endpoint host could not be resolved: {hostname}") from exc
    ips = []
    for family, _type, _proto, _canon, sockaddr in infos:
        raw = sockaddr[0]
        try:
            ips.append(ipaddress.ip_address(raw))
        except ValueError:
            continue
    if not ips:
        raise EndpointValidationError(f"Endpoint host did not resolve to an IP address: {hostname}")
    return ips


def validate_public_endpoint(url: str, resolver=socket.getaddrinfo) -> str:
    """Format + SSRF check (blocks private/internal/loopback/link-local/multicast)."""
    candidate = validate_url_format(url)
    hostname = urlsplit(candidate).hostname or ""
    if hostname.lower() in BLOCKED_HOSTNAMES:
        raise EndpointValidationError(f"Endpoint hostname is not allowed: {hostname}")
    try:
        literal = ipaddress.ip_address(hostname)
    except ValueError:
        literal = None
    ips = [literal] if literal is not None else resolve_host_ips(hostname, resolver=resolver)
    for ip in ips:
        if _is_blocked_ip(ip):
            raise EndpointValidationError(
                f"Endpoint resolves to a private or internal address ({ip}); SSRF protection blocks it"
            )
    return candidate


async def check_reachable(url: str, timeout: float = HEAD_TIMEOUT_SECONDS, client: Optional[httpx.AsyncClient] = None) -> None:
    """Verify the URL answers a HEAD request within the timeout. Raises EndpointValidationError on failure."""
    owned = client is None
    client = client or httpx.AsyncClient(follow_redirects=False, timeout=timeout)
    try:
        try:
            response = await client.head(url, timeout=timeout)
        except httpx.TimeoutException as exc:
            raise EndpointValidationError(f"Endpoint did not respond to HEAD check within {timeout:g}s") from exc
        except httpx.HTTPError as exc:
            raise EndpointValidationError(f"Endpoint is not reachable: {exc}") from exc
        if response.status_code >= 400:
            raise EndpointValidationError(f"Endpoint responded to HEAD with HTTP {response.status_code}")
        return None
    finally:
        if owned:
            await client.aclose()


async def validate_endpoint(url: str, *, resolver=socket.getaddrinfo, client: Optional[httpx.AsyncClient] = None,
                            timeout: float = HEAD_TIMEOUT_SECONDS) -> str:
    """Full validation: format, SSRF protection, then a 5s HEAD reachability probe."""
    candidate = validate_public_endpoint(url, resolver=resolver)
    await check_reachable(candidate, timeout=timeout, client=client)
    return candidate
