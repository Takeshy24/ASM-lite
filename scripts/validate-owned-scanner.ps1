$ErrorActionPreference='Stop'
$taskRoot=Split-Path -Parent $PSScriptRoot
$taskLab=Join-Path $taskRoot 'tmp/master-validation/owned-lab'
New-Item -ItemType Directory -Force -Path $taskLab | Out-Null
$taskPython=Join-Path $taskRoot 'backend/.venv/Scripts/python.exe'
& $taskPython -m pip install 'cryptography>=44,<49'
& $taskPython (Join-Path $taskRoot 'scanner/lab/generate_cert.py') $taskLab
Copy-Item -LiteralPath (Join-Path $taskRoot 'scanner/lab/server.py') -Destination (Join-Path $taskLab 'server.py')
Copy-Item -LiteralPath (Join-Path $taskRoot 'scanner/lab/validate_inside.py') -Destination (Join-Path $taskLab 'validate.py')
docker build -q -t asm-lite-scanner:20261121 (Join-Path $taskRoot 'scanner')
if ($LASTEXITCODE -ne 0) { throw 'La compilación del scanner falló.' }
docker network create asm-owned-lab-20261121 2>$null | Out-Null
docker run --rm -d --name asm-owned-fixture-20261121 --network asm-owned-lab-20261121 --network-alias admin.lab.asm.test -v "${taskLab}:/lab:ro" asm-lite-scanner:20261121 python /lab/server.py
try {
 docker run --rm --network asm-owned-lab-20261121 -v "${taskLab}:/lab:ro" asm-lite-scanner:20261121 python /lab/validate.py | Set-Content -LiteralPath (Join-Path $taskRoot 'output/validation/scanner-owned-lab.json') -Encoding utf8
 if ($LASTEXITCODE -ne 0) { throw 'Falló la validación del laboratorio.' }
} finally {
 docker stop asm-owned-fixture-20261121 | Out-Null
 docker network rm asm-owned-lab-20261121 | Out-Null
}
