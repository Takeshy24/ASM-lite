"""Local n8n orchestration. Processes existing evidence without network scanning."""
import os, secrets
from datetime import datetime, timezone
from pathlib import Path
import httpx
from fastapi import HTTPException, Depends, Header
from sqlalchemy import select, desc

def register(m):
 app=m.app
 def service(authorization: str=Header(default='')):
  expected=os.getenv('ASM_SERVICE_TOKEN','')
  if not expected or not secrets.compare_digest(authorization,'Bearer '+expected): raise HTTPException(401,'Token de servicio inválido')

 @app.get('/api/automation/local/runs')
 def runs(p=Depends(m.require('automation')),db=Depends(m.session_dep)):
  return [s.value for s in db.scalars(select(m.Setting).where(m.Setting.key.like('local_run:%'))).all()][-50:][::-1]

 @app.post('/api/automation/local/run')
 def run(p=Depends(m.require('automation')),db=Depends(m.session_dep)):
  run_id=secrets.token_hex(12)
  value={'id':run_id,'status':'running','started_at':datetime.now(timezone.utc).isoformat(),'steps':[],'mode':'local_existing_evidence'}
  db.add(m.Setting(key='local_run:'+run_id,value=value));db.commit()
  try:
   r=httpx.post(os.getenv('ASM_N8N_URL','http://127.0.0.1:5680').rstrip('/')+'/webhook/asm-local',json={'run_id':run_id},headers={'Authorization':'Bearer '+os.environ['ASM_SERVICE_TOKEN']},timeout=240)
   r.raise_for_status()
   db.expire_all();value=db.get(m.Setting,'local_run:'+run_id).value
   if value['status']!='completed': raise ValueError('El workflow no completó todos los pasos')
  except Exception as e:
   db.expire_all();value=dict(db.get(m.Setting,'local_run:'+run_id).value)
   value.update(status='failed',error=str(e)[:500]);db.merge(m.Setting(key='local_run:'+run_id,value=value));db.commit()
   raise HTTPException(502,{'run_id':run_id,'error':value['error']})
  return value

 @app.post('/api/internal/local/{step}',dependencies=[Depends(service)])
 def step_run(step:str,body:dict,db=Depends(m.session_dep)):
  run_id=body.get('run_id');row=db.get(m.Setting,'local_run:'+str(run_id))
  if not row: raise HTTPException(404,'Ejecución desconocida')
  value=dict(row.value);steps=list(value.get('steps',[]))
  if any(s['step']==step for s in steps): return {'run_id':run_id,'step':step,'idempotent':True}
  findings=db.scalars(select(m.Finding).where(m.Finding.status.notin_(['resuelto','falso_positivo']))).all()
  result={}
  if step=='scope': result={'domains':len(db.scalars(select(m.Domain)).all()),'network_scan':False}
  elif step=='evidence': result={'findings':len(findings),'source':'Persisted imported observations; no new scan'}
  elif step=='rules': result={'severities':{s:sum(f.severity==s for f in findings) for s in ['Crítica','Alta','Media','Baja']}}
  elif step=='ai':
   r=httpx.get(os.getenv('ASM_LLM_URL','http://127.0.0.1:8002').rstrip('/')+'/health',timeout=10)
   result={'service_health':r.json(),'existing_evaluations':len(findings),'action':'Preserve existing evidence-based evaluations'}
   supported={'login_expuesto','certificado_debil','certificado_expirado','certificado_autofirmado','cifrado_obsoleto_rc4','tecnologia_obsoleta','libreria_vulnerable','servicio_expuesto','cors_inseguro','xss_reflejado','contenido_mixto','hsts_inseguro','subdominio_olvidado'}
   candidate=next((f for f in findings if f.category.strip().lower() in supported),None)
   user=db.scalar(select(m.User).where(m.User.role=='Administrador',m.User.active==True))
   if candidate and user and result['service_health'].get('model_available'):
    token=m.issue_token(user)[0]
    evaluated=httpx.post(os.getenv('ASM_API_URL','http://127.0.0.1:8001').rstrip('/')+f'/api/asm/findings/{candidate.id}/evaluate',headers={'Authorization':'Bearer '+token},timeout=100)
    if evaluated.is_success:
     result.update(action='Real Ollama inference on one existing finding',finding_id=candidate.id,evaluation=evaluated.json())
    else: result.update(action='Human review required',evaluation_status=evaluated.status_code)
  elif step=='persist': result={'assets':len(db.scalars(select(m.Asset)).all()),'findings':len(findings),'original_evidence_preserved':True}
  elif step=='diff': result={'new':sum(f.diff_state=='new' for f in findings),'persistent':sum(f.diff_state=='persistent' for f in findings)}
  elif step=='alerts':
   for f in findings:
    db.add(m.Notification(finding_id=f.id,scan_id=f.scan_id,channel='outbox',status='queued',payload={'run_id':run_id,'severity':f.severity,'category':f.category,'source':'n8n_local','message':f.recommendation}))
   result={'local_alerts':len(findings)}
  elif step=='tickets':
   created=0
   for f in findings:
    if f.severity in ['Alta','Crítica'] and not db.scalar(select(m.Ticket).where(m.Ticket.finding_id==f.id,m.Ticket.status!='closed')):
     db.add(m.Ticket(finding_id=f.id,provider='manual',external_id='LOCAL-'+str(f.id),status='pending'));created+=1
   result={'created':created,'policy':'One open local ticket per high/critical finding'}
  elif step=='reports':
   # Use the same authenticated report renderer as the web console.
   root=Path(__file__).resolve().parents[2]/'output'/'automation'/run_id;root.mkdir(parents=True,exist_ok=True)
   user=db.scalar(select(m.User).where(m.User.role=='Administrador',m.User.active==True))
   if not user: raise HTTPException(409,'Administrador activo requerido')
   result={'formats':['pdf','xlsx','docx'],'download':'/api/asm/reports/{format}'}
   # Reports are generated by the renderer through an ephemeral internal JWT.
   token=m.issue_token(user)[0]
   for fmt in result['formats']:
    r=httpx.get(os.getenv('ASM_API_URL','http://127.0.0.1:8001').rstrip('/')+'/api/asm/reports/'+fmt,headers={'Authorization':'Bearer '+token},timeout=60);r.raise_for_status();(root/('asm-lite.'+fmt)).write_bytes(r.content)
   result['directory']=str(root)
  elif step=='audit':
   value['status']='completed';value['finished_at']=datetime.now(timezone.utc).isoformat()
   db.add(m.Audit(username='n8n-local',role='Servicio',action='local_workflow_completed',module='automation',details={'run_id':run_id,'steps':len(steps)+1}))
  elif step=='error':
   value.update(status='failed',error=str(body.get('error','n8n execution failed'))[:500]);result={'recorded':True}
   db.add(m.Audit(username='n8n-local',role='Servicio',action='local_workflow_failed',module='automation',details={'run_id':run_id,'error':value['error']}))
  else: raise HTTPException(400,'Paso desconocido')
  steps.append({'step':step,'at':datetime.now(timezone.utc).isoformat(),'result':result});value['steps']=steps;row.value=value;db.commit()
  return {'run_id':run_id,'step':step,'result':result}

 @app.patch('/api/tickets/{ticket_id}')
 def update_ticket(ticket_id:int,body:dict,p=Depends(m.require('alerts')),db=Depends(m.session_dep)):
  status=body.get('status')
  if status not in ['pending','in_progress','closed']: raise HTTPException(422,'Estado inválido')
  ticket=db.get(m.Ticket,ticket_id)
  if not ticket: raise HTTPException(404,'Ticket inexistente')
  ticket.status=status;db.add(m.Audit(username=p['username'],role=p['role'],action='local_ticket_update',module='automation',details={'ticket_id':ticket_id,'status':status}));db.commit()
  return {'id':ticket_id,'status':status}
