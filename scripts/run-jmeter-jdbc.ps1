param(
 [ValidateSet('smoke','read5','read10','write5')][string]$Profile='smoke',
 [string]$JMeterHome='C:\Users\USER\Downloads\apache-jmeter-5.6.3\apache-jmeter-5.6.3'
)
$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
$driverDir=Join-Path $projectRoot 'performance/lib'
New-Item -ItemType Directory -Force $driverDir | Out-Null
$jar=Join-Path $driverDir 'sqlite-jdbc-3.54.1.0.jar'
$url='https://repo.maven.apache.org/maven2/org/xerial/sqlite-jdbc/3.54.1.0/sqlite-jdbc-3.54.1.0.jar'
if (!(Test-Path $jar)) { Invoke-WebRequest $url -OutFile $jar }
$expectedHash=(Invoke-WebRequest ($url+'.sha256')).Content.Trim().ToLower()
if ((Get-FileHash -LiteralPath $jar -Algorithm SHA256).Hash.ToLower() -ne $expectedHash) {throw 'Checksum JDBC incorrecto'}
$cfg=@{smoke=@(1,1,5);read5=@(5,2,20);read10=@(10,3,20);write5=@(5,2,10)}[$Profile]
$resultDir=Join-Path $projectRoot ('output/jmeter-jdbc/'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'-'+$Profile+'-'+[guid]::NewGuid().ToString('N').Substring(0,6))
$python=Join-Path $projectRoot 'backend/.venv/Scripts/python.exe'
$prepareArgs=@((Join-Path $projectRoot 'performance/prepare_jdbc.py'),'--directory',$resultDir)
if($Profile -eq 'write5'){$prepareArgs+='--writes'}
& $python @prepareArgs
if($LASTEXITCODE -ne 0){throw 'No se pudo preparar la base'}
& (Join-Path $JMeterHome 'bin/jmeter.bat') -n -t (Join-Path $projectRoot 'performance/asm-lite-jdbc.jmx') -q (Join-Path $resultDir 'jdbc.properties') "-Juser.classpath=$jar" "-Jjdbc_jar=$jar" "-Jusers=$($cfg[0])" "-Jramp=$($cfg[1])" "-Jloops=$($cfg[2])" "-Jwrites=$($Profile -eq 'write5')" -Jjmeter.save.saveservice.output_format=csv -Jjmeter.save.saveservice.print_field_names=true -Jjmeter.save.saveservice.response_data=false -Jjmeter.save.saveservice.samplerData=false -Jjmeter.reportgenerator.overall_granularity=1000 -l (Join-Path $resultDir 'samples.jtl') -j (Join-Path $resultDir 'jmeter.log') -e -o (Join-Path $resultDir 'dashboard')
if($LASTEXITCODE -ne 0){throw "JMeter terminó con $LASTEXITCODE"}
$samples=@(Import-Csv (Join-Path $resultDir 'samples.jtl'))
$expected=$cfg[0]*$cfg[2]*$(if($Profile -eq 'write5'){13}else{7})
$errors=@($samples | Where-Object success -ne 'true').Count
$meta=Get-Content (Join-Path $resultDir 'database.json') -Raw | ConvertFrom-Json
$manifest=@{profile=$Profile;users=$cfg[0];ramp_seconds=$cfg[1];loops=$cfg[2];pause_ms=20;samples=$samples.Count;expected_samples=$expected;errors=$errors;database=$meta;driver_sha256=$expectedHash;status=$(if($errors -eq 0 -and $samples.Count -eq $expected){'passed'}else{'failed'})}
$manifest|ConvertTo-Json -Depth 6|Set-Content (Join-Path $resultDir 'manifest.json') -Encoding utf8
$manifest|ConvertTo-Json -Depth 6
if($manifest.status -ne 'passed'){throw "Prueba SQL fallida. Revisar $resultDir"}
