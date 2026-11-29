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
"""URL validation utilities for agent endpoints."""

import ipaddress
import socket
from urllib.parse import urlparse

import httpx

import socket

from .services.endpoint_validation import resolve_host as _resolve_host, head_probe as _head_probe, is_public, ALLOWED_SCHEMES, MAX_URL_LEN, HEAD_TIMEOUT

# Module-level aliases so tests can monkeypatch them
resolve_host = _resolve_host
head_probe = _head_probe

PRIVATE_IP_RANGES = [
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
]


def is_private_ip(host: str) -> bool:
    """Return True if the host is a private/internal IP address."""
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return not is_public(str(ip))


async def validate_endpoint_url(url: str) -> str:
    """Validate URL format and reachability. Returns URL or raises ValueError."""
    if not url or not url.strip():
        raise ValueError("Endpoint is required")

    url = url.strip()
    if len(url) > MAX_URL_LEN:
        raise ValueError(f"Endpoint exceeds {MAX_URL_LEN} characters")

    parsed = urlparse(url)
    if parsed.scheme not in ALLOWED_SCHEMES:
        raise ValueError("Endpoint must use HTTP or HTTPS scheme")
    if not parsed.hostname:
        raise ValueError("Endpoint must have a valid host")
    if parsed.username or parsed.password:
        raise ValueError("Endpoint URL must not contain embedded credentials")

    internal_hostnames = {"localhost", "localhost.localdomain", "broadcasthost"}
    if parsed.hostname.lower() in internal_hostnames:
        raise ValueError("Endpoint host cannot be an internal hostname")

    if is_private_ip(parsed.hostname):
        raise ValueError("Endpoint host cannot be a private/internal IP address")

    try:
        addrs = resolve_host(parsed.hostname)
    except (socket.gaierror, socket.herror, OSError):
        raise ValueError("Endpoint host does not resolve")

    if not addrs:
        raise ValueError("Endpoint host does not resolve")

    private = [a for a in addrs if not is_public(a)]
    if private:
        raise ValueError(f"Endpoint resolves to a private address ({private[0]})")

    try:
        head_probe(url)
    except httpx.TimeoutException:
        raise ValueError("Endpoint HEAD request timed out after 5s")
    except httpx.ConnectError:
        raise ValueError("Endpoint unreachable: connection failed")
    except httpx.HTTPError as e:
        raise ValueError(f"Endpoint validation failed: {str(e)}")

    return url