from datetime import datetime, timezone
from uuid import uuid4
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select


class Experiment(BaseModel):
    model: str = Field(min_length=1, max_length=100)
    prompt_version: str = Field(min_length=1, max_length=100)
    cases: int = Field(ge=1, le=1000)
    macro_f1: float = Field(ge=0, le=1)
    accuracy: float = Field(ge=0, le=1)
    citation_valid_rate: float = Field(ge=0, le=1)
    review_rate: float = Field(ge=0, le=1)
    report: dict


def register(m):
    @m.app.get('/api/ai/experiments')
    def experiments(p=Depends(m.require('ml_read')), db=Depends(m.session_dep)):
        return sorted([s.value for s in db.scalars(select(m.Setting).where(m.Setting.key.startswith('ai_experiment:')))], key=lambda r: r['created_at'], reverse=True)

    @m.app.post('/api/ai/experiments')
    def save_experiment(body: Experiment, request: Request, p=Depends(m.require('ml_write')), db=Depends(m.session_dep)):
        import json
        if len(json.dumps(body.report)) > 1_000_000:
            raise HTTPException(422, 'Informe superior a 1 MB')
        item = body.model_dump() | {'id': uuid4().hex, 'created_at': datetime.now(timezone.utc).isoformat(), 'registered_by': p['username'], 'provenance': 'Informe aportado por Administrador; consultar casos y parámetros adjuntos'}
        db.add(m.Setting(key='ai_experiment:' + item['id'], value=item))
        m.audit(db, p, 'ai_experiment_register', 'ai', request, {'experiment_id': item['id'], 'model': item['model'], 'prompt_version': item['prompt_version']})
        db.commit()
        return item
