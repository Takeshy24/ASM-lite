param(
    [string]$ApiUrl = "http://127.0.0.1:8001",
    [string]$Username = "admin",
    [string]$Password = "ChangeMe!2026"
)

$ErrorActionPreference = "Stop"
$rootDomain = "badssl.com"
$repository = "https://github.com/chromium/badssl.com"

$login = Invoke-RestMethod -Method Post -Uri "$ApiUrl/api/auth/login" -ContentType "application/json" -Body (@{
    username = $Username; password = $Password
} | ConvertTo-Json)
$headers = @{ Authorization = "Bearer $($login.access_token)" }

$scope = Invoke-RestMethod -Method Get -Uri "$ApiUrl/api/asm/scope" -Headers $headers
if (-not ($scope | Where-Object { $_.domain -eq $rootDomain })) {
    Invoke-RestMethod -Method Post -Uri "$ApiUrl/api/asm/scope" -Headers $headers -ContentType "application/json" -Body (@{
        domain = $rootDomain
        owner = "badssl.com - public TLS testbed"
        authorization_ref = "PUBLIC-TESTBED: $repository"
        enabled = $true
    } | ConvertTo-Json) | Out-Null
}

$assets = @(
    @{ fqdn = "self-signed.badssl.com"; port = 443; protocol = "https"; title = "self-signed.badssl.com"; technologies = @("TLS testbed") },
    @{ fqdn = "expired.badssl.com"; port = 443; protocol = "https"; title = "expired.badssl.com"; technologies = @("TLS testbed") },
    @{ fqdn = "mixed.badssl.com"; port = 443; protocol = "https"; title = "mixed.badssl.com"; technologies = @("TLS testbed") },
    @{ fqdn = "rc4.badssl.com"; port = 443; protocol = "https"; title = "rc4.badssl.com"; technologies = @("TLS testbed") },
    @{ fqdn = "hsts.badssl.com"; port = 443; protocol = "https"; title = "hsts.badssl.com"; technologies = @("TLS testbed", "HSTS") }
)

$findings = @(
    @{
        fqdn = "self-signed.badssl.com"; port = 443; category = "certificado_autofirmado"; severity = "Alta"; confidence = 1.0
        evidence = @{ source_url = "https://self-signed.badssl.com/"; published_case = "Self-signed certificate test"; dataset = "badssl.com public testbed" }
        explanation = "El subdominio esta publicado especificamente para representar un certificado TLS autofirmado."
        recommendation = "En produccion, usar un certificado emitido por una autoridad confiable y mantener una cadena completa."
    },
    @{
        fqdn = "expired.badssl.com"; port = 443; category = "certificado_expirado"; severity = "Alta"; confidence = 1.0
        evidence = @{ source_url = "https://expired.badssl.com/"; published_case = "Expired certificate test"; dataset = "badssl.com public testbed" }
        explanation = "El subdominio esta publicado como caso de certificado TLS expirado para validar controles de cliente."
        recommendation = "Automatizar la renovacion, alertar antes del vencimiento y verificar el despliegue de la nueva cadena."
    },
    @{
        fqdn = "mixed.badssl.com"; port = 443; category = "contenido_mixto"; severity = "Media"; confidence = 1.0
        evidence = @{ source_url = "https://mixed.badssl.com/"; published_case = "Mixed content test"; dataset = "badssl.com public testbed" }
        explanation = "El subdominio documenta un escenario HTTPS que incluye recursos inseguros para comprobar bloqueo de contenido mixto."
        recommendation = "Migrar todos los recursos a HTTPS y aplicar Content-Security-Policy con bloqueo de contenido inseguro."
    },
    @{
        fqdn = "rc4.badssl.com"; port = 443; category = "cifrado_obsoleto_rc4"; severity = "Alta"; confidence = 1.0
        evidence = @{ source_url = "https://rc4.badssl.com/"; published_case = "RC4 cipher test"; dataset = "badssl.com public testbed" }
        explanation = "El subdominio esta publicado para representar compatibilidad con el cifrado obsoleto RC4."
        recommendation = "Deshabilitar RC4 y permitir exclusivamente suites modernas compatibles con TLS 1.2 o TLS 1.3."
    }
)

$snapshot = @{
    domains = @($rootDomain)
    source_label = "badssl.com public TLS testbed documented snapshot"
    assets = $assets
    findings = $findings
} | ConvertTo-Json -Depth 8

Invoke-RestMethod -Method Post -Uri "$ApiUrl/api/asm/lab-observations" -Headers $headers -ContentType "application/json" -Body $snapshot | ConvertTo-Json -Depth 6
