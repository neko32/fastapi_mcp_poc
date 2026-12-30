#!/usr/bin/env bash
# Install dependencies and create .env with a random JWT secret (once).
set -euo pipefail
cd "$(dirname "$0")/.."
uv sync
if [ ! -f .env ]; then
  secret=$(uv run python -c "import secrets; print(secrets.token_urlsafe(48))")
  sed "s|^ORDER_POC_JWT_SECRET=.*|ORDER_POC_JWT_SECRET=${secret}|" .env.example > .env
  echo "Created .env with a random secret."
else
  echo ".env already exists; leaving it as is."
fi
