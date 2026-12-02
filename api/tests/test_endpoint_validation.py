"""Endpoint URL validation tests (issue #173).

All DNS and HTTP are mocked — no test depends on the network.
``socket.getaddrinfo`` is faked per-hostname and ``httpx.Client`` is
replaced with a fake that returns a canned HEAD response (or raises).
"""

import os

# api/middleware/auth.py reads JWT_SECRET at import time; the route module
# under test imports it, so the variable must exist before any test module
# is imported.
os.environ.setdefault("JWT_SECRET", "test-secret-for-endpoint-validation")

import socket
from contextlib import contextmanager

import httpx
import pytest
from pydantic import ValidationError

from api.validation import validate_endpoint_url
from api.routes.agents import AgentCreate, AgentUpdate

PUBLIC_IP = "93.184.216.34"  # example.com (documentation range stand-in)
PUBLIC_IP_2 = "142.250.80.14"

# hostname -> list of resolved IP strings used by the fake getaddrinfo.
HOST_IPS = {
    "example.com": [PUBLIC_IP],
    "agent.example.org": [PUBLIC_IP_2],
    "internal.example.com": ["10.0.0.5"],
    "mixed.example.com": [PUBLIC_IP, "10.0.0.1"],
    "localhost": ["127.0.0.1"],
}


def _fake_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    if host in HOST_IPS:
        ips = HOST_IPS[host]
    else:
        # IP-literal hostnames resolve to themselves.
        try:
            import ipaddress

            ipaddress.ip_address(host)
            ips = [host]
        except ValueError:
            raise socket.gaierror(f"Name or service not known: {host}")
    return [
        (socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port or 0))
        for ip in ips
    ]


class FakeResponse:
    def __init__(self, status_code, headers=None):
        self.status_code = status_code
        self.headers = headers or {}


class FakeClient:
    """Stand-in for httpx.Client; records constructor kwargs for assertions."""

    instances = []

    def __init__(self, *args, **kwargs):
        self.kwargs = kwargs
        self.response = FakeClient.next_response
        self.exc = FakeClient.next_exc
        FakeClient.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def head(self, url):
        if self.exc is not None:
            raise self.exc
        return self.response


FakeClient.next_response = FakeResponse(200)
FakeClient.next_exc = None


@contextmanager
def mocked_network(response=None, exc=None):
    """Patch DNS + HTTP; yields the FakeClient instance used by the probe."""
    FakeClient.next_response = response or FakeResponse(200)
    FakeClient.next_exc = exc
    FakeClient.instances.clear()
    import api.validation as validation

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(socket, "getaddrinfo", _fake_getaddrinfo)
        mp.setattr(validation.httpx, "Client", FakeClient)
        yield


def _connect_error(url):
    return httpx.ConnectError("connection refused", request=httpx.Request("HEAD", url))


# ---------------------------------------------------------------------------
# Layer 1 — format
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "not-a-url",
        "ftp://example.com/agent",
        "gopher://example.com/",
        "http://",
        "https://",
        "//example.com/agent",
        "http://exa mple.com/agent",
        "http://example.com/agent\n",
        " http://example.com/agent",
        "http://example.com/agent ",
        "http://user:secret@example.com/agent",
        "http://user@example.com/agent",
        "http://:pass@example.com/agent",
        "http://example.com:99999/agent",
        "http://example.com:abc/agent",
        "https://" + "a" * 2049,  # over the 2048-char limit
    ],
)
def test_malformed_urls_rejected(bad_url):
    with mocked_network():
        with pytest.raises(ValueError):
            validate_endpoint_url(bad_url)


def test_max_length_boundary():
    # Exactly 2048 chars with a valid shape must pass the *format* layer
    # (it passes overall here because DNS/HTTP are mocked public + 200).
    url = "https://example.com/" + "a" * (2048 - len("https://example.com/"))
    assert len(url) == 2048
    with mocked_network():
        assert validate_endpoint_url(url) == url


# ---------------------------------------------------------------------------
# Layer 2 — SSRF guard: non-public resolved addresses
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://10.0.0.5/agent",
        "http://10.255.255.255/agent",
        "http://172.16.0.1/agent",
        "http://172.31.255.255/agent",
        "http://192.168.1.1/agent",
        "http://127.0.0.1/agent",
        "http://127.0.0.1:8000/agent",
        "http://127.1.2.3/agent",
        "http://169.254.169.254/latest/meta-data/",
        "http://169.254.10.20/agent",
        "http://0.0.0.0/agent",
        "http://100.64.0.1/agent",  # CGNAT
        "http://224.0.0.1/agent",  # multicast
        "http://240.0.0.1/agent",  # reserved
        "http://[::1]/agent",  # IPv6 loopback
        "http://[::]/agent",  # IPv6 unspecified
        "http://[::ffff:127.0.0.1]/agent",  # IPv4-mapped loopback
        "http://[::ffff:10.0.0.5]/agent",  # IPv4-mapped private
        "http://[fe80::1]/agent",  # IPv6 link-local
        "http://localhost/agent",  # resolves to 127.0.0.1
        "http://internal.example.com/agent",  # hostname -> 10.0.0.5
        "http://mixed.example.com/agent",  # ANY non-public address rejects
    ],
)
def test_non_public_targets_rejected(bad_url):
    with mocked_network():
        with pytest.raises(ValueError, match="non-public"):
            validate_endpoint_url(bad_url)


def test_dns_failure_rejected():
    with mocked_network():
        with pytest.raises(ValueError, match="does not resolve"):
            validate_endpoint_url("http://nonexistent.invalid/agent")


# ---------------------------------------------------------------------------
# Layer 2 — reachability probe
# ---------------------------------------------------------------------------


def test_unreachable_host_rejected():
    url = "https://example.com/agent"
    with mocked_network(exc=_connect_error(url)):
        with pytest.raises(ValueError, match="unreachable"):
            validate_endpoint_url(url)


@pytest.mark.parametrize("status", [500, 502, 503, 599])
def test_http_5xx_rejected(status):
    with mocked_network(response=FakeResponse(status)):
        with pytest.raises(ValueError, match=f"HTTP {status}"):
            validate_endpoint_url("https://example.com/agent")


@pytest.mark.parametrize("status", [200, 201, 204, 404, 400, 301])
def test_reachable_statuses_accepted(status):
    # 301 with no Location, 4xx (host answered) and 2xx all mean the host
    # is reachable; only 5xx / unreachable / DNS failure reject.
    with mocked_network(response=FakeResponse(status)):
        assert validate_endpoint_url("https://example.com/agent") == "https://example.com/agent"


def test_redirect_to_internal_host_rejected():
    with mocked_network(
        response=FakeResponse(301, {"location": "http://169.254.169.254/latest/meta-data/"})
    ):
        with pytest.raises(ValueError, match="non-public"):
            validate_endpoint_url("https://example.com/agent")


def test_redirect_to_loopback_hostname_rejected():
    with mocked_network(
        response=FakeResponse(302, {"location": "http://internal.example.com/agent"})
    ):
        with pytest.raises(ValueError, match="non-public"):
            validate_endpoint_url("https://example.com/agent")


def test_redirect_to_public_host_accepted():
    with mocked_network(
        response=FakeResponse(301, {"location": "https://agent.example.org/v2"})
    ):
        assert validate_endpoint_url("https://example.com/agent") == "https://example.com/agent"


def test_relative_redirect_accepted():
    with mocked_network(response=FakeResponse(301, {"location": "/v2/agent"})):
        assert validate_endpoint_url("https://example.com/agent") == "https://example.com/agent"


def test_valid_public_url_passes():
    with mocked_network():
        assert (
            validate_endpoint_url("https://agent.example.org/api")
            == "https://agent.example.org/api"
        )


def test_probe_never_follows_redirects_and_ignores_env():
    with mocked_network(response=FakeResponse(200)) as _:
        validate_endpoint_url("https://example.com/agent")
    client = FakeClient.instances[-1]
    assert client.kwargs.get("follow_redirects") is False
    assert client.kwargs.get("trust_env") is False
    assert client.kwargs.get("timeout") == 5.0


# ---------------------------------------------------------------------------
# Pydantic wiring — AgentCreate / AgentUpdate
# ---------------------------------------------------------------------------


def test_agent_create_valid_endpoint():
    with mocked_network():
        agent = AgentCreate(name="test-agent", endpoint="https://example.com/agent")
    assert agent.endpoint == "https://example.com/agent"


def test_agent_create_rejects_ssrf_endpoint():
    with mocked_network():
        with pytest.raises(ValidationError):
            AgentCreate(name="test-agent", endpoint="http://169.254.169.254/")


def test_agent_create_rejects_malformed_endpoint():
    with mocked_network():
        with pytest.raises(ValidationError):
            AgentCreate(name="test-agent", endpoint="ftp://example.com/agent")


def test_agent_create_requires_endpoint():
    with mocked_network():
        with pytest.raises(ValidationError):
            AgentCreate(name="test-agent")


def test_agent_update_endpoint_optional_and_validated():
    # None must not trigger any network access.
    update = AgentUpdate(endpoint=None)
    assert update.endpoint is None
    with mocked_network():
        with pytest.raises(ValidationError):
            AgentUpdate(endpoint="http://127.0.0.1/admin")
        ok = AgentUpdate(endpoint="https://example.com/agent")
    assert ok.endpoint == "https://example.com/agent"
