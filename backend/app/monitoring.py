"""Auditable ASM monitoring, explicit demo, bounded live scanner and n8n stages."""
import json
import os
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

import httpx
from fastapi import Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.detection import candidates, demo_observations


class MonitorInput(BaseModel):
    mode: Literal['demo', 'authorized'] = 'demo'
    domain: str = Field(default='demo.asm.test', min_length=4, max_length=253)
    justification: str = Field(min_length=12, max_length=1000)
    confirmation: Literal['DEMO-SIN-RED', 'AUTORIZO-SCAN']
    demo_cycle: Literal[1, 2] = 1


STEPS = ('scope', 'discover', 'probe', 'rules', 'ai', 'persist', 'alerts', 'reports', 'finalize')
_mutex = threading.RLock()
_local_locks = {}


def utc():
    return datetime.now(timezone.utc).isoformat()


def register(m):
    app = m.app

    def service(authorization: str = Header(default='')):
        expected = os.getenv('ASM_SERVICE_TOKEN', '')
        if not expected or not secrets.compare_digest(authorization, 'Bearer ' + expected):
            raise HTTPException(401, 'Token de servicio inválido')

    def store(db, key, value):
        row = db.get(m.Setting, key)
        if row:
            row.value = json.loads(json.dumps(value))
        else:
            db.add(m.Setting(key=key, value=value))

    def load(db, run_id):
        row = db.get(m.Setting, 'monitor:' + run_id)
        if not row:
            raise HTTPException(404, 'Monitoreo no encontrado')
        return dict(row.value)

    def visible(value):
        return {k: v for k, v in value.items() if k not in {'observations', 'findings', 'lock', 'principal', 'previous'}}

    def lock(scope, token):
        redis_url = os.getenv('ASM_REDIS_URL')
        if redis_url:
            import redis
            try:
                client = redis.Redis.from_url(redis_url, socket_timeout=3)
                if not client.set('asm:monitor:' + scope, token, nx=True, ex=1800):
                    raise HTTPException(409, 'Ya existe un monitoreo de ese dominio')
                return 'redis'
            except redis.RedisError as exc:
                raise HTTPException(503, 'Redis no está disponible; monitoreo bloqueado para evitar duplicados') from exc
        if not m.DB_URL.startswith('sqlite'):
            raise HTTPException(503, 'Configure Redis para coordinación con PostgreSQL')
        with _mutex:
            old = _local_locks.get(scope)
            if old and old[1] > datetime.now(timezone.utc).timestamp():
                raise HTTPException(409, 'Ya existe un monitoreo local de ese dominio')
            _local_locks[scope] = (token, datetime.now(timezone.utc).timestamp() + 1800)
        return 'local_development'

    def unlock(value):
        scope, token = value['domain'], value['id']
        if value.get('lock') == 'redis':
            import redis
            client = redis.Redis.from_url(os.environ['ASM_REDIS_URL'], socket_timeout=3)
            client.eval("if redis.call('get',KEYS[1])==ARGV[1] then return redis.call('del',KEYS[1]) else return 0 end", 1, 'asm:monitor:' + scope, token)
        else:
            with _mutex:
                if _local_locks.get(scope, (None,))[0] == token:
                    _local_locks.pop(scope, None)

    def validate_scope(value, db):
        if value['mode'] == 'demo':
            return None
        domain = db.scalar(select(m.Domain).where(m.Domain.domain == value['domain'], m.Domain.enabled == True))
        now = datetime.now(timezone.utc)
        if not domain or not domain.authorization_ref or not domain.ids_coordinated or not domain.source_ip or not domain.scan_window or not domain.approved_ports:
            raise HTTPException(409, 'Faltan alcance habilitado, autorización, coordinación IDS, puertos, ventana o IP fija')
        expires = domain.authorization_expires_at
        if not expires or (expires.replace(tzinfo=timezone.utc) if expires.tzinfo is None else expires) <= now:
            raise HTTPException(409, 'La autorización requiere una fecha futura de vencimiento')
        if os.getenv('ASM_SCAN_ENABLED', 'false').lower() != 'true' or os.getenv('ASM_IDS_WINDOW_APPROVED', 'false').lower() != 'true':
            raise HTTPException(409, 'Monitoreo activo deshabilitado o sin aprobación IDS')
        if domain.source_ip != os.getenv('ASM_FIXED_SOURCE_IP'):
            raise HTTPException(409, 'La IP fija no coincide con el alcance autorizado')
        try:
            start = datetime.fromisoformat(os.environ['ASM_SCAN_WINDOW_START'].replace('Z', '+00:00'))
            end = datetime.fromisoformat(os.environ['ASM_SCAN_WINDOW_END'].replace('Z', '+00:00'))
            if start.tzinfo is None or end.tzinfo is None or not start <= now <= end:
                raise ValueError('Fuera de ventana')
        except (ValueError, KeyError):
            raise HTTPException(409, 'Se requiere una ventana UTC vigente con inicio y fin')
        return domain

    def begin(body, p, request, db, execution_id=None):
        if body.mode == 'demo' and body.confirmation != 'DEMO-SIN-RED' or body.mode == 'authorized' and body.confirmation != 'AUTORIZO-SCAN':
            raise HTTPException(422, 'La confirmación no coincide con el modo seleccionado')
        domain = 'demo.asm.test' if body.mode == 'demo' else m.normalize_domain(body.domain)
        value = {'id': uuid4().hex, 'domain': domain, 'mode': body.mode, 'justification': body.justification,
                 'demo_cycle': body.demo_cycle, 'status': 'running', 'started_at': utc(), 'steps': [],
                 'principal': p, 'n8n_execution_id': execution_id, 'complete': True, 'warnings': []}
        validate_scope(value, db)
        value['lock'] = lock(domain, value['id'])
        try:
            if body.mode == 'demo' and not db.scalar(select(m.Domain).where(m.Domain.domain == domain)):
                db.add(m.Domain(domain=domain, authorization_ref='DEMO-SINTETICO-SIN-RED', owner='Laboratorio simulado local', enabled=True))
            store(db, 'monitor:' + value['id'], value)
            m.audit(db, p, 'monitor_start', 'monitor', request, {'run_id': value['id'], 'mode': body.mode, 'domain': domain})
            db.commit()
        except Exception:
            unlock(value)
            raise
        return value

    def scanner(path, payload):
        url = os.getenv('ASM_SCANNER_URL', 'http://127.0.0.1:8003').rstrip('/')
        for attempt in range(2):
            try:
                response = httpx.post(url + path, json=payload, headers={'Authorization':'Bearer '+os.getenv('ASM_SERVICE_TOKEN','')}, timeout=160, trust_env=False)
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code < 500:
                    raise HTTPException(exc.response.status_code, 'Scanner rechazó la operación: ' + exc.response.text[:300]) from exc
                if attempt:
                    raise HTTPException(503, 'Scanner no disponible') from exc
            except httpx.HTTPError as exc:
                if attempt:
                    raise HTTPException(503, 'No se obtuvo respuesta del scanner') from exc

    def step(run_id, name, request, db):
        value = load(db, run_id)
        if name not in STEPS:
            raise HTTPException(422, 'Paso desconocido')
        if name in value['steps']:
            return visible(value) | {'idempotent': True}
        if value['status'] != 'running' or len(value['steps']) != STEPS.index(name):
            raise HTTPException(409, 'Secuencia de monitoreo inválida')
        scope = validate_scope(value, db)
        previous = db.scalars(select(m.Asset).where(m.Asset.root_domain == value['domain'])).all()
        if name == 'scope':
            value['previous'] = {a.fqdn: [[a.fqdn, a.port]] for a in previous}
        elif name == 'discover':
            if value['mode'] == 'demo':
                value['discovery'] = {'source': 'SIMULADO', 'candidates': [{'fqdn': r['fqdn'], 'resolved': True} for r in demo_observations(value['demo_cycle'])], 'complete': True}
            else:
                value['discovery'] = scanner('/discover', {'domain': value['domain'], 'confirmation': 'LAB-AUTHORIZED'})
                value['complete'] = value['discovery'].get('complete', False)
                value['warnings'].extend(value['discovery'].get('warnings', []))
        elif name == 'probe':
            if value['mode'] == 'demo':
                value['observations'] = demo_observations(value['demo_cycle'])
            else:
                value['observations'] = []
                explicit = {h.strip().lower() for h in os.getenv('ASM_LAB_HOST_ALLOWLIST', '').split(',')}
                # Discovery does not expand active authorization.
                for candidate in value['discovery']['candidates']:
                    host = candidate['fqdn']
                    if host not in explicit or not candidate.get('resolved'):
                        value['complete'] = False
                        value['warnings'].append('Sin autorización explícita o DNS válido: ' + host)
                        continue
                    if len(value['observations']) + len(scope.approved_ports) > 20:
                        value['complete'] = False
                        value['warnings'].append('Límite de 20 servicios alcanzado')
                        break
                    validate_scope(value, db)
                    result = scanner('/scan', {'domain': host, 'ports': scope.approved_ports, 'confirmation': 'LAB-AUTHORIZED'})
                    value['observations'].extend(result['observations'])
            if any(not r.get('complete') or r.get('error') for r in value['observations']):
                value['complete'] = False
        elif name == 'rules':
            known = {}
            for a in previous:
                known.setdefault(a.fqdn, set()).add((a.fqdn, a.port))
            value['findings'] = candidates(value['observations'], known)
            value['urgent'] = any(f['severity'] in ('Alta', 'Crítica') for f in value['findings'])
        elif name == 'ai':
            value['ai_evaluated'] = 0
            if value['mode'] == 'demo':
                value['warnings'].append('Demo: explicaciones deterministas; no se invocó el LLM ni se simuló inferencia')
            else:
                for finding in value['findings'][:20]:
                    try:
                        r = httpx.post(os.getenv('ASM_LLM_URL', 'http://127.0.0.1:8002') + '/asm/evaluate',
                                       json={'fqdn': finding['fqdn'], 'category': finding['category'], 'base_severity': finding['severity'], 'evidence': finding['evidence']}, timeout=90)
                        r.raise_for_status()
                        result = r.json()
                        if not result['evidencia_citada'] or not set(result['evidencia_citada']).issubset(finding['evidence']):
                            raise ValueError('Citas inválidas')
                        levels = ['Baja', 'Media', 'Alta', 'Crítica']
                        adjustment = int(result['ajuste_severidad'])
                        if adjustment not in (-1, 0, 1):
                            raise ValueError('Ajuste inválido')
                        finding.update(explanation=result['explicacion'], recommendation=result['recomendacion'], confidence=result['confianza'])
                        # Low-confidence suggestions never change the deterministic baseline.
                        if result['confianza'] >= .85 and result.get('categoria') == finding['category']:
                            finding['base_severity'] = finding['severity']
                            finding['severity_adjustment'] = adjustment
                            finding['severity'] = levels[max(0, min(3, levels.index(finding['severity']) + adjustment))]
                        value['ai_evaluated'] += 1
                    except (httpx.HTTPError, KeyError, ValueError, TypeError):
                        finding['confidence'] = 0
                        value['warnings'].append('Evaluación no disponible: revisión humana para ' + finding['fqdn'])
        elif name == 'persist':
            rows = []
            for r in value['observations']:
                if r.get('error') or not r.get('complete'):
                    continue
                rows.append({k: r[k] for k in ('fqdn', 'port', 'protocol', 'http_status', 'title', 'technologies', 'ip_address', 'tls_expires_at') if k in r})
            payload = m.ObservationRunIn(domains=[value['domain']], assets=rows, findings=value['findings'],
                                         source_label=('SIMULADO SIN RED' if value['mode'] == 'demo' else 'Scanner autorizado httpx/testssl.sh'), complete=value['complete'])
            result = m.import_lab_observations(payload, request, value['principal'], db)
            value['scan_id'] = result['scan_id']
            value['diff'] = result
        elif name == 'alerts':
            value['alerts'] = 0
            rows = db.scalars(select(m.Finding).where(m.Finding.scan_id == value['scan_id'])).all()
            for finding in rows:
                if finding.severity not in ('Alta', 'Crítica'):
                    continue
                db.add(m.Notification(scan_id=value['scan_id'], finding_id=finding.id, channel='outbox', status='queued', payload={'run_id': run_id, 'mode': value['mode'], 'delivery': 'not_sent'}))
                if not db.scalar(select(m.Ticket).where(m.Ticket.finding_id == finding.id, m.Ticket.status != 'closed')):
                    db.add(m.Ticket(finding_id=finding.id, provider='manual', status='pending'))
                value['alerts'] += 1
        elif name == 'reports':
            root = Path(os.getenv('ASM_OUTPUT_DIR', str(Path(__file__).resolve().parents[2] / 'output'))) / 'monitor' / run_id
            root.mkdir(parents=True, exist_ok=True)
            value['reports'] = []
            for kind in ('pdf', 'xlsx', 'docx'):
                response = m.report(str(value['scan_id']), request, kind, value['principal'], db)
                (root / ('asm-' + run_id + '.' + kind)).write_bytes(response.body)
                value['reports'].append({'format': kind, 'url': f'/api/asm/reports/{value["scan_id"]}?format={kind}', 'bytes': len(response.body)})
        elif name == 'finalize':
            value['status'] = 'completed' if value['complete'] else 'partial'
            value['finished_at'] = utc()
            unlock(value)
            m.audit(db, value['principal'], 'monitor_complete', 'monitor', request, {'run_id': run_id, 'mode': value['mode'], 'scan_id': value['scan_id'], 'status': value['status']})
        value['steps'].append(name)
        store(db, 'monitor:' + run_id, value)
        db.commit()
        return visible(value)

    def fail(run_id, request, db, error):
        db.rollback()
        value = load(db, run_id)
        value.update(status='failed', finished_at=utc(), error=str(error)[:500])
        try:
            unlock(value)
        finally:
            store(db, 'monitor:' + run_id, value)
            m.audit(db, value['principal'], 'monitor_failed', 'monitor', request, {'run_id': run_id, 'error': type(error).__name__})
            db.commit()

    @app.get('/api/monitor/runs')
    def runs(p=Depends(m.require('scan')), db=Depends(m.session_dep)):
        rows = db.scalars(select(m.Setting).where(m.Setting.key.startswith('monitor:'))).all()
        return sorted([visible(r.value) for r in rows], key=lambda r: r['started_at'], reverse=True)[:50]

    @app.post('/api/monitor/run')
    def run(body: MonitorInput, request: Request, p=Depends(m.require('scan')), db=Depends(m.session_dep)):
        value = begin(body, p, request, db)
        try:
            for name in STEPS:
                result = step(value['id'], name, request, db)
            return result
        except Exception as exc:
            fail(value['id'], request, db, exc)
            if isinstance(exc, HTTPException):
                raise
            raise HTTPException(502, 'El monitoreo falló; revise su ejecución y bitácora') from exc

    m.run_monitor = run

    @app.post('/api/internal/monitor/{name}', dependencies=[Depends(service)])
    def internal(name: str, body: dict, request: Request, db=Depends(m.session_dep)):
        run_id = body.get('id') or body.get('run_id')
        if name == 'scope' and not run_id:
            execution_id = str(body.get('execution_id', ''))[:160]
            if not execution_id:
                raise HTTPException(422, 'execution_id es obligatorio')
            previous = [r.value for r in db.scalars(select(m.Setting).where(m.Setting.key.startswith('monitor:'))) if r.value.get('n8n_execution_id') == execution_id]
            if previous:
                return visible(previous[0])
            admin = db.scalar(select(m.User).where(m.User.role == 'Administrador', m.User.active == True))
            if not admin:
                raise HTTPException(409, 'Se requiere un Administrador activo')
            mode = body.get('mode', 'authorized')
            p = {'uid': admin.id, 'username': 'n8n/' + admin.username, 'role': 'Administrador'}
            value = begin(MonitorInput(mode=mode, domain=body.get('domain', ''), justification='Ejecución programada n8n ' + execution_id,
                                       confirmation='DEMO-SIN-RED' if mode == 'demo' else 'AUTORIZO-SCAN'), p, request, db, execution_id)
            run_id = value['id']
        if name == 'error':
            if not run_id:
                execution_id = str(body.get('execution_id', ''))
                match = next((r.value for r in db.scalars(select(m.Setting).where(m.Setting.key.startswith('monitor:'))) if r.value.get('n8n_execution_id') == execution_id), None)
                if not match:
                    return {'recorded': False, 'reason': 'No se creó un monitoreo para esa ejecución'}
                run_id = match['id']
            fail(run_id, request, db, RuntimeError('n8n execution failed'))
            return {'recorded': True}
        try:
            return step(str(run_id), name, request, db)
        except Exception as exc:
            if run_id:
                fail(str(run_id), request, db, exc)
            raise

    @app.get('/api/asm/compare')
    def compare(before: int, after: int, p=Depends(m.require('assets')), db=Depends(m.session_dep)):
        first, last = db.get(m.Scan, before), db.get(m.Scan, after)
        if not first or not last:
            raise HTTPException(404, 'Ejecución no encontrada')
        if before == after:
            raise HTTPException(422, 'Seleccione dos ejecuciones distintas')
        if first.started_at >= last.started_at:
            raise HTTPException(422, 'La ejecución inicial debe preceder a la final')
        if set(first.domains_scanned) != set(last.domains_scanned):
            raise HTTPException(422, 'Las ejecuciones deben tener el mismo alcance')
        def snapshots(scan):
            return {(r.fqdn, r.port): r for r in db.scalars(select(m.ScanAssetSnapshot).where(m.ScanAssetSnapshot.scan_id == scan.id))}
        a, b = snapshots(first), snapshots(last)
        def public(key, state):
            return {'fqdn': key[0], 'port': key[1], 'change': state}
        new = [public(k, 'new') for k in sorted(b.keys() - a.keys())]
        removed = [public(k, 'removed' if last.status == 'completed' else 'not_observed') for k in sorted(a.keys() - b.keys())]
        changed = []
        for key in sorted(a.keys() & b.keys()):
            meaningful = lambda row: {k: v for k, v in row.payload.items() if k not in {'ip_address', 'source_label'}}
            if meaningful(a[key]) != meaningful(b[key]):
                changed.append(public(key, 'changed'))
        return {'before': before, 'after': after, 'complete': last.status == 'completed', 'new': new, 'changed': changed, 'removed_or_unobserved': removed}

    @app.get('/api/system/status')
    def status(p=Depends(m.require('dashboard'))):
        results = {}
        for name, url in {'api': None, 'ai': os.getenv('ASM_LLM_URL', 'http://127.0.0.1:8002') + '/health',
                          'scanner': os.getenv('ASM_SCANNER_URL', 'http://127.0.0.1:8003') + '/health',
                          'n8n': os.getenv('ASM_N8N_URL', 'http://127.0.0.1:5680') + '/healthz'}.items():
            if not url:
                results[name] = {'status': 'ok'}
                continue
            try:
                response = httpx.get(url, timeout=2)
                results[name] = response.json() if response.is_success else {'status': 'unavailable'}
            except (httpx.HTTPError, ValueError):
                results[name] = {'status': 'unavailable'}
        return results
