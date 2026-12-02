"""Endpoint URL validation for agent registration.

Two layers, both enforced at registration time (fail closed):

1.  Format validation — only well-formed ``http``/``https`` URLs, at most
    2048 characters, with a host and no embedded credentials.
2.  SSRF guard — the hostname is resolved via DNS and the URL is rejected
    if *any* resolved address is non-public (private, loopback, link-local
    incl. the 169.254.0.0/16 cloud-metadata range, reserved, CGNAT,
    multicast, unspecified, or an IPv4-mapped IPv6 address that maps to a
    non-public address). A ``HEAD`` reachability probe (5 s timeout,
    redirects never followed, ``trust_env=False``) then rejects DNS
    failures, HTTP 5xx responses and unreachable hosts. A ``3xx`` response
    is only accepted if its ``Location`` target (when absolute) also passes
    the same DNS/public-IP check — the redirect is inspected, never
    followed.

Design decision — fail closed: if the HEAD probe fails (e.g. the agent
is offline at registration time) the registration is REJECTED. The
alternative is to store the endpoint as ``unverified`` and retry the
probe later; that keeps onboarding friction low but lets an attacker
register an endpoint that was never proven reachable, and lets a
later SSRF payload sit in the registry until the retry runs. Fail-closed
was chosen because an agent endpoint that cannot be reached cannot
serve tasks anyway.

Residual risk — DNS rebinding / TOCTOU: the address checked here is the
address resolved at validation time. A caller that later resolves the
same hostname again may get a different (internal) address. Callers
that fetch agent endpoints should re-validate the resolved address at
request time, or pin the validated address for the request.

Only the standard library, ``httpx`` and ``pydantic`` are used.
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

import httpx

MAX_ENDPOINT_URL_LENGTH = 2048
ALLOWED_SCHEMES = frozenset({"http", "https"})
HEAD_TIMEOUT_SECONDS = 5.0


def _reject(message: str) -> ValueError:
    return ValueError(f"Invalid agent endpoint URL: {message}")


def _check_resolved_addresses(hostname: str, port: int | None) -> None:
    """Resolve ``hostname`` and reject it if any address is non-public.

    Raises ``ValueError`` on DNS failure or on any non-public address.
    An IP literal hostname resolves to itself, so literal 10.x / 127.x /
    169.254.x / ::1 targets are rejected here too.
    """
    try:
        addrinfos = socket.getaddrinfo(hostname, port, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise _reject(f"hostname {hostname!r} does not resolve ({exc})") from exc
    except OSError as exc:
        raise _reject(f"could not resolve hostname {hostname!r} ({exc})") from exc

    if not addrinfos:
        raise _reject(f"hostname {hostname!r} does not resolve")

    for addrinfo in addrinfos:
        sockaddr = addrinfo[4]
        if not sockaddr:
            continue
        try:
            ip = ipaddress.ip_address(sockaddr[0])
        except ValueError as exc:
            raise _reject(f"unparsable resolved address {sockaddr[0]!r}") from exc
        # Unwrap IPv4-mapped IPv6 (e.g. ::ffff:127.0.0.1) before judging.
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
            ip = ip.ipv4_mapped
        # Explicit categories rather than `is_global` alone: CPython's
        # `is_global` is True for multicast addresses (224.0.0.0/4), which
        # must still be rejected here.
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
            or not ip.is_global
        ):
            raise _reject(
                f"hostname {hostname!r} resolves to non-public address {ip}"
            )


def _validate_url_shape(value: str) -> tuple[str, str, int | None]:
    """Validate format only. Returns ``(url, hostname, port)``.

    Rejects: non-strings, empty/over-long values, non-http(s) schemes,
    missing hosts, embedded credentials, bad ports, whitespace/control
    characters.
    """
    if not isinstance(value, str):
        raise _reject("endpoint must be a string")
    url = value.strip()
    if url != value:
        raise _reject("leading/trailing whitespace is not allowed")
    if not url:
        raise _reject("endpoint must not be empty")
    if len(url) > MAX_ENDPOINT_URL_LENGTH:
        raise _reject(
            f"URL exceeds maximum length of {MAX_ENDPOINT_URL_LENGTH} characters"
        )
    if any(ord(ch) <= 0x20 or ord(ch) == 0x7F for ch in url):
        raise _reject("URL contains whitespace or control characters")

    try:
        parsed = urlparse(url)
    except ValueError as exc:
        raise _reject(f"unparsable URL ({exc})") from exc

    if parsed.scheme not in ALLOWED_SCHEMES:
        raise _reject(
            f"scheme must be http or https, got {parsed.scheme!r}"
        )
    if parsed.username is not None or parsed.password is not None:
        raise _reject("credentials must not be embedded in the URL")
    hostname = parsed.hostname
    if not hostname:
        raise _reject("URL must have a host")
    try:
        port = parsed.port
    except ValueError as exc:
        raise _reject(f"invalid port ({exc})") from exc
    return url, hostname, port


def _probe_reachability(url: str, hostname: str, port: int | None) -> None:
    """HEAD probe: reject on DNS failure, HTTP 5xx, or unreachability.

    Redirects are never followed. A 3xx ``Location`` pointing at an
    absolute URL is inspected with the same DNS/public-IP check; a
    non-public redirect target rejects the registration.
    """
    try:
        with httpx.Client(
            trust_env=False, timeout=HEAD_TIMEOUT_SECONDS, follow_redirects=False
        ) as client:
            response = client.head(url)
    except httpx.RequestError as exc:
        raise _reject(f"endpoint is unreachable ({exc})") from exc

    if response.status_code >= 500:
        raise _reject(
            f"endpoint returned HTTP {response.status_code}"
        )

    if 300 <= response.status_code < 400:
        location = response.headers.get("location")
        if location:
            _inspect_redirect_target(location, url)


def _inspect_redirect_target(location: str, original_url: str) -> None:
    """Validate an absolute redirect target's host without following it."""
    from urllib.parse import urljoin

    target = urljoin(original_url, location)
    parsed = urlparse(target)
    if parsed.scheme not in ALLOWED_SCHEMES:
        raise _reject(
            f"redirect target scheme must be http or https, got {parsed.scheme!r}"
        )
    if parsed.username is not None or parsed.password is not None:
        raise _reject("redirect target must not embed credentials")
    hostname = parsed.hostname
    if not hostname:
        return  # Relative redirect to the same (already validated) host.
    try:
        port = parsed.port
    except ValueError as exc:
        raise _reject(f"redirect target has an invalid port ({exc})") from exc
    _check_resolved_addresses(hostname, port)


def validate_endpoint_url(value: str) -> str:
    """Validate an agent endpoint URL (format + SSRF guard + reachability).

    Returns the validated URL unchanged. Raises ``ValueError`` with a
    specific reason on any failure. Fail closed: any check failure —
    including the agent being offline — rejects the URL.
    """
    url, hostname, port = _validate_url_shape(value)
    _check_resolved_addresses(hostname, port)
    _probe_reachability(url, hostname, port)
    return url
