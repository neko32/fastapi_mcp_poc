# Lint, format check, tests with coverage (HTML -> docs/coverage), dependency audit.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
uv run ruff check .
uv run ruff format --check .
uv run pytest --cov --cov-report=term --cov-report=html
uv export --format requirements-txt --no-hashes --no-emit-project -q -o "$env:TEMP\order-poc-req.txt"
uv run pip-audit -r "$env:TEMP\order-poc-req.txt" --disable-pip --no-deps
