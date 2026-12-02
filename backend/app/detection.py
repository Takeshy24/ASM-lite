"""Evidence-only rules shared by monitoring and deterministic test fixtures."""
import re


def candidates(observations, previous_hosts):
    results = []
    for observation in observations:
        if not observation.get('complete', True) or observation.get('error'):
            continue
        evidence = {k: observation[k] for k in ('http_status', 'title', 'server', 'tls', 'technologies', 'port') if k in observation}
        host = observation['fqdn']
        port = observation['port']
        def add(category, severity, recommendation):
            results.append({'fqdn': host, 'port': port, 'category': category, 'severity': severity,
                            'evidence': evidence, 'explanation': 'Hallazgo candidato basado en evidencia observada; requiere validación contextual.',
                            'recommendation': recommendation, 'confidence': 0.0})
        tls = observation.get('tls') or {}
        days = tls.get('days_left')
        if tls.get('expired') or isinstance(days, (int, float)) and days < 0:
            add('certificado_expirado', 'Alta', 'Renovar el certificado y verificar la cadena de confianza.')
        elif tls.get('self_signed') or tls.get('legacy_protocols') or tls.get('weak_ciphers') or isinstance(days, (int, float)) and days < 30:
            add('certificado_debil', 'Media', 'Validar confianza y vencimiento, y deshabilitar protocolos y cifrados obsoletos.')
        server = str(observation.get('server', ''))
        if re.search(r'Apache/2\.2(?:\.|\b)|PHP/(?:5\.[0-6]|7\.[0-3])(?:\.|\b)|Python/2\.7(?:\.|\b)', server, re.I):
            evidence['eol_policy'] = 'Banner de rama sin soporte upstream; comprobar backports y soporte del proveedor antes de confirmar.'
            add('tecnologia_obsoleta', 'Media', 'Confirmar versión y soporte con el propietario; planificar actualización si corresponde.')
        if re.search(r'\b(admin|login|phpmyadmin|sign in|administraci[oó]n)\b', str(observation.get('title', '')), re.I):
            add('login_expuesto', 'Media', 'Confirmar necesidad de exposición y restringir el acceso administrativo cuando corresponda.')
        if host not in previous_hosts:
            add('subdominio_olvidado', 'Media', 'Confirmar propietario y registrar el activo en el inventario autorizado.')
        if port in {8080, 8443} and (host, port) not in previous_hosts.get(host, set()):
            add('servicio_expuesto', 'Media', 'Validar la necesidad del servicio y restringir su publicación si no está prevista.')
    return results


def demo_observations(cycle=1):
    """Explicit simulated fixture: no sockets, no public targets."""
    rows = [
        {'fqdn': 'admin.demo.asm.test', 'port': 443, 'protocol': 'https', 'http_status': 200, 'title': 'Admin login', 'server': 'Apache/2.2.34', 'technologies': ['Apache'], 'tls': {'expired': True}, 'complete': True},
        {'fqdn': 'web.demo.asm.test', 'port': 443, 'protocol': 'https', 'http_status': 200, 'title': 'Sitio de laboratorio', 'server': 'nginx', 'technologies': ['nginx'], 'tls': {'days_left': 20}, 'complete': True},
    ]
    if cycle == 2:
        rows[1] = {'fqdn': 'new.demo.asm.test', 'port': 8080, 'protocol': 'http', 'http_status': 200, 'title': 'Servicio de laboratorio', 'server': 'Python/2.7.18', 'technologies': ['Python'], 'complete': True}
    return rows
