# NetOps MCP Server (Nhóm 3 – MCP Server & Network Tools)

MCP Server cung cấp 3 công cụ chẩn đoán mạng nội bộ (`ping_host`, `dns_lookup`, `check_port`) theo chuẩn **Model Context Protocol (JSON-RPC 2.0)**, hỗ trợ cả **Streamable HTTP** (để kết nối với Nhóm 4) và **stdio** (để chạy cục bộ hoặc kiểm thử với MCP Inspector).

## Cấu trúc thư mục

```text
netops-mcp-server/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
└── services/
    └── mcp_tools/
        ├── __init__.py
        ├── config.py          # Đọc cấu hình từ biến môi trường / CLI
        ├── security.py        # Kiểm tra cú pháp host, giới hạn dải mạng (SSRF guard), audit log
        ├── tools.py           # Cài đặt 3 công cụ: ping_host, dns_lookup, check_port
        ├── server.py          # Khởi tạo MCPServer (Streamable HTTP & stdio)
        └── tests/             # Unit & integration tests (pytest)
```

## Cài đặt nhanh

Yêu cầu: **Python 3.10+** (nếu chạy MCP Inspector cần thêm **Node.js**).

```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Chạy MCP Server

### 1. Chế độ Streamable HTTP (mặc định – dùng kết nối Nhóm 4)

```powershell
python -m services.mcp_tools.server --transport streamable-http --host 127.0.0.1 --port 8000
```

Endpoint mặc định: `http://127.0.0.1:8000/mcp`

### 2. Chế độ stdio (chạy tiến trình con / local host)

```powershell
python -m services.mcp_tools.server --transport stdio
```

## Kiểm thử với MCP Inspector

Yêu cầu đã cài Node.js:

```powershell
# Kiểm thử kênh stdio
npx @modelcontextprotocol/inspector .\.venv\Scripts\python.exe -m services.mcp_tools.server --transport stdio

# Hoặc khởi động server Streamable HTTP trước, rồi mở Inspector:
npx @modelcontextprotocol/inspector
# Trên giao diện web Inspector: Add Servers -> Transport: streamable-http -> URL: http://127.0.0.1:8000/mcp -> Add & Connect
```

### Luồng kiểm thử mẫu trên MCP Inspector (7 ca)

Sau khi trạng thái chuyển sang **Connected**, vào tab **Tools**, bấm **Clear** ở cột **Messages** rồi chạy lần lượt 7 ca sau trước khi bấm **Export**:

| STT | Công cụ | Tham số đầu vào | Kết quả kỳ vọng |
| :--- | :--- | :--- | :--- |
| 1 | `dns_lookup` | `name`: `"ut.edu.vn"` | `isError: false`, trả về danh sách `ipv4` / `ipv6` |
| 2 | `check_port` | `host`: `"127.0.0.1"`, `port`: `8000` | `isError: false`, `"status": "open"` |
| 3 | `check_port` | `host`: `"127.0.0.1"`, `port`: `9999` | `isError: false`, `"status": "closed/filtered"` |
| 4 | `ping_host` | `host`: `"127.0.0.1"`, `count`: `2` | `isError: false`, `"reachable": true` |
| 5 | `ping_host` | `host`: `"8.8.8.8"`, `count`: `2` | `isError: true` (chặn IP ngoài dải mạng được phép) |
| 6 | `ping_host` | `host`: `"127.0.0.1; whoami"`, `count`: `2` | `isError: true` (chặn chèn lệnh / Command Injection) |
| 7 | `check_port` | `host`: `"127.0.0.1"`, `port`: `70000` | `isError: true` (chặn port ngoài phạm vi `1-65535`) |

## Chạy bộ kiểm thử tự động (pytest)

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## An toàn & Bảo mật (theo Chương 7)

- **Chống chèn lệnh (Command Injection):** Không dùng `shell=True`, từ chối ký tự đặc biệt (`;`, `&&`, `|`, `$()`, `` ` ``).
- **Giới hạn phạm vi mạng (Allowlist / Chống SSRF):** Chỉ cho phép `ping_host` và `check_port` truy cập các IP thuộc `ALLOWED_NETWORKS` (mặc định `127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `::1/128`).
- **Audit Log:** Mọi lần gọi công cụ (kể cả bị từ chối) đều được ghi log JSON ra `stderr` (không làm hỏng luồng `stdout` của `stdio` transport).
