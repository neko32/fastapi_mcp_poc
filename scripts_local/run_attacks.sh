#!/usr/bin/env bash
# Send attack scenarios through Burp (127.0.0.1:8080). Usage: ./run_attacks.sh vulnerable|secure [--no-proxy]
set -euo pipefail
cd "$(dirname "$0")/.."
target="${1:?usage: $0 vulnerable|secure [--no-proxy]}"; shift
exec uv run python -m attacks.run_attacks --target "$target" "$@"
