# Send attack scenarios through Burp (127.0.0.1:8080). Usage: .\run_attacks.ps1 vulnerable|secure [--no-proxy]
param([Parameter(Mandatory)][ValidateSet("vulnerable","secure")][string]$Target, [switch]$NoProxy)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$extra = @(); if ($NoProxy) { $extra += "--no-proxy" }
uv run python -m attacks.run_attacks --target $Target @extra
