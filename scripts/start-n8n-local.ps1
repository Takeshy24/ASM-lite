$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$env:N8N_USER_FOLDER = Join-Path $projectRoot "n8n\local-data"
$env:N8N_HOST = "127.0.0.1"
$env:N8N_PORT = "5680"
$env:N8N_PROTOCOL = "http"
$env:N8N_SECURE_COOKIE = "false"
$env:N8N_DIAGNOSTICS_ENABLED = "false"
$env:N8N_VERSION_NOTIFICATIONS_ENABLED = "false"
$env:N8N_TEMPLATES_ENABLED = "false"
$env:ASM_API_URL = "http://127.0.0.1:8001"
$env:ASM_AI_URL = "http://127.0.0.1:8002"
$env:SCANNER_URL = "http://127.0.0.1:8003"

New-Item -ItemType Directory -Force -Path $env:N8N_USER_FOLDER | Out-Null
Write-Host "ASM-Lite n8n: http://127.0.0.1:5680"
n8n start
