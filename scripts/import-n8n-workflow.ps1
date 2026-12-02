$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$env:N8N_USER_FOLDER = Join-Path $projectRoot "n8n\local-data"
$env:N8N_DIAGNOSTICS_ENABLED = "false"
$env:N8N_VERSION_NOTIFICATIONS_ENABLED = "false"
$env:N8N_TEMPLATES_ENABLED = "false"
$workflowPath = Join-Path $projectRoot "n8n\workflows\asm-weekly.json"

New-Item -ItemType Directory -Force -Path $env:N8N_USER_FOLDER | Out-Null
n8n import:workflow --input=$workflowPath
