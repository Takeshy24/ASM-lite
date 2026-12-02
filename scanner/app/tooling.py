"""Bounded adapters for CT, DNS and vendor CLIs. No shell interpolation."""
import ipaddress
import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import httpx
from fastapi import HTTPException


def ct_names(root, content):
    names = {root}
    for record in content:
        for name in str(record.get('name_value', '')).splitlines():
            host = name.strip().lower().removeprefix('*.').rstrip('.')
            if (host == root or host.endswith('.' + root)) and re.fullmatch(r'[a-z0-9.-]{1,253}', host):
                names.add(host)
    return sorted(names)


def discovery(root, gate, resolve):
    root = gate(root)
    if os.getenv('ASM_CT_ENABLED', 'false').lower() != 'true':
        raise HTTPException(409, 'Descubrimiento CT deshabilitado; configure aprobación y ASM_CT_ENABLED.')
    warnings = []
    names = [root]
    try:
        with httpx.Client(timeout=15, follow_redirects=False, trust_env=False) as client:
            with client.stream('GET', 'https://crt.sh/', params={'q': '%.' + root, 'output': 'json'}) as response:
                response.raise_for_status()
                payload = bytearray()
                for chunk in response.iter_bytes():
                    payload.extend(chunk)
                    if len(payload) > 2_000_000:
                        raise ValueError('Respuesta CT superior a 2 MB')
        content = json.loads(payload)
        if not isinstance(content, list):
            raise ValueError('Respuesta CT inválida')
        names = ct_names(root, content)
    except (httpx.HTTPError, ValueError) as exc:
        warnings.append('CT no disponible: ' + type(exc).__name__)
    maximum = min(50, max(1, int(os.getenv('ASM_MAX_DISCOVERED_HOSTS', '20'))))
    if len(names) > maximum:
        warnings.append('Descubrimiento truncado al límite configurado')
    candidates = []
    for host in names[:maximum]:
        gate(host)
        try:
            candidates.append({'fqdn': host, 'addresses': resolve(host), 'resolved': True})
        except HTTPException:
            candidates.append({'fqdn': host, 'addresses': [], 'resolved': False})
    return {'root': root, 'source': 'crt.sh+DNS', 'candidates': candidates, 'warnings': warnings,
            'complete': not warnings, 'network_probe': False}


def explicit_probe_host(host, gate):
    host = gate(host)
    explicit = {h.strip().lower().rstrip('.') for h in os.getenv('ASM_LAB_HOST_ALLOWLIST', '').split(',') if h.strip()}
    if host not in explicit:
        raise HTTPException(403, 'El FQDN requiere autorización explícita en ASM_LAB_HOST_ALLOWLIST; CT no autoriza un sondeo.')
    return host


def tools_available():
    return {'projectdiscovery_httpx': bool(shutil.which(os.getenv('ASM_HTTPX_BIN', 'httpx-pd'))),
            'testssl': bool(shutil.which(os.getenv('ASM_TESTSSL_BIN', 'testssl.sh')))}


def normalize_tls(records):
    result = {'expired': False, 'self_signed': False, 'legacy_protocols': [], 'weak_ciphers': [], 'evidence': []}
    if isinstance(records, dict):
        records = records.get('scanResult', [])
        records = [r for scan in records for value in scan.values() if isinstance(value, list) for r in value if isinstance(r, dict)]
    for record in records:
        identifier = str(record.get('id', ''))
        finding = str(record.get('finding', ''))
        level = str(record.get('severity', '')).upper()
        if level in {'HIGH', 'CRITICAL', 'MEDIUM', 'LOW', 'WARN'}:
            result['evidence'].append({'id': identifier, 'severity': level, 'finding': finding[:500]})
        if 'expir' in identifier.lower() and level in {'HIGH', 'CRITICAL'}:
            result['expired'] = True
        if 'cert_notAfter' in identifier:
            match=re.search(r'\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?',finding)
            if match:
                expiry=datetime.fromisoformat(match.group()).replace(tzinfo=timezone.utc)
                result['tls_expires_at']=expiry.isoformat()
                result['days_left']=(expiry-datetime.now(timezone.utc)).days
                result['expired']=result['days_left']<0
        if re.search(r'self[- ]signed',finding,re.I) and not re.search(r'not self[- ]signed',finding,re.I):
            result['self_signed'] = True
        if identifier in {'TLS1', 'TLS1_1', 'SSLv2', 'SSLv3'} and re.search(r'\boffered\b', finding, re.I) and not re.search(r'not offered|not supported', finding, re.I):
            result['legacy_protocols'].append(identifier)
        if re.search(r'RC4|3DES|NULL|EXPORT', identifier + ' ' + finding, re.I) and level in {'HIGH', 'CRITICAL', 'MEDIUM'}:
            result['weak_ciphers'].append(identifier)
    return result


def cli_observe(host, port, gate, resolve):
    host = explicit_probe_host(host, gate)
    addresses = resolve(host)
    # Pin the validated address for BOTH tools, retaining original Host and SNI.
    address = addresses[0]
    ipaddress.ip_address(address)
    ip_url = '[' + address + ']' if ':' in address else address
    httpx_bin = shutil.which(os.getenv('ASM_HTTPX_BIN', 'httpx-pd'))
    tls_bin = shutil.which(os.getenv('ASM_TESTSSL_BIN', 'testssl.sh'))
    if not httpx_bin or (port in {443, 8443} and not tls_bin):
        raise HTTPException(503, 'Instale ProjectDiscovery httpx y testssl.sh o utilice el contenedor scanner. No se ejecutó un sustituto.')
    scheme = 'https' if port in {443, 8443} else 'http'
    command = [httpx_bin, '-u', f'{scheme}://{ip_url}:{port}', '-H', f'Host: {host}', '-sni', host,
               '-json', '-silent', '-status-code', '-title', '-tech-detect', '-include-response-header',
               '-threads', '1', '-rate-limit', '1', '-timeout', '8', '-retries', '0', '-no-fallback-scheme',
               '-no-stdin', '-disable-update-check', '-response-size-to-read', '200000', '-H', 'User-Agent: ASM-Lite-Authorized/1.0']
    try:
        gate(host)
        completed = subprocess.run(command, capture_output=True, text=True, timeout=25, check=True, shell=False)
        if len(completed.stdout) > 1_000_000:
            raise ValueError('Salida httpx demasiado grande')
        lines = [json.loads(line) for line in completed.stdout.splitlines() if line.strip()]
        if not lines:
            return {'fqdn': host, 'port': port, 'protocol': scheme, 'error': 'Sin respuesta verificable', 'complete': False}
        raw = lines[0]
        headers = raw.get('header', raw.get('headers', {})) or {}
        result = {'fqdn': host, 'port': port, 'protocol': scheme, 'ip_address': address,
                  'http_status': raw.get('status_code', raw.get('status-code')),
                  'title': str(raw.get('title', ''))[:512], 'technologies': raw.get('tech', []),
                  'server': str(raw.get('webserver', headers.get('server', '')))[:300],
                  'headers': headers, 'source': 'ProjectDiscovery httpx', 'complete': True}
        # Redirects are recorded, never followed; a shared host is never enumerated by IP.
        location = raw.get('location', headers.get('location'))
        if location:
            result['redirect_location'] = str(location)[:1000]
            result['redirect_followed'] = False
        if tls_bin and scheme == 'https':
            with tempfile.TemporaryDirectory(prefix='asm_tls_') as folder:
                target = Path(folder) / 'tls.json'
                gate(host)
                if resolve(host) != addresses:
                    raise ValueError('La resolución DNS cambió antes del análisis TLS')
                cmd = [tls_bin, '--quiet', '--warnings', 'batch', '--protocols', '--server-defaults',
                       '--server-preference', '--ip', address, '--jsonfile', str(target), f'{host}:{port}']
                tls = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False, shell=False)
                if not target.exists() or target.stat().st_size > 2_000_000 or tls.returncode not in (0, 1):
                    raise ValueError('testssl.sh no produjo un resultado verificable')
                result['tls'] = normalize_tls(json.loads(target.read_text(encoding='utf-8')))
                if result['tls'].get('tls_expires_at'):
                    result['tls_expires_at']=result['tls']['tls_expires_at']
        return result
    except (subprocess.SubprocessError, ValueError, OSError) as exc:
        return {'fqdn': host, 'port': port, 'protocol': scheme, 'error': type(exc).__name__, 'complete': False}
