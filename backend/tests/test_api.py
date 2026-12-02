import os
import tempfile
import unittest
from pathlib import Path

TEST_DB = Path(tempfile.gettempdir()) / "asm_lite_api_tests.db"
os.environ["ASM_DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["ASM_SECRET_KEY"] = "test-secret-with-at-least-thirty-two-bytes"
os.environ["ASM_ADMIN_PASSWORD"] = "ChangeMe!2026"
os.environ["ASM_LLM_URL"] = "http://127.0.0.1:9"

from fastapi.testclient import TestClient
from app.main import Base, SessionLocal, User, app, engine, hasher


class ApiTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  engine.dispose()
  if TEST_DB.exists(): TEST_DB.unlink()

 def setUp(self):
  Base.metadata.drop_all(engine)
  Base.metadata.create_all(engine)
  with SessionLocal() as db:
   db.add(User(username="admin",full_name="Administrator",password_hash=hasher.hash("ChangeMe!2026"),role="Administrador"))
   db.commit()
  self.client=TestClient(app)

 def test_local_automation_service_auth_and_idempotency(self):
  from app.main import Setting
  os.environ['ASM_SERVICE_TOKEN']='local-test-service-token'
  with SessionLocal() as db:
   db.add(Setting(key='local_run:test',value={'id':'test','status':'running','steps':[]}));db.commit()
  path='/api/internal/local/alerts'
  self.assertEqual(self.client.post(path,json={'run_id':'test'}).status_code,401)
  headers={'Authorization':'Bearer local-test-service-token'}
  first=self.client.post(path,headers=headers,json={'run_id':'test'})
  self.assertEqual(first.status_code,200,first.text)
  second=self.client.post(path,headers=headers,json={'run_id':'test'})
  self.assertTrue(second.json()['idempotent'])
  token=self.login()
  rows=self.client.get('/api/automation/local/runs',headers={'Authorization':'Bearer '+token}).json()
  self.assertEqual(len(rows[0]['steps']),1)

 def login(self,username="admin",password="ChangeMe!2026"):
  response=self.client.post("/api/auth/login",json={"username":username,"password":password})
  self.assertEqual(response.status_code,200,response.text)
  return response.json()["access_token"]

 def test_tranco_model_auth_inference_validation_and_audit(self):
  self.assertEqual(self.client.get('/api/research/tranco/ai').status_code,401)
  headers={'Authorization':'Bearer '+self.login()}
  report=self.client.get('/api/research/tranco/ai',headers=headers)
  self.assertEqual(report.status_code,200,report.text)
  self.assertEqual(report.json()['report']['test']['n'],3243)
  result=self.client.post('/api/research/tranco/predict',headers=headers,json={'previous_rank':99000,'onset_rank':105000})
  self.assertEqual(result.status_code,200,result.text)
  self.assertTrue(0<=result.json()['probability_reentry_14d']<=1)
  self.assertEqual(result.json()['decision'],'human_review_required')
  self.assertEqual(self.client.post('/api/research/tranco/predict',headers=headers,json={'previous_rank':100001,'onset_rank':105000}).status_code,422)
  audit=self.client.get('/api/audit?limit=200',headers=headers).json()
  self.assertIn('tranco_ai_predict',[item['action'] for item in audit])
  with SessionLocal() as db:
   db.add(User(username='auditor_ai',full_name='Auditor',password_hash=hasher.hash('ChangeMe!2026'),role='Auditor'));db.commit()
  auditor={'Authorization':'Bearer '+self.login('auditor_ai')}
  self.assertEqual(self.client.get('/api/research/tranco/ai',headers=auditor).status_code,200)
  self.assertEqual(self.client.post('/api/research/tranco/predict',headers=auditor,json={'previous_rank':99000,'onset_rank':105000}).status_code,403)

 def test_monitor_demo_end_to_end_and_compare(self):
  from unittest.mock import patch
  os.environ['ASM_OUTPUT_DIR']=tempfile.mkdtemp(prefix='asm_monitor_test_')
  headers={'Authorization':'Bearer '+self.login()}
  body={'mode':'demo','justification':'Demostración funcional aislada','confirmation':'DEMO-SIN-RED','demo_cycle':1}
  with patch('app.monitoring.httpx.post') as network:
   first=self.client.post('/api/monitor/run',headers=headers,json=body)
   self.assertEqual(first.status_code,200,first.text)
   second=self.client.post('/api/monitor/run',headers=headers,json=body|{'demo_cycle':2})
   self.assertEqual(second.status_code,200,second.text)
   network.assert_not_called()
  self.assertEqual(first.json()['status'],'completed')
  self.assertEqual(len(first.json()['steps']),9)
  self.assertEqual(len(first.json()['reports']),3)
  self.assertTrue(all(r['bytes']>100 for r in first.json()['reports']))
  compared=self.client.get(f"/api/asm/compare?before={first.json()['scan_id']}&after={second.json()['scan_id']}",headers=headers)
  self.assertEqual(compared.status_code,200,compared.text)
  self.assertEqual(len(compared.json()['new']),1)
  self.assertEqual(len(compared.json()['removed_or_unobserved']),1)
  self.assertNotIn('principal',self.client.get('/api/monitor/runs',headers=headers).json()[0])

 def test_monitor_rejects_unauthorized_network_and_bad_confirmation(self):
  from unittest.mock import patch
  headers={'Authorization':'Bearer '+self.login()}
  body={'mode':'authorized','domain':'outside.example.test','justification':'Prueba de bloqueo fuera de alcance','confirmation':'AUTORIZO-SCAN'}
  with patch('app.monitoring.httpx.post') as network:
   response=self.client.post('/api/monitor/run',headers=headers,json=body)
   self.assertEqual(response.status_code,409,response.text)
   network.assert_not_called()
  response=self.client.post('/api/monitor/run',headers=headers,json=body|{'mode':'demo'})
  self.assertEqual(response.status_code,422)
  self.assertEqual(self.client.post('/api/internal/monitor/scope',json={'execution_id':'test'}).status_code,401)

 def test_incomplete_snapshot_preserves_unobserved_assets_and_findings(self):
  headers={'Authorization':'Bearer '+self.login()}
  self.client.post('/api/asm/scope',headers=headers,json={'domain':'example.test','authorization_ref':'LAB-TEST','owner':'Laboratorio','enabled':True})
  payload={'domains':['example.test'],'assets':[{'fqdn':'app.example.test','port':443}],'findings':[{'fqdn':'app.example.test','category':'login_expuesto','severity':'Media','evidence':{'title':'Admin'}}]}
  self.assertEqual(self.client.post('/api/asm/lab-observations',headers=headers,json=payload).status_code,200)
  partial=self.client.post('/api/asm/lab-observations',headers=headers,json={'domains':['example.test'],'assets':[],'findings':[],'complete':False})
  self.assertEqual(partial.status_code,200,partial.text)
  self.assertEqual(partial.json()['status'],'partial')
  self.assertEqual(partial.json()['assets']['removed'],0)
  self.assertEqual(partial.json()['findings']['resolved'],0)
  self.assertEqual(self.client.get('/api/asm/assets',headers=headers).json()[0]['status'],'active')

 def test_audit_sqlite_database_rejects_updates_and_deletes(self):
  from app.audit_integrity import install_audit_guards
  from sqlalchemy import text
  from sqlalchemy.exc import IntegrityError
  self.login()
  install_audit_guards(engine)
  for query in ("UPDATE audit_log SET action='tampered'",'DELETE FROM audit_log'):
   with self.assertRaises(IntegrityError):
    with engine.begin() as conn:conn.execute(text(query))

 def test_ai_experiments_and_assignees_use_existing_permissions(self):
  headers={'Authorization':'Bearer '+self.login()}
  report={'model':'model-test','prompt_version':'evidence-v2','cases':7,'macro_f1':.5,'accuracy':.5,'citation_valid_rate':1,'review_rate':1,'report':{'source':'synthetic test only'}}
  saved=self.client.post('/api/ai/experiments',headers=headers,json=report)
  self.assertEqual(saved.status_code,200,saved.text)
  self.assertEqual(len(self.client.get('/api/ai/experiments',headers=headers).json()),1)
  self.assertEqual(self.client.get('/api/asm/assignees',headers=headers).json()[0]['full_name'],'Administrator')

 def test_ml_lifecycle_rbac_and_persistence(self):
  headers={'Authorization':'Bearer '+self.login()}
  csv='signal,protocol,severity\n'+'\n'.join(f'{i},{"https" if i%2 else "http"},{"Alta" if i>=40 else "Baja"}' for i in range(80))
  self.assertEqual(self.client.get('/api/ml/overview').status_code,401)
  self.assertEqual(self.client.post('/api/ml/predict',headers=headers,json={'records':[{'signal':1,'protocol':'http'}]}).status_code,409)
  self.assertEqual(self.client.post('/api/ml/datasets/findings',headers=headers).status_code,422)
  response=self.client.post('/api/ml/datasets/csv',headers=headers,json={'name':'Dataset de prueba','content':csv})
  self.assertEqual(response.status_code,200,response.text)
  data=response.json()
  self.assertEqual(data['row_count'],80)
  config={'dataset_id':data['id'],'objective':'Priorizar los hallazgos revisados','target':'severity','features':['signal','protocol']}
  response=self.client.post('/api/ml/train',headers=headers,json=config)
  self.assertEqual(response.status_code,200,response.text)
  run=response.json()
  self.assertNotIn('model_blob',run)
  self.assertTrue(run['eligible'])
  self.assertEqual(self.client.post(f"/api/ml/runs/{run['id']}/activate",headers=headers).status_code,200)
  self.client=TestClient(app)  # New client reads stored model from the DB.
  result=self.client.post('/api/ml/predict',headers=headers,json={'records':[{'signal':75,'protocol':'https'}]})
  self.assertEqual(result.status_code,200,result.text)
  self.assertEqual(result.json()['results'][0]['prediction'],'Alta')
  monitor=self.client.get('/api/ml/monitor',headers=headers).json()
  self.assertEqual(monitor[run['id']]['predictions'],1)
  overview=self.client.get('/api/ml/overview',headers=headers).json()
  self.assertEqual(overview['active_run_id'],run['id'])
  self.assertNotIn('model_blob',overview['runs'][0])
  self.assertNotIn('rows',overview['datasets'][0])
  from app.main import Setting
  with SessionLocal() as db:
   rejected=dict(db.get(Setting,'ml_run:'+run['id']).value)
   rejected['id']='a'*32;rejected['eligible']=False
   db.add(Setting(key='ml_run:'+rejected['id'],value=rejected));db.commit()
  self.assertEqual(self.client.post('/api/ml/runs/'+rejected['id']+'/activate',headers=headers).status_code,422)
  self.assertEqual(self.client.get('/api/ml/overview',headers=headers).json()['active_run_id'],run['id'])
  with SessionLocal() as db:
   db.add(User(username='mlanalyst',full_name='ML Analyst',password_hash=hasher.hash('StrongPassword!2026'),role='Analista'));db.commit()
   db.add(User(username='mlmanager',full_name='ML Manager',password_hash=hasher.hash('StrongPassword!2026'),role='Gestor'));db.commit()
  analyst={'Authorization':'Bearer '+self.login('mlanalyst','StrongPassword!2026')}
  manager={'Authorization':'Bearer '+self.login('mlmanager','StrongPassword!2026')}
  self.assertEqual(self.client.get('/api/ml/overview',headers=analyst).status_code,200)
  self.assertEqual(self.client.post('/api/ml/train',headers=analyst,json=config).status_code,403)
  self.assertEqual(self.client.post('/api/ml/datasets/csv',headers=analyst,json={'name':'Test','content':csv}).status_code,403)
  self.assertEqual(self.client.post(f"/api/ml/runs/{run['id']}/activate",headers=analyst).status_code,403)
  self.assertEqual(self.client.get('/api/ml/overview',headers=manager).status_code,403)
  self.assertEqual(self.client.post('/api/ml/deactivate',headers=headers).status_code,200)
  self.assertEqual(self.client.post('/api/ml/predict',headers=headers,json={'records':[{'signal':1,'protocol':'http'}]}).status_code,409)
  events=self.client.get('/api/audit?limit=200',headers=headers).json()
  self.assertTrue(any(e['action']=='ml_train' and e['username']=='admin' for e in events))

 def test_ml_invalid_data_does_not_create_experiment(self):
  headers={'Authorization':'Bearer '+self.login()}
  invalid=self.client.post('/api/ml/datasets/csv',headers=headers,json={'name':'Invalid','content':'a,a\n1,2'})
  self.assertEqual(invalid.status_code,422)
  imported=self.client.post('/api/ml/datasets/csv',headers=headers,json={'name':'Too small','content':'x,target\n1,A\n2,B'})
  self.assertEqual(imported.status_code,200,imported.text)
  result=self.client.post('/api/ml/train',headers=headers,json={'dataset_id':imported.json()['id'],'objective':'Entrenamiento pequeño inválido','target':'target','features':['x']})
  self.assertEqual(result.status_code,422)
  self.assertEqual(self.client.get('/api/ml/overview',headers=headers).json()['runs'],[])

 def test_logout_revokes_token_and_profile_can_be_updated(self):
  token=self.login(); headers={"Authorization":f"Bearer {token}"}
  profile=self.client.patch("/api/auth/profile",headers=headers,json={"email":"admin@example.test","timezone":"America/Lima"})
  self.assertEqual(profile.status_code,200,profile.text)
  self.assertEqual(profile.json()["profile"]["email"],"admin@example.test")
  self.assertEqual(self.client.post("/api/auth/logout",headers=headers).status_code,200)
  self.assertEqual(self.client.get("/api/auth/me",headers=headers).status_code,401)

 def test_rbac_user_lifecycle_and_audit_actor(self):
  admin_token=self.login(); headers={"Authorization":f"Bearer {admin_token}"}
  created=self.client.post("/api/users",headers=headers,json={"username":"analyst","full_name":"Analyst","password":"StrongPassword!2026","role":"Analista"})
  self.assertEqual(created.status_code,200,created.text)
  analyst_token=self.login("analyst","StrongPassword!2026")
  self.assertEqual(self.client.get("/api/asm/dashboard",headers={"Authorization":f"Bearer {analyst_token}"}).status_code,200)
  self.assertEqual(self.client.get("/api/audit",headers={"Authorization":f"Bearer {analyst_token}"}).status_code,403)
  updated=self.client.patch(f"/api/users/{created.json()['id']}",headers=headers,json={"active":False})
  self.assertEqual(updated.status_code,200,updated.text)
  self.assertEqual(updated.json()["active"],False)
  self.assertEqual(self.client.post("/api/auth/login",json={"username":"analyst","password":"StrongPassword!2026"}).status_code,401)
  events=self.client.get("/api/audit",headers=headers).json()
  self.assertTrue(any(event["username"]=="admin" and event["action"]=="user_create" for event in events))

 def test_authorized_lab_import_calculates_asset_and_finding_diff(self):
  token=self.login(); headers={"Authorization":f"Bearer {token}"}
  scope=self.client.post("/api/asm/scope",headers=headers,json={"domain":"example.test","authorization_ref":"LAB-2026-01","owner":"Security Lab","enabled":True})
  self.assertEqual(scope.status_code,200,scope.text)
  first={"domains":["example.test"],"source_label":"laboratorio local","assets":[{"fqdn":"app.example.test","port":443,"protocol":"https","http_status":200,"title":"Admin"}],"findings":[{"fqdn":"app.example.test","port":443,"category":"login_expuesto","severity":"Alta","evidence":{"title":"Admin","path":"/login"},"explanation":"Panel de acceso expuesto en el laboratorio.","recommendation":"Restringir el acceso administrativo.","confidence":0.9}]}
  run_one=self.client.post("/api/asm/lab-observations",headers=headers,json=first)
  self.assertEqual(run_one.status_code,200,run_one.text)
  self.assertEqual(run_one.json()["assets"]["new"],1)
  self.assertEqual(run_one.json()["findings"]["new"],1)
  diff=self.client.get(f"/api/asm/scans/{run_one.json()['scan_id']}/diff",headers=headers)
  self.assertEqual(diff.status_code,200,diff.text)
  self.assertEqual(diff.json()["assets"]["snapshots"],1)
  self.assertEqual(diff.json()["findings"]["snapshots"],1)
  by_scan=self.client.get(f"/api/asm/reports/{run_one.json()['scan_id']}?format=pdf",headers=headers)
  self.assertEqual(by_scan.status_code,200,by_scan.text)
  self.assertIn("application/pdf",by_scan.headers["content-type"])
  second={"domains":["example.test"],"source_label":"laboratorio local","assets":[{"fqdn":"app.example.test","port":443,"protocol":"https","http_status":200,"title":"Admin v2"},{"fqdn":"new.example.test","port":8443,"protocol":"https","http_status":200,"title":"New"}],"findings":[]}
  run_two=self.client.post("/api/asm/lab-observations",headers=headers,json=second)
  self.assertEqual(run_two.status_code,200,run_two.text)
  self.assertEqual(run_two.json()["assets"]["new"],1)
  self.assertEqual(run_two.json()["assets"]["changed"],1)
  self.assertEqual(run_two.json()["findings"]["resolved"],1)
  third={"domains":["example.test"],"source_label":"laboratorio local","assets":[{"fqdn":"app.example.test","port":443,"protocol":"https","http_status":200,"title":"Admin v2"}],"findings":[]}
  run_three=self.client.post("/api/asm/lab-observations",headers=headers,json=third)
  self.assertEqual(run_three.status_code,200,run_three.text)
  self.assertEqual(run_three.json()["assets"]["removed"],1)
  assets=self.client.get("/api/asm/assets",headers=headers).json()
  self.assertEqual({asset["fqdn"]:asset["status"] for asset in assets}["new.example.test"],"removed")

 def test_review_queue_assignment_and_comments_are_auditable(self):
  token=self.login(); headers={"Authorization":f"Bearer {token}"}
  self.client.post("/api/asm/scope",headers=headers,json={"domain":"review.test","authorization_ref":"LAB-2026-02","owner":"Security Lab","enabled":True})
  payload={"domains":["review.test"],"assets":[{"fqdn":"portal.review.test","port":443,"title":"Portal"}],"findings":[{"fqdn":"portal.review.test","port":443,"category":"tecnologia_obsoleta","severity":"Media","evidence":{"server":"old"},"explanation":"Tecnología de laboratorio pendiente de validación.","recommendation":"Actualizar el componente validado.","confidence":0.6}]}
  self.assertEqual(self.client.post("/api/asm/lab-observations",headers=headers,json=payload).status_code,200)
  queue=self.client.get("/api/asm/review-queue",headers=headers).json()
  self.assertEqual(len(queue),1)
  finding_id=queue[0]["id"]
  updated=self.client.patch(f"/api/asm/findings/{finding_id}",headers=headers,json={"assignee_id":1,"status":"en_remediacion","comment":"Validación iniciada."})
  self.assertEqual(updated.status_code,200,updated.text)
  self.assertEqual(updated.json()["assignee_id"],1)
  comments=self.client.get(f"/api/asm/findings/{finding_id}/comments",headers=headers).json()
  self.assertEqual(comments[0]["comment"],"Validación iniciada.")
  self.assertEqual(self.client.get("/api/asm/review-queue",headers=headers).json()[0]["status"],"en_remediacion")
  detail=self.client.get(f"/api/asm/findings/{finding_id}",headers=headers)
  self.assertEqual(detail.status_code,200,detail.text)
  self.assertTrue(any(event["event"]=="status_change" for event in detail.json()["history"]))

 def test_manual_scan_requires_complete_operational_authorization(self):
  token=self.login(); headers={"Authorization":f"Bearer {token}"}
  self.client.post("/api/asm/scope",headers=headers,json={"domain":"gated.test","authorization_ref":"AUTH-2026","owner":"Security Lab","enabled":True})
  response=self.client.post("/api/asm/scans",headers=headers,json={"justification":"Validación controlada del gate operativo","confirmation":"AUTORIZO-SCAN"})
  self.assertEqual(response.status_code,409,response.text)
  self.assertIn("autorización",response.text.lower())

 def test_all_report_formats_include_downloadable_content(self):
  token=self.login(); headers={"Authorization":f"Bearer {token}"}
  expected={"xlsx":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","docx":"application/vnd.openxmlformats-officedocument.wordprocessingml.document","pdf":"application/pdf"}
  for kind,content_type in expected.items():
   response=self.client.get(f"/api/asm/reports/{kind}",headers=headers)
   self.assertEqual(response.status_code,200,response.text)
   self.assertIn(content_type,response.headers["content-type"])
   self.assertGreater(len(response.content),100)

 def test_local_automation_outbox_and_ticket_queue(self):
  token=self.login(); headers={"Authorization":f"Bearer {token}"}
  settings=self.client.put("/api/automation/settings",headers=headers,json={"enabled":True,"channels":["outbox"],"create_tickets":True,"ticket_provider":"manual"})
  self.assertEqual(settings.status_code,200,settings.text)
  self.client.post("/api/asm/scope",headers=headers,json={"domain":"alerts.test","authorization_ref":"LAB-2026-03","owner":"Security Lab","enabled":True})
  payload={"domains":["alerts.test"],"assets":[{"fqdn":"admin.alerts.test","port":443,"title":"Admin"}],"findings":[{"fqdn":"admin.alerts.test","port":443,"category":"login_expuesto","severity":"Alta","evidence":{"title":"Admin"},"explanation":"Panel de laboratorio que requiere atención prioritaria.","recommendation":"Restringir el acceso administrativo.","confidence":0.95}]}
  self.assertEqual(self.client.post("/api/asm/lab-observations",headers=headers,json=payload).status_code,200)
  outbox=self.client.get("/api/automation/outbox",headers=headers).json()
  self.assertEqual(len(outbox),1)
  self.assertEqual(outbox[0]["status"],"queued")
  self.assertEqual(outbox[0]["payload"]["delivery"],"not_sent")
  acknowledged=self.client.post(f"/api/automation/outbox/{outbox[0]['id']}/acknowledge",headers=headers,json={"note":"Revisado en laboratorio"})
  self.assertEqual(acknowledged.status_code,200,acknowledged.text)
  tickets=self.client.get("/api/tickets",headers=headers).json()
  self.assertEqual(len(tickets),1)
  self.assertEqual(tickets[0]["provider"],"manual")

 def test_ai_evaluation_falls_back_to_human_review_when_service_is_unavailable(self):
  token=self.login(); headers={"Authorization":f"Bearer {token}"}
  self.client.post("/api/asm/scope",headers=headers,json={"domain":"ai.test","authorization_ref":"LAB-2026-04","owner":"Security Lab","enabled":True})
  payload={"domains":["ai.test"],"assets":[{"fqdn":"admin.ai.test","port":443,"title":"Admin"}],"findings":[{"fqdn":"admin.ai.test","port":443,"category":"login_expuesto","severity":"Alta","evidence":{"title":"Admin"},"explanation":"Panel de laboratorio preparado para evaluación local.","recommendation":"Restringir acceso administrativo.","confidence":0.8}]}
  self.assertEqual(self.client.post("/api/asm/lab-observations",headers=headers,json=payload).status_code,200)
  finding_id=self.client.get("/api/asm/findings",headers=headers).json()[0]["id"]
  self.assertEqual(self.client.post(f"/api/asm/findings/{finding_id}/evaluate",headers=headers).status_code,503)


if __name__ == "__main__": unittest.main()
