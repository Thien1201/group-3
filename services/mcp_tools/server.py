"""MCP Server entrypoint supporting Streamable HTTP (default) and stdio transports."""

from __future__ import annotations

import argparse
from typing import Any

from mcp.server.mcpserver import MCPServer

from services.mcp_tools.config import Settings
from services.mcp_tools.security import configure_audit_logger
from services.mcp_tools.tools import check_port_impl, dns_lookup_impl, ping_host_impl


def create_mcp_server(settings: Settings | None = None) -> MCPServer:
    """Create and configure the NetOps MCPServer instance with 3 network tools."""
    cfg = settings or Settings.from_env()
    configure_audit_logger(cfg.log_level)

    mcp = MCPServer(
        name="uth-net-tools",
        instructions=(
            "MCP Server cung cấp 3 công cụ kiểm tra mạng nội bộ (ping_host, dns_lookup, check_port). "
            "Chỉ kiểm tra các thiết bị nằm trong dải mạng được cấp phép."
        ),
        log_level=cfg.log_level,  # type: ignore[arg-type]
    )

    @mcp.tool()
    async def ping_host(host: str, count: int = 2) -> dict[str, Any]:
        """Kiểm tra một máy trong mạng nội bộ được phép có phản hồi ICMP ping không.

        Args:
            host: Địa chỉ IP hoặc tên miền nội bộ (ví dụ: 127.0.0.1, 192.168.1.1).
            count: Số gói tin ping gửi đi (từ 1 đến 4, mặc định 2).
        """
        return await ping_host_impl(host=host, count=count, settings=cfg)

    @mcp.tool()
    async def dns_lookup(name: str) -> dict[str, Any]:
        """Phân giải tên miền hoặc hostname thành danh sách địa chỉ IPv4 và IPv6.

        Args:
            name: Tên miền cần phân giải (ví dụ: localhost, ut.edu.vn).
        """
        return await dns_lookup_impl(name=name, settings=cfg)

    @mcp.tool()
    async def check_port(host: str, port: int, timeout_sec: float = 2.0) -> dict[str, Any]:
        """Kiểm tra một cổng TCP trên máy nội bộ được phép có đang mở hay không.

        Args:
            host: Địa chỉ IP hoặc tên miền nội bộ cần kiểm tra.
            port: Số hiệu cổng TCP (1 đến 65535).
            timeout_sec: Thời gian chờ kết nối tính bằng giây (0.5 đến 5.0, mặc định 2.0).
        """
        return await check_port_impl(host=host, port=port, timeout_sec=timeout_sec, settings=cfg)

    return mcp


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments, falling back to environment configuration."""
    env_cfg = Settings.from_env()
    parser = argparse.ArgumentParser(description="NetOps MCP Server (Nhóm 3)")
    parser.add_argument(
        "--transport",
        choices=["streamable-http", "stdio"],
        default=env_cfg.transport,
        help="Kênh truyền MCP (mặc định: streamable-http)",
    )
    parser.add_argument("--host", default=env_cfg.host, help="Host bind cho Streamable HTTP")
    parser.add_argument("--port", type=int, default=env_cfg.port, help="Port bind cho Streamable HTTP")
    parser.add_argument(
        "--path",
        default=env_cfg.streamable_http_path,
        help="Endpoint path cho Streamable HTTP (mặc định: /mcp)",
    )
    return parser.parse_args()


def main() -> None:
    """Run the MCP server with the selected transport."""
    args = parse_args()
    settings = Settings.from_env()
    mcp = create_mcp_server(settings)

    if args.transport == "stdio":
        mcp.run(transport="stdio")
    else:
        mcp.run(
            transport="streamable-http",
            host=args.host,
            port=args.port,
            streamable_http_path=args.path,
        )


if __name__ == "__main__":
    main()
