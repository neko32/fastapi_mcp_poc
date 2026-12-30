#!/usr/bin/env bash
# Print a demo JWT. Usage: ./issue_token.sh alice
set -euo pipefail
cd "$(dirname "$0")/.."
exec uv run python -m order_mcp_poc.tokens "${1:?usage: $0 <user>}"
