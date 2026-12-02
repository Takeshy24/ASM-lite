"""Persist reproducible suite outcomes without rewriting operational data."""
import json
import os
import platform
import re
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUTPUT=ROOT/'output/validation'
OUTPUT.mkdir(parents=True,exist_ok=True)
python=ROOT/'backend/.venv/Scripts/python.exe'
ai_python=ROOT/'ai-service/.venv/Scripts/python.exe'
results=[]
for name in ('backend','scanner','ai-service','streamlit_app'):
    start=time.perf_counter()
    executable=ai_python if name=='ai-service' else python
    run=subprocess.run([str(executable),'-m','unittest','discover','-s','tests','-v'],cwd=ROOT/name,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=180)
    log=run.stdout+'\n'+run.stderr
    (OUTPUT/(name+'-tests.log')).write_text(log,encoding='utf-8')
    matches=re.findall(r'Ran (\d+) tests?',log)
    results.append({'suite':name,'tests':int(matches[-1]) if matches else 0,'passed':run.returncode==0,'elapsed_seconds':time.perf_counter()-start,'log':name+'-tests.log'})
    print(name,results[-1]['tests'],'passed' if run.returncode==0 else 'FAILED',flush=True)

env=dict(os.environ)
env['ASM_DATABASE_URL']='sqlite:///'+(Path(tempfile.gettempdir())/'asm_master_migration_validation.db').as_posix()
migration=subprocess.run([str(python),'-m','alembic','upgrade','head'],cwd=ROOT/'backend',env=env,capture_output=True,text=True,timeout=60)
(OUTPUT/'migration.log').write_text(migration.stdout+'\n'+migration.stderr,encoding='utf-8')
report={'date':datetime.now(timezone.utc).isoformat(),'platform':platform.platform(),'suites':results,
        'total_tests':sum(r['tests'] for r in results),'all_passed':all(r['passed'] for r in results),
        'sqlite_migration_passed':migration.returncode==0}
(OUTPUT/'test-summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
raise SystemExit(0 if report['all_passed'] and report['sqlite_migration_passed'] else 1)
