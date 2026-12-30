# Print a demo JWT. Usage: .\issue_token.ps1 alice
param([Parameter(Mandatory)][string]$User)
Set-Location (Join-Path $PSScriptRoot "..")
uv run python -m order_mcp_poc.tokens $User
