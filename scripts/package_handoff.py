"""Create a local release archive; does not publish or deploy anything."""
import hashlib
import json
import os
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'datasets/tranco'
# Refresh the dataset manifest after the reproducible AI experiment.
(DATA/'SHA256SUMS.txt').write_text(''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(DATA).as_posix()}\n' for p in sorted(DATA.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.txt'),encoding='utf-8')
out=ROOT/'output/handoff/ASM_Lite_React_FastAPI_PostgreSQL_Streamlit.zip'
exclude={'node_modules','.venv','venv','__pycache__','.git','dist','.pytest_cache','.repair-caniuse'}
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as archive:
    for folder in ('frontend','backend','ai-service','scanner','streamlit_app','datasets','deployment','docs','.github','database','scripts','n8n/workflows'):
        for parent,dirs,files in os.walk(ROOT/folder):
            dirs[:]=[d for d in dirs if d not in exclude]
            for filename in files:
                p=Path(parent)/filename
                if filename=='.env' or p.suffix in ('.db','.sqlite','.pem','.key','.pyc') or filename=='apply-localization.mjs':continue
                archive.write(p,p.relative_to(ROOT))
    for name in ('README.md','.gitignore','.env.example','docker-compose.yml','start-local-stack.ps1','output/article/Articulo_Tranco_Motor_IA_APA.docx'):
        if (ROOT/name).exists():archive.write(ROOT/name,name)
with zipfile.ZipFile(out) as archive:
    assert archive.testzip() is None
    names=archive.namelist()
    assert len([p for p in names if p.startswith('datasets/tranco/tranco200/') and p.endswith('.csv')])==10
    assert 'backend/app/data/tranco/reentry_model.joblib' in names
    assert not any(p.endswith('/.env') or '/node_modules/' in p or '/.venv/' in p for p in names)
print(json.dumps({'archive':str(out),'bytes':out.stat().st_size,'files':len(names),'verified':True}))
