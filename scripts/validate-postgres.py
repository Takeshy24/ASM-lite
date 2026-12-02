"""Integration checks against explicitly isolated PostgreSQL 16 and Redis containers."""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
pg=(ROOT/'tmp/master-validation/pg-password.txt').read_text().strip()
redis_secret=(ROOT/'tmp/master-validation/redis-password.txt').read_text().strip()
os.environ.update(ASM_DATABASE_URL=f'postgresql+psycopg://asmtest:{pg}@127.0.0.1:55432/asmtest',
                  ASM_REDIS_URL=f'redis://:{redis_secret}@127.0.0.1:56379/0',
                  ASM_SECRET_KEY='isolated-validation-secret-at-least-32-bytes', ASM_ADMIN_PASSWORD='Validation!2026',
                  ASM_OUTPUT_DIR=str(ROOT/'output/validation/postgres-reports'))
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text
from sqlalchemy.exc import DBAPIError
from app.main import app, engine, Base
import redis


results=[]


def check(name, procedure):
    try:
        observed=procedure()
        results.append({'test':name,'status':'passed','observed':observed})
    except Exception as exc:
        results.append({'test':name,'status':'failed','observed':type(exc).__name__+': '+str(exc)[:250]})
    print(name,results[-1]['status'],flush=True)


def version():
    with engine.connect() as db:
        value=db.execute(text('SELECT version()')).scalar()
    assert 'PostgreSQL 16.' in value
    return value


def columns():
    db=inspect(engine)
    mismatches=[]
    for table in Base.metadata.sorted_tables:
        actual={c['name'] for c in db.get_columns(table.name)}
        expected={c.name for c in table.columns}
        if actual!=expected:mismatches.append(table.name)
    assert not mismatches,mismatches
    return {'tables':len(Base.metadata.tables),'column_mismatches':mismatches}


with TestClient(app) as client:
    check('PostgreSQL 16 disponible',version)
    check('Bootstrap SQL coincide con ORM',columns)
    login=client.post('/api/auth/login',json={'username':'admin','password':'Validation!2026'})
    assert login.status_code==200,login.text
    headers={'Authorization':'Bearer '+login.json()['access_token']}
    def flow():
        first=client.post('/api/monitor/run',headers=headers,json={'mode':'demo','justification':'Prueba integrada PostgreSQL y Redis','confirmation':'DEMO-SIN-RED','demo_cycle':1})
        assert first.status_code==200,first.text
        second=client.post('/api/monitor/run',headers=headers,json={'mode':'demo','justification':'Segundo ciclo integrado PostgreSQL','confirmation':'DEMO-SIN-RED','demo_cycle':2})
        assert second.status_code==200,second.text
        compared=client.get(f"/api/asm/compare?before={first.json()['scan_id']}&after={second.json()['scan_id']}",headers=headers)
        assert compared.status_code==200,compared.text
        assert len(compared.json()['new'])==1
        assert len(compared.json()['removed_or_unobserved'])==1
        assert all(r['bytes']>100 for r in first.json()['reports'])
        return {'cycles':2,'new':1,'removed':1,'report_formats':3,'complete':True}
    check('Ciclo completo y diff con PostgreSQL y Redis',flow)
    for operation,query in [('UPDATE',"UPDATE audit_log SET action='alterado'"),('DELETE','DELETE FROM audit_log'),('TRUNCATE','TRUNCATE audit_log')]:
        def reject(query=query):
            try:
                with engine.begin() as db:db.execute(text(query))
            except DBAPIError:
                return 'Rechazado por trigger de PostgreSQL'
            raise AssertionError('Mutación permitida')
        check('Auditoría rechaza '+operation,reject)
    def critical_change():
        findings=client.get('/api/asm/findings',headers=headers).json()
        target=next(f for f in findings if f['status']!='resuelto')
        response=client.patch('/api/asm/findings/'+str(target['id']),headers=headers,json={'status':'en_remediacion','comment':'Prueba del trigger de cambio crítico'})
        assert response.status_code==200,response.text
        with engine.connect() as db:
            events=db.execute(text("SELECT username,role FROM audit_log WHERE action='finding_status_change' AND username='admin'" )).all()
        assert events
        return {'trigger_events_with_actor':len(events)}
    check('Trigger de cambio crítico conserva actor',critical_change)
    def lockcheck():
        r=redis.Redis.from_url(os.environ['ASM_REDIS_URL'])
        key='asm:validation:mutex'
        assert r.set(key,'one',nx=True,ex=30)
        assert not r.set(key,'two',nx=True,ex=30)
        r.delete(key)
        return 'SET NX impidió el segundo propietario'
    check('Mutex Redis atómico',lockcheck)

output=ROOT/'output/validation/postgres-integration.json'
output.parent.mkdir(parents=True,exist_ok=True)
output.write_text(json.dumps({'date':datetime.now(timezone.utc).isoformat(),'tests':results,'passed':sum(r['status']=='passed' for r in results),'failed':sum(r['status']=='failed' for r in results)},ensure_ascii=False,indent=2),encoding='utf-8')
sys.exit(1 if any(r['status']!='passed' for r in results) else 0)
