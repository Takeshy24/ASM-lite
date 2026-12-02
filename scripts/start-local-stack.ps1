$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
$secretPath=Join-Path $projectRoot 'n8n/local-data/service-token.txt'
if (!(Test-Path $secretPath)) { [IO.File]::WriteAllText($secretPath,[guid]::NewGuid().ToString('N')+[guid]::NewGuid().ToString('N')) }
$env:ASM_SERVICE_TOKEN=[IO.File]::ReadAllText($secretPath).Trim()
$env:N8N_USER_FOLDER=Join-Path $projectRoot 'n8n/local-data'
$env:N8N_HOST='127.0.0.1'
$env:N8N_PORT='5680'
$env:N8N_RUNNERS_BROKER_PORT='5681'
$env:N8N_SECURE_COOKIE='false'
$env:N8N_DIAGNOSTICS_ENABLED='false'
$env:N8N_BLOCK_ENV_ACCESS_IN_NODE='false'
$env:ASM_API_URL='http://127.0.0.1:8001'
$env:ASM_N8N_URL='http://127.0.0.1:5680'
$env:ASM_UI_URL='http://127.0.0.1:5173'
function Start-Local($port,$file,$arguments,$dir,$name) {
 if (!(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)) {
  Start-Process -FilePath $file -ArgumentList $arguments -WorkingDirectory $dir -WindowStyle Hidden -RedirectStandardOutput (Join-Path $projectRoot "output/$name.stdout.log") -RedirectStandardError (Join-Path $projectRoot "output/$name.stderr.log")
 }
}
Start-Local 8001 (Join-Path $projectRoot 'backend/.venv/Scripts/python.exe') '-m uvicorn app.main:app --host 127.0.0.1 --port 8001' (Join-Path $projectRoot 'backend') 'api-local'
Start-Local 8002 (Join-Path $projectRoot 'ai-service/.venv/Scripts/python.exe') '-m uvicorn app.main:app --host 127.0.0.1 --port 8002' (Join-Path $projectRoot 'ai-service') 'ai-local'
Start-Local 5680 'cmd.exe' '/c n8n.cmd start' $projectRoot 'n8n-local'
$env:ASM_SCAN_ENABLED='false'
$env:ASM_SCANNER_MODE='disabled'
Start-Local 8003 (Join-Path $projectRoot 'backend/.venv/Scripts/python.exe') '-m uvicorn app.main:app --host 127.0.0.1 --port 8003' (Join-Path $projectRoot 'scanner') 'scanner-local'
Start-Local 8502 (Join-Path $projectRoot 'backend/.venv/Scripts/python.exe') '-m streamlit run app.py --server.address 127.0.0.1 --server.port 8502' (Join-Path $projectRoot 'streamlit_app') 'streamlit-local'
Write-Host 'ASM Lite Streamlit: http://127.0.0.1:8502'

Start-Local 5173 'cmd.exe' '/c npm run dev -- --host 127.0.0.1' (Join-Path $projectRoot 'frontend') 'frontend-local'
