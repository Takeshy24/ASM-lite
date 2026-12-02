"""Laboratory-only web/TLS observation adapter for ASM-Lite.

This service intentionally has no discovery, port sweep, brute force, crawling,
or redirect following. It can only observe explicitly allowlisted hosts after all
operational approvals are supplied through environment variables.
"""
from __future__ import annotations

import os
import re
import socket
import ssl
import ipaddress
import secrets
from datetime import datetime, timezone
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException, Depends, Header
from pydantic import BaseModel, Field
from app.tooling import cli_observe, discovery, tools_available

app = FastAPI(title="ASM-Lite laboratory scanner", version="1.0.0")
ALLOWED_PORTS = {80, 443, 8080, 8443}


def service_token(authorization: str = Header(default='')):
    expected = os.getenv('ASM_SERVICE_TOKEN', '')
    if not expected or not secrets.compare_digest(authorization, 'Bearer '+expected):
        raise HTTPException(401, 'Token de servicio del scanner requerido')


class ScanRequest(BaseModel):
    domain: str = Field(min_length=4, max_length=253)
    ports: list[int] = Field(default_factory=lambda: [443], max_length=4)
    confirmation: Literal["LAB-AUTHORIZED"]


def is_public_address(value: str) -> bool:
    """Reject internal, loopback, link-local, multicast and metadata targets."""
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    return not any((address.is_private, address.is_loopback, address.is_link_local,
                    address.is_multicast, address.is_reserved, address.is_unspecified))


def resolve_authorized_host(host: str) -> list[str]:
    """Resolve immediately before connecting and validate every returned address."""
    try:
        addresses = sorted({item[4][0] for item in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)})
    except socket.gaierror as exc:
        raise HTTPException(422, "No fue posible resolver el objetivo autorizado") from exc
    allow_private = os.getenv("ASM_LAB_ALLOW_PRIVATE", "false").lower() == "true"
    forbidden = any((ipaddress.ip_address(item).is_loopback or ipaddress.ip_address(item).is_link_local or
                     ipaddress.ip_address(item).is_multicast or ipaddress.ip_address(item).is_unspecified or
                     ipaddress.ip_address(item).is_reserved) for item in addresses)
    if not addresses or forbidden or (not allow_private and any(not is_public_address(item) for item in addresses)):
        raise HTTPException(403, "Resolución bloqueada: destino interno, reservado o de metadatos")
    return addresses


def validate_redirect(location: str, original_host: str) -> str:
    """Validate a redirect without following it; callers may submit it as a new gated target."""
    from urllib.parse import urljoin, urlparse
    target = urlparse(urljoin(f"https://{original_host}/", location))
    if target.scheme not in {"http", "https"} or not target.hostname:
        raise HTTPException(403, "Redirección no válida")
    redirected = require_lab_gate(target.hostname)
    resolve_authorized_host(redirected)
    return redirected


def normalize_host(value: str) -> str:
    host = value.strip().lower().rstrip(".")
    if not re.fullmatch(r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", host):
        raise HTTPException(422, "Dominio de laboratorio no válido")
    return host


def configured_roots() -> set[str]:
    return {normalize_host(x) for x in os.getenv("ASM_LAB_ALLOWLIST", "").split(",") if x.strip()}


def require_lab_gate(host: str) -> str:
    enabled = os.getenv("ASM_SCAN_ENABLED", "false").lower() == "true"
    mode = os.getenv("ASM_SCANNER_MODE", "disabled").lower()
    approved = os.getenv("ASM_IDS_WINDOW_APPROVED", "").lower() == "true"
    authorization = os.getenv("ASM_LAB_AUTHORIZATION_REF", "").strip()
    source_ip = os.getenv("ASM_FIXED_SOURCE_IP", "").strip()
    roots = configured_roots()
    if not (enabled and mode == "laboratory" and approved and authorization and source_ip and roots):
        raise HTTPException(409, "Scanner bloqueado: requiere modo laboratory, alcance, autorización, ventana IDS e IP fija.")
    # New deployments must supply a real UTC time interval, checked before each action.
    start, end = os.getenv('ASM_SCAN_WINDOW_START'), os.getenv('ASM_SCAN_WINDOW_END')
    if start or end:
        try:
            first = datetime.fromisoformat(start.replace('Z', '+00:00'))
            last = datetime.fromisoformat(end.replace('Z', '+00:00'))
            if first.tzinfo is None or last.tzinfo is None or not first <= datetime.now(timezone.utc) <= last:
                raise ValueError('Fuera de ventana')
        except (ValueError, AttributeError):
            raise HTTPException(409, 'Ventana UTC inválida o fuera del intervalo aprobado')
    host = normalize_host(host)
    if not any(host == root or host.endswith("." + root) for root in roots):
        raise HTTPException(403, "Objetivo fuera del alcance de laboratorio autorizado")
    return host


def tls_observation(host: str, port: int) -> dict:
    if port not in {443, 8443}:
        return {"applicable": False}
    context = ssl.create_default_context()
    try:
        with socket.create_connection((host, port), timeout=5) as raw:
            with context.wrap_socket(raw, server_hostname=host) as wrapped:
                cert = wrapped.getpeercert()
                expires = cert.get("notAfter")
                expiry = datetime.strptime(expires, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc).isoformat() if expires else None
                return {"applicable": True, "protocol": wrapped.version(), "tls_expires_at": expiry, "issuer": cert.get("issuer", [])}
    except Exception as exc:
        return {"applicable": True, "error": type(exc).__name__}


def observe(host: str, port: int) -> dict:
    resolved_addresses = resolve_authorized_host(host)
    scheme = "https" if port in {443, 8443} else "http"
    url = f"{scheme}://{host}:{port}/"
    result = {"fqdn": host, "resolved_addresses": resolved_addresses, "port": port, "protocol": scheme, "observed_at": datetime.now(timezone.utc).isoformat(), "tls": tls_observation(host, port)}
    try:
        with httpx.Client(timeout=5, follow_redirects=False, trust_env=False, verify=True) as client:
            response = client.get(url, headers={"User-Agent": "ASM-Lite-Lab-Observer/1.0"})
        title_match = re.search(r"<title[^>]*>\s*(.*?)\s*</title>", response.text[:200_000], re.I | re.S)
        redirect_target = None
        if response.is_redirect and response.headers.get("location"):
            redirect_target = validate_redirect(response.headers["location"], host)
        result.update({"http_status": response.status_code, "title": re.sub(r"\s+", " ", title_match.group(1)).strip()[:512] if title_match else None, "redirect_target": redirect_target, "headers": {key: response.headers[key] for key in ("server", "content-type") if key in response.headers}})
    except Exception as exc:
        result["http_error"] = type(exc).__name__
    return result


@app.get("/health")
def health():
    return {"status": "ok", "mode": os.getenv("ASM_SCANNER_MODE", "disabled"), "network_observation_enabled": os.getenv("ASM_SCAN_ENABLED", "false").lower() == "true", 'tools': tools_available()}


@app.post("/scan", dependencies=[Depends(service_token)])
def scan(request: ScanRequest):
    host = require_lab_gate(request.domain)
    if not request.ports or any(port not in ALLOWED_PORTS for port in request.ports):
        raise HTTPException(422, "Sólo se permiten puertos web/TLS de laboratorio: 80, 443, 8080, 8443")
    if not os.getenv('ASM_SCAN_WINDOW_START') or not os.getenv('ASM_SCAN_WINDOW_END'):
        raise HTTPException(409, 'Configure inicio y fin UTC de la ventana aprobada')
    return {"mode": "laboratory", "authorization_ref": os.getenv("ASM_LAB_AUTHORIZATION_REF"), "observations": [cli_observe(host, port, require_lab_gate, resolve_authorized_host) for port in sorted(set(request.ports))]}


class DiscoveryRequest(BaseModel):
    domain: str = Field(min_length=4, max_length=253)
    confirmation: Literal['LAB-AUTHORIZED']


@app.post('/discover', dependencies=[Depends(service_token)])
def discover(request: DiscoveryRequest):
    if not os.getenv('ASM_SCAN_WINDOW_START') or not os.getenv('ASM_SCAN_WINDOW_END'):
        raise HTTPException(409, 'Configure inicio y fin UTC de la ventana aprobada')
    return discovery(request.domain, require_lab_gate, resolve_authorized_host)
