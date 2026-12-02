param(
    [string]$ApiUrl = "http://127.0.0.1:8001",
    [string]$Username = "admin",
    [string]$Password = "ChangeMe!2026"
)

$ErrorActionPreference = "Stop"
$domain = "public-firing-range.appspot.com"
$source = "https://public-firing-range.appspot.com/"

$loginBody = @{ username = $Username; password = $Password } | ConvertTo-Json
$login = Invoke-RestMethod -Method Post -Uri "$ApiUrl/api/auth/login" -ContentType "application/json" -Body $loginBody
$headers = @{ Authorization = "Bearer $($login.access_token)" }

$scope = Invoke-RestMethod -Method Get -Uri "$ApiUrl/api/asm/scope" -Headers $headers
if (-not ($scope | Where-Object { $_.domain -eq $domain })) {
    $scopeBody = @{
        domain = $domain
        owner = "Google Firing Range - testbed publico"
        authorization_ref = "PUBLIC-TESTBED: https://github.com/google/firing-range"
        enabled = $true
    } | ConvertTo-Json
    Invoke-RestMethod -Method Post -Uri "$ApiUrl/api/asm/scope" -Headers $headers -ContentType "application/json" -Body $scopeBody | Out-Null
}

$findings = @(
    @{
        fqdn = $domain; port = 443; category = "cors_inseguro"; severity = "Alta"; confidence = 1.0
        evidence = @{ source_url = "${source}cors/index.html"; published_case = "CORS insecure dynamic origin and null origin tests"; dataset = "Google Firing Range v0.48" }
        explanation = "El testbed publico documenta respuestas CORS deliberadamente inseguras para validar capacidades de deteccion."
        recommendation = "En un sistema real, validar origenes con una lista exacta y no combinar origenes amplios con credenciales."
    },
    @{
        fqdn = $domain; port = 443; category = "xss_reflejado"; severity = "Alta"; confidence = 1.0
        evidence = @{ source_url = "${source}reflected/index.html"; published_case = "Reflected XSS across HTML, CSS, event and JavaScript contexts"; dataset = "Google Firing Range v0.48" }
        explanation = "El testbed publica variantes de XSS reflejado en multiples contextos para comprobar herramientas de seguridad web."
        recommendation = "En una aplicacion real, aplicar codificacion contextual de salida, validacion de entrada y una CSP restrictiva."
    },
    @{
        fqdn = $domain; port = 443; category = "hsts_inseguro"; severity = "Media"; confidence = 1.0
        evidence = @{ source_url = "${source}stricttransportsecurity/index.html"; published_case = "Missing and weak HSTS header variants"; dataset = "Google Firing Range v0.48" }
        explanation = "La pagina de pruebas incluye cabeceras HSTS ausentes o debiles como casos de deteccion publicados."
        recommendation = "En produccion, habilitar Strict-Transport-Security con max-age suficiente, includeSubDomains y evaluacion de preload."
    },
    @{
        fqdn = $domain; port = 443; category = "libreria_vulnerable"; severity = "Alta"; confidence = 1.0
        evidence = @{ source_url = "${source}vulnerablelibraries/index.html"; published_case = "jQuery 1.8.1 vulnerable library test"; dataset = "Google Firing Range v0.48" }
        explanation = "El testbed declara una version antigua de jQuery para evaluar deteccion por firma y comportamiento."
        recommendation = "Mantener dependencias inventariadas, actualizar a versiones soportadas y comprobar avisos de seguridad del proveedor."
    },
    @{
        fqdn = $domain; port = 443; category = "contenido_mixto"; severity = "Media"; confidence = 1.0
        evidence = @{ source_url = "${source}mixedcontent/index.html"; published_case = "HTTPS page loading a script over HTTP"; dataset = "Google Firing Range v0.48" }
        explanation = "El caso publicado carga un script HTTP desde una pagina HTTPS para representar contenido mixto."
        recommendation = "Servir todos los recursos mediante HTTPS, eliminar dependencias HTTP y aplicar Content-Security-Policy."
    }
)

$snapshot = @{
    domains = @($domain)
    source_label = "Google Firing Range v0.48 - public scanner testbed snapshot"
    assets = @(@{
        fqdn = $domain; port = 443; protocol = "https"; http_status = 200
        title = "Firing Range"; technologies = @("Google App Engine", "Java")
    })
    findings = $findings
} | ConvertTo-Json -Depth 8

$result = Invoke-RestMethod -Method Post -Uri "$ApiUrl/api/asm/lab-observations" -Headers $headers -ContentType "application/json" -Body $snapshot
$result | ConvertTo-Json -Depth 6
