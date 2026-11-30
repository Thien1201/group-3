"""Configuration loader for NetOps MCP Server.

Reads settings from environment variables with safe defaults for lab environments.
"""

from __future__ import annotations

import ipaddress
import os
from dataclasses import dataclass

DEFAULT_ALLOWED_NETWORKS = (
    "127.0.0.0/8",
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "::1/128",
)


def parse_allowed_networks(raw: str | None) -> tuple[ipaddress._BaseNetwork, ...]:
    """Parse a comma-separated CIDR list into ipaddress network objects."""
    items = (
        [part.strip() for part in raw.split(",") if part.strip()]
        if raw
        else list(DEFAULT_ALLOWED_NETWORKS)
    )
    if not items:
        raise ValueError("ALLOWED_NETWORKS must contain at least one CIDR range.")
    return tuple(ipaddress.ip_network(cidr, strict=False) for cidr in items)


@dataclass(frozen=True)
class Settings:
    """Immutable runtime configuration for the MCP server."""

    transport: str
    host: str
    port: int
    streamable_http_path: str
    allowed_networks: tuple[ipaddress._BaseNetwork, ...]
    ping_timeout_sec: float
    port_check_timeout_sec: float
    dns_timeout_sec: float
    log_level: str

    @classmethod
    def from_env(cls) -> Settings:
        """Load settings from environment variables."""
        return cls(
            transport=os.getenv("MCP_TRANSPORT", "streamable-http").strip().lower(),
            host=os.getenv("MCP_HOST", "127.0.0.1").strip(),
            port=int(os.getenv("MCP_PORT", "8000")),
            streamable_http_path=os.getenv("MCP_HTTP_PATH", "/mcp").strip() or "/mcp",
            allowed_networks=parse_allowed_networks(os.getenv("ALLOWED_NETWORKS")),
            ping_timeout_sec=float(os.getenv("PING_TIMEOUT_SEC", "10")),
            port_check_timeout_sec=float(os.getenv("PORT_CHECK_TIMEOUT_SEC", "2.0")),
            dns_timeout_sec=float(os.getenv("DNS_TIMEOUT_SEC", "3.0")),
            log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper(),
        )
