#!/usr/bin/env bash
# Lint, format check, tests with coverage (HTML -> docs/coverage), dependency audit.
set -euo pipefail
cd "$(dirname "$0")/.."
uv run ruff check .
uv run ruff format --check .
uv run pytest --cov --cov-report=term --cov-report=html
req=$(mktemp)
uv export --format requirements-txt --no-hashes --no-emit-project -q -o "$req"
uv run pip-audit -r "$req" --disable-pip --no-deps
