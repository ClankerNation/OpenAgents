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
"""Endpoint URL validation with SSRF protection.

Agent endpoints are later contacted by the platform, so a stored endpoint must be a real
http(s) URL, must resolve only to public addresses, and must answer a HEAD request inside a
short timeout. Resolution and the HEAD probe sit behind module-level functions so tests can
substitute them without touching the network.
"""

import ipaddress
import socket
from urllib.parse import urlparse

import httpx
from fastapi import HTTPException

ALLOWED_SCHEMES = ("http", "https")
MAX_URL_LEN = 2048
HEAD_TIMEOUT = 5.0


def resolve_host(host: str) -> list[str]:
    """Resolve a hostname to every address it advertises."""
    infos = socket.getaddrinfo(host, None)
    out = []
    for info in infos:
        addr = info[4][0]
        if addr not in out:
            out.append(addr)
    return out


def head_probe(url: str) -> None:
    """Perform the reachability probe; raises on failure."""
    httpx.head(url, timeout=HEAD_TIMEOUT, follow_redirects=True)


def is_public(addr: str) -> bool:
    """Return True if the address is a public (non-private) IP."""
    ip = ipaddress.ip_address(addr)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    )


def is_private_ip(host: str) -> bool:
    """Return True if the host is a private/internal IP address."""
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return not is_public(str(ip))


def validate_endpoint(raw: str) -> str:
    """Return the normalised URL or raise HTTP 400 with a precise reason."""
    if not raw or not raw.strip():
        raise HTTPException(status_code=400, detail="endpoint is required")

    url = raw.strip()
    if len(url) > MAX_URL_LEN:
        raise HTTPException(status_code=400, detail=f"endpoint exceeds {MAX_URL_LEN} characters")

    parsed = urlparse(url)
    if parsed.scheme not in ALLOWED_SCHEMES:
        raise HTTPException(status_code=400, detail="endpoint must be http or https")
    if not parsed.hostname:
        raise HTTPException(status_code=400, detail="endpoint must include a host")
    if parsed.username or parsed.password:
        raise HTTPException(status_code=400, detail="endpoint must not embed credentials")

    try:
        addrs = resolve_host(parsed.hostname)
    except (socket.gaierror, socket.herror, OSError):
        raise HTTPException(status_code=400, detail="endpoint host does not resolve")

    if not addrs:
        raise HTTPException(status_code=400, detail="endpoint host does not resolve")

    private = [a for a in addrs if not is_public(a)]
    if private:
        raise HTTPException(
            status_code=400,
            detail=f"endpoint resolves to a private address ({private[0]})",
        )

    try:
        head_probe(url)
    except httpx.TimeoutException:
        raise HTTPException(status_code=400, detail="endpoint did not answer within 5s")
    except httpx.ConnectError:
        raise HTTPException(status_code=400, detail="endpoint unreachable: ConnectError")
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=400, detail=f"endpoint unreachable: {type(exc).__name__}")

    return url