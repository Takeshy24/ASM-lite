"""Generate importable local workflows. No credentials are embedded."""
import json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
steps=['scope','evidence','rules','ai','persist','diff','alerts','tickets','reports','audit']
nodes=[{'id':'local-trigger','name':'01 · Inicio local','type':'n8n-nodes-base.webhook','typeVersion':2,'position':[0,0],'webhookId':'asm-local','parameters':{'httpMethod':'POST','path':'asm-local','responseMode':'lastNode','options':{}}}]
for i,step in enumerate(steps,2):
 nodes.append({'id':'local-'+step,'name':f'{i:02} · {step}','type':'n8n-nodes-base.httpRequest','typeVersion':4.2,'position':[(i-1)*230,0],'parameters':{'method':'POST','url':'http://127.0.0.1:8001/api/internal/local/'+step,'sendHeaders':True,'headerParameters':{'parameters':[{'name':'Authorization','value':'=Bearer {{$env.ASM_SERVICE_TOKEN}}'}]},'sendBody':True,'specifyBody':'json','jsonBody':"={{JSON.stringify({run_id:$('01 · Inicio local').first().json.body.run_id})}}",'options':{'timeout':180000}}})
connections={a['name']:{'main':[[{'node':b['name'],'type':'main','index':0}]]} for a,b in zip(nodes,nodes[1:])}
workflow={'id':'asmLocalEvidence001','name':'ASM Lite | Automatización local completa','nodes':nodes,'connections':connections,'active':False,'settings':{'executionOrder':'v1','saveDataSuccessExecution':'all','saveDataErrorExecution':'all','errorWorkflow':'asmLocalErrors001'}}
(root/'n8n/workflows/asm-local.json').write_text(json.dumps(workflow,ensure_ascii=False,indent=2),encoding='utf-8')
error={'id':'asmLocalErrors001','name':'ASM Lite | Errores locales','active':False,'settings':{'executionOrder':'v1'},'nodes':[{'id':'err','name':'Error Trigger','type':'n8n-nodes-base.errorTrigger','typeVersion':1,'position':[0,0],'parameters':{}},{'id':'audit','name':'Registrar error local','type':'n8n-nodes-base.httpRequest','typeVersion':4.2,'position':[240,0],'parameters':{'method':'POST','url':'http://127.0.0.1:8001/api/internal/log','sendHeaders':True,'headerParameters':{'parameters':[{'name':'Authorization','value':'=Bearer {{$env.ASM_SERVICE_TOKEN}}'}]},'sendBody':True,'specifyBody':'json','jsonBody':"={{JSON.stringify({action:'local_n8n_error',execution_id:$json.execution.id,status:'failed',details:{message:$json.execution.error.message}})}}",'options':{}}}],'connections':{'Error Trigger':{'main':[[{'node':'Registrar error local','type':'main','index':0}]]}}}
(root/'n8n/workflows/asm-local-error.json').write_text(json.dumps(error,ensure_ascii=False,indent=2),encoding='utf-8')
