import sys
sys.path.insert(0,"/app")
import json,os,socket
from datetime import datetime,timedelta,timezone
from app.main import require_lab_gate,resolve_authorized_host
from app.tooling import cli_observe,tools_available
now=datetime.now(timezone.utc)
os.environ.update(ASM_SCAN_ENABLED='true',ASM_SCANNER_MODE='laboratory',ASM_IDS_WINDOW_APPROVED='true',
 ASM_LAB_AUTHORIZATION_REF='OWNED-CONTAINER-FIXTURE-20261121',ASM_FIXED_SOURCE_IP=socket.gethostbyname(socket.gethostname()),
 ASM_LAB_ALLOWLIST='lab.asm.test',ASM_LAB_HOST_ALLOWLIST='admin.lab.asm.test',ASM_LAB_ALLOW_PRIVATE='true',
 ASM_SCAN_WINDOW_START=(now-timedelta(minutes=1)).isoformat(),ASM_SCAN_WINDOW_END=(now+timedelta(minutes=15)).isoformat())
observations=[]
for port in (80,443):
 result=cli_observe('admin.lab.asm.test',port,require_lab_gate,resolve_authorized_host)
 observations.append(result)
print(json.dumps({'source':'Owned isolated Docker fixture; no third-party target','tools':tools_available(),'observations':observations},ensure_ascii=False,indent=2))

assert all(o.get("complete") for o in observations), "Un sondeo no fue verificable"
assert observations[0]["http_status"]==200
assert observations[1]["tls"]["expired"] and observations[1]["tls"]["self_signed"]
