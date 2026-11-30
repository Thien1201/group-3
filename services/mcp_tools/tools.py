"""Core network diagnostic tools exposed via MCP (Ping, DNS Lookup, TCP Port Check)."""

from __future__ import annotations

import asyncio
import ipaddress
import platform
import socket
import subprocess
import time
from typing import Any

from services.mcp_tools.config import Settings
from services.mcp_tools.security import (
    audit_log,
    resolve_and_validate_host,
    validate_host_syntax,
    validate_port,
)


def _run_ping_subprocess(ip: str, count: int, timeout_sec: float) -> subprocess.CompletedProcess[str]:
    """Execute system ping without shell=True to prevent command injection."""
    is_windows = platform.system().lower() == "windows"
    count_flag = "-n" if is_windows else "-c"
    timeout_flag = "-w" if is_windows else "-W"
    timeout_val = str(int(timeout_sec * 1000)) if is_windows else str(max(1, int(timeout_sec)))

    cmd = ["ping", count_flag, str(count), timeout_flag, timeout_val, ip]
    return subprocess.run(
        cmd,
        shell=False,
        capture_output=True,
        text=True,
        timeout=timeout_sec + 2,
    )


async def ping_host_impl(host: str, count: int, settings: Settings) -> dict[str, Any]:
    """Ping an allowed host and return reachability status and output."""
    if isinstance(count, bool) or not isinstance(count, int):
        raise ValueError("Tham số count phải là số nguyên.")
    safe_count = max(1, min(count, 4))

    try:
        ip = resolve_and_validate_host(host, settings.allowed_networks)
    except Exception as exc:
        audit_log("ping_host", {"host": host, "count": safe_count}, "rejected", str(exc))
        raise

    try:
        proc = await asyncio.to_thread(
            _run_ping_subprocess, ip, safe_count, settings.ping_timeout_sec
        )
        reachable = proc.returncode == 0
        output = (proc.stdout or proc.stderr or "").strip()[-800:]
        result = {
            "host": host,
            "resolved_ip": ip,
            "count": safe_count,
            "reachable": reachable,
            "returncode": proc.returncode,
            "output": output,
        }
        audit_log("ping_host", {"host": host, "ip": ip, "count": safe_count}, "ok", f"reachable={reachable}")
        return result
    except subprocess.TimeoutExpired as exc:
        audit_log("ping_host", {"host": host, "ip": ip}, "timeout", str(exc))
        return {
            "host": host,
            "resolved_ip": ip,
            "count": safe_count,
            "reachable": False,
            "returncode": -1,
            "output": f"Ping quá thời gian chờ ({settings.ping_timeout_sec}s).",
        }


async def dns_lookup_impl(name: str, settings: Settings) -> dict[str, Any]:
    """Resolve a domain name or hostname to IPv4 and IPv6 addresses."""
    try:
        cleaned = validate_host_syntax(name)
    except Exception as exc:
        audit_log("dns_lookup", {"name": name}, "rejected", str(exc))
        raise

    try:
        addr_info = await asyncio.wait_for(
            asyncio.to_thread(socket.getaddrinfo, cleaned, None),
            timeout=settings.dns_timeout_sec,
        )
    except asyncio.TimeoutError as exc:
        audit_log("dns_lookup", {"name": cleaned}, "timeout", str(exc))
        raise ValueError(f"Phân giải DNS cho {cleaned!r} quá thời gian chờ.") from exc
    except socket.gaierror as exc:
        audit_log("dns_lookup", {"name": cleaned}, "error", str(exc))
        raise ValueError(f"Không phân giải được tên miền {cleaned!r}: {exc}") from exc

    ipv4: list[str] = []
    ipv6: list[str] = []
    for item in addr_info:
        raw_ip = item[4][0].split("%")[0]
        ip_obj = ipaddress.ip_address(raw_ip)
        target_list = ipv4 if ip_obj.version == 4 else ipv6
        if raw_ip not in target_list:
            target_list.append(raw_ip)

    addresses = sorted(ipv4) + sorted(ipv6)
    audit_log("dns_lookup", {"name": cleaned}, "ok", f"count={len(addresses)}")
    return {
        "name": cleaned,
        "addresses": addresses,
        "ipv4": sorted(ipv4),
        "ipv6": sorted(ipv6),
    }


async def check_port_impl(
    host: str,
    port: int,
    timeout_sec: float | None,
    settings: Settings,
) -> dict[str, Any]:
    """Check whether a TCP port on an allowed host is open or closed/filtered."""
    try:
        valid_port = validate_port(port)
        ip = resolve_and_validate_host(host, settings.allowed_networks)
    except Exception as exc:
        audit_log("check_port", {"host": host, "port": port}, "rejected", str(exc))
        raise

    effective_timeout = (
        settings.port_check_timeout_sec
        if timeout_sec is None
        else max(0.5, min(float(timeout_sec), 5.0))
    )

    started = time.perf_counter()
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(ip, valid_port),
            timeout=effective_timeout,
        )
        rtt_ms = round((time.perf_counter() - started) * 1000, 2)
        writer.close()
        await writer.wait_closed()
        status = "open"
    except (asyncio.TimeoutError, OSError):
        rtt_ms = round((time.perf_counter() - started) * 1000, 2)
        status = "closed/filtered"

    audit_log(
        "check_port",
        {"host": host, "ip": ip, "port": valid_port},
        "ok",
        f"status={status}",
    )
    return {
        "host": host,
        "resolved_ip": ip,
        "port": valid_port,
        "status": status,
        "rtt_ms": rtt_ms,
    }
