#!/usr/bin/env bash
# Start the vulnerable app on 127.0.0.1:8000 (loopback only).
set -euo pipefail
cd "$(dirname "$0")/.."
exec uv run uvicorn --factory order_mcp_poc.app_vulnerable:create_app --host 127.0.0.1 --port 8000
