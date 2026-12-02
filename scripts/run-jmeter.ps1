param(
 [ValidateSet('smoke','baseline','moderate','reports')][string]$Profile='smoke',
 [string]$JMeterHome='C:\Users\USER\Downloads\apache-jmeter-5.6.3\apache-jmeter-5.6.3',
 [string]$Username='admin',
 [string]$Password=$env:ASM_JMETER_PASSWORD
)
$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
if (!$Password) { throw 'Proporcione -Password o establezca ASM_JMETER_PASSWORD.' }
if ($Password -match '[\r\n]' -or $Username -match '[\r\n]') { throw 'Credenciales inválidas' }
$profiles=@{smoke=@(1,1,2,200);baseline=@(5,5,5,200);moderate=@(10,10,5,200);reports=@(2,2,1,200)}
$cfg=$profiles[$Profile]
$health=Invoke-RestMethod 'http://127.0.0.1:8001/health' -TimeoutSec 10
if ($health.status -ne 'ok') { throw 'La API no está disponible' }
# Validate credentials before load. Never store the response JWT in result files.
$null=Invoke-RestMethod 'http://127.0.0.1:8001/api/auth/login' -Method Post -ContentType 'application/json' -Body (@{username=$Username;password=$Password}|ConvertTo-Json)
$runId=(Get-Date -Format 'yyyyMMdd-HHmmss')+'-'+$Profile+'-'+[guid]::NewGuid().ToString('N').Substring(0,6)
$resultDir=Join-Path $projectRoot "output/jmeter/$runId"
New-Item -ItemType Directory -Force $resultDir | Out-Null
$propertyFile=Join-Path ([IO.Path]::GetTempPath()) ('asm-jmeter-'+[guid]::NewGuid().ToString('N')+'.properties')
function Escape-Property([string]$s) { $s=$s.Replace('\','\\'); -join ($s.ToCharArray() | ForEach-Object {if ([int]$_ -gt 127) {'\u{0:x4}' -f [int]$_} else {[string]$_}}) }
$properties=@("asm_username=$(Escape-Property $Username)","asm_password=$(Escape-Property $Password)","users=$($cfg[0])","ramp=$($cfg[1])","loops=$($cfg[2])","think_ms=$($cfg[3])","reports=$($Profile -eq 'reports')".ToLower(),
 'jmeter.save.saveservice.output_format=csv','jmeter.save.saveservice.print_field_names=true','jmeter.save.saveservice.response_data=false','jmeter.save.saveservice.samplerData=false','jmeter.save.saveservice.requestHeaders=false','jmeter.save.saveservice.responseHeaders=false','jmeter.reportgenerator.overall_granularity=1000')
[IO.File]::WriteAllLines($propertyFile,$properties,[Text.Encoding]::ASCII)
try {
 & (Join-Path $JMeterHome 'bin/jmeter.bat') -n -t (Join-Path $projectRoot 'performance/asm-lite-local.jmx') -q $propertyFile -l (Join-Path $resultDir 'samples.jtl') -j (Join-Path $resultDir 'jmeter.log') -e -o (Join-Path $resultDir 'dashboard')
 if ($LASTEXITCODE -ne 0) { throw "JMeter terminó con código $LASTEXITCODE" }
 $samples=@(Import-Csv (Join-Path $resultDir 'samples.jtl'))
 if (!$samples.Count) {throw 'JMeter no produjo muestras'}
 $failed=@($samples | Where-Object success -ne 'true')
 $expected=$cfg[0]*(1+8*$cfg[2]+$(if($Profile -eq 'reports'){3}else{0}))
 $manifest=[ordered]@{profile=$Profile;users=$cfg[0];ramp_seconds=$cfg[1];loops=$cfg[2];think_ms=$cfg[3];samples=$samples.Count;expected_samples=$expected;errors=$failed.Count;status=$(if($failed.Count -eq 0 -and $samples.Count -eq $expected){'passed'}else{'failed'});database='SQLite local';target='127.0.0.1:8001';tested_at=(Get-Date).ToString('o');scope='Authenticated API reads; login updates last_login and audit; optional reports';dashboard=(Join-Path $resultDir 'dashboard/index.html')}
 $manifest|ConvertTo-Json|Set-Content (Join-Path $resultDir 'manifest.json') -Encoding utf8
 $manifest|ConvertTo-Json
 if($manifest.status -ne 'passed'){throw "Prueba fallida. Revisar $resultDir"}
} finally { if(Test-Path -LiteralPath $propertyFile){Remove-Item -LiteralPath $propertyFile -Force} }
