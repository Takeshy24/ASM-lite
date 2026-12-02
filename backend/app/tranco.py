"""Authenticated, audited access to the verified historical article results."""
import json
import hashlib
from functools import lru_cache
from pathlib import Path
import joblib
import pandas as pd
import sklearn
from fastapi import Depends, Request, HTTPException
from pydantic import BaseModel, Field

DATA = Path(__file__).parent/'data/tranco'

class ReentryInput(BaseModel):
    previous_rank: int = Field(ge=1, le=100000)
    onset_rank: int = Field(ge=100001, le=200001, description='200001 means absent in the observed top 200000')

@lru_cache(maxsize=1)
def load_model():
    report=json.loads((DATA/'ai_report.json').read_text(encoding='utf-8'))
    raw=DATA/'reentry_model.joblib'
    if hashlib.sha256(raw.read_bytes()).hexdigest()!=report['model_sha256']:
        raise ValueError('Model integrity check failed')
    if sklearn.__version__!=report['versions']['sklearn']:
        raise ValueError('Model runtime version mismatch; use the pinned AI constraints')
    return joblib.load(raw), report

def register(m):
    @m.app.get('/api/research/tranco')
    def study(request: Request, p=Depends(m.principal), db=Depends(m.session_dep)):
        result = json.loads((Path(__file__).parent/'data/tranco/study.json').read_text(encoding='utf-8'))
        m.audit(db,p,'tranco_study_view','research',request,{'publications':10,'policies':12})
        db.commit()
        return result

    @m.app.get('/api/research/tranco/ai')
    def ai_report(request: Request, p=Depends(m.principal), db=Depends(m.session_dep)):
        report=json.loads((DATA/'ai_report.json').read_text(encoding='utf-8'))
        examples=json.loads((DATA/'test_examples.json').read_text(encoding='utf-8'))
        m.audit(db,p,'tranco_ai_view','ai',request,{'model':report['selected_model']})
        db.commit()
        return {'report':report,'historical_test_examples':examples}

    @m.app.post('/api/research/tranco/predict')
    def predict(body:ReentryInput, request:Request, p=Depends(m.principal), db=Depends(m.session_dep)):
        if p['role'] not in ('Administrador','Analista'):
            raise HTTPException(403,'La inferencia requiere rol Administrador o Analista.')
        try:
            artifact,report=load_model()
        except (OSError,ValueError) as exc:
            raise HTTPException(503,'Motor no disponible: verificar artefacto y versiones.') from exc
        values=[body.previous_rank,body.onset_rank,body.onset_rank-body.previous_rank,int(body.onset_rank==200001)]
        probability=float(artifact['pipeline'].predict_proba(pd.DataFrame([values],columns=artifact['features']))[0,1])
        result={'probability_reentry_14d':probability,'predicted_reentry_14d':probability>=artifact['threshold'],
                'threshold':artifact['threshold'],'model':report['selected_model'],'model_sha256':report['model_sha256'],
                'decision':'human_review_required','horizon_days':14,'features':dict(zip(artifact['features'],values))}
        m.audit(db,p,'tranco_ai_predict','ai',request,{'model':report['selected_model'],'previous_rank':body.previous_rank,'onset_rank':body.onset_rank,'probability':probability})
        db.commit()
        return result
