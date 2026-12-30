# Install dependencies and create .env with a random JWT secret (once).
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
uv sync
if (-not (Test-Path .env)) {
    $secret = uv run python -c "import secrets; print(secrets.token_urlsafe(48))"
    (Get-Content .env.example) -replace '^ORDER_POC_JWT_SECRET=.*', "ORDER_POC_JWT_SECRET=$secret" | Set-Content -Encoding utf8NoBOM .env
    Write-Host "Created .env with a random secret."
} else { Write-Host ".env already exists; leaving it as is." }
