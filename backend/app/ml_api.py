"""CRISP-DM routes registered with the application's existing auth, DB and audit."""
import json
import threading
from typing import Any, Literal

from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from app import ml_engine as ml


class CSVInput(BaseModel):
    name: str = Field(min_length=3, max_length=100)
    content: str = Field(min_length=3, max_length=ml.MAX_CSV_BYTES)


class TrainInput(BaseModel):
    dataset_id: str = Field(pattern=r'^[a-f0-9]{32}$')
    objective: str = Field(min_length=12, max_length=1000)
    target: str = Field(min_length=1, max_length=100)
    features: list[str] = Field(min_length=1, max_length=39)
    task: Literal['classification', 'regression'] = 'classification'
    test_size: float = Field(default=.15, ge=.1, le=.4)
    validation_size: float = Field(default=.15, ge=.1, le=.3)
    seed: int = Field(default=42, ge=0, le=2147483647)
    minimum_score: float = Field(default=.6, ge=0, le=1)
    group_column: str | None = Field(default=None, max_length=100)


class PredictInput(BaseModel):
    records: list[dict[str, Any]] = Field(min_length=1, max_length=100)


def register(core):
    app, Setting = core.app, core.Setting
    # Bound local training concurrency; synchronous jobs are intentionally limited.
    training_lock = threading.Lock()
    read = core.require('ml_read')
    write = core.require('ml_write')

    def get(db, key):
        item = db.get(Setting, key)
        if not item:
            raise HTTPException(404, 'Dataset o experimento no encontrado.')
        return item.value

    def put(db, key, value):
        item = db.get(Setting, key)
        if item:
            item.value = value
        else:
            db.add(Setting(key=key, value=value))

    def entries(db, prefix):
        return [item.value for item in db.scalars(select(Setting).where(Setting.key.startswith(prefix)))]

    def public_run(run):
        return {k: v for k, v in run.items() if k != 'model_blob'}

    def summary(data):
        return {k: v for k, v in data.items() if k not in ('rows', 'eda')} | {
            'row_count': data['eda']['rows'], 'columns': [c['name'] for c in data['eda']['columns']]}

    def save_dataset(db, data, p, request):
        put(db, 'ml_dataset:' + data['id'], data)
        core.audit(db, p, 'ml_dataset_create', 'ml', request, {'dataset_id': data['id'], 'rows': len(data['rows']), 'sha256': data['sha256']})
        db.commit()
        return summary(data) | {'eda': data['eda']}

    @app.get('/api/ml/overview')
    def overview(p=Depends(read), db=Depends(core.session_dep)):
        active = db.get(Setting, 'ml_active')
        return {'datasets': sorted([summary(d) for d in entries(db, 'ml_dataset:')], key=lambda d: d['created_at'], reverse=True),
                'runs': sorted([public_run(r) for r in entries(db, 'ml_run:')], key=lambda r: r['created_at'], reverse=True),
                'active_run_id': active.value.get('run_id') if active else None,
                'limits': {'rows': ml.MAX_ROWS, 'columns': ml.MAX_COLUMNS, 'csv_bytes': ml.MAX_CSV_BYTES},
                'phases': ['Comprensión del negocio', 'Comprensión de los datos / EDA', 'Preparación', 'Modelado', 'Evaluación', 'Despliegue y seguimiento']}

    @app.post('/api/ml/datasets/csv')
    def import_csv(body: CSVInput, request: Request, p=Depends(write), db=Depends(core.session_dep)):
        try:
            data = ml.dataset(body.name, ml.read_csv(body.content), 'csv')
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return save_dataset(db, data, p, request)

    @app.post('/api/ml/datasets/findings')
    def import_findings(request: Request, p=Depends(write), db=Depends(core.session_dep)):
        findings = db.scalars(select(core.Finding).where(core.Finding.reviewed_by.is_not(None), core.Finding.reviewed_at.is_not(None)).order_by(core.Finding.id).limit(ml.MAX_ROWS + 1)).all()
        if len(findings) > ml.MAX_ROWS:
            raise HTTPException(422, 'Hay más de 5000 hallazgos revisados. Exporte y seleccione una muestra documentada.')
        rows = []
        for finding in findings:
            asset = db.get(core.Asset, finding.asset_id)
            if not asset:
                continue
            evidence = finding.evidence or {}
            # Exclude previous severity, confidence, review status and identity as predictors.
            days = evidence.get('tls_days_left')
            if not isinstance(days, (int, float)) or not math_isfinite(days):
                days = None
            rows.append({'asset_group': str(asset.id), 'category': finding.category,
                         'port': asset.port, 'protocol': asset.protocol, 'http_status': asset.http_status,
                         'tls_days_left': days, 'technology_count': len(asset.technologies or []),
                         'severity': finding.severity})
        if not rows:
            raise HTTPException(422, 'No existen hallazgos revisados por una persona. Cargue CSV etiquetado o revise hallazgos primero.')
        return save_dataset(db, ml.dataset('Hallazgos revisados', rows, 'reviewed_findings', 'asset_group'), p, request)

    @app.get('/api/ml/datasets/{dataset_id}')
    def get_dataset(dataset_id: str, p=Depends(read), db=Depends(core.session_dep)):
        data = get(db, 'ml_dataset:' + dataset_id)
        return summary(data) | {'eda': data['eda']}

    @app.post('/api/ml/train')
    def train(body: TrainInput, request: Request, p=Depends(write), db=Depends(core.session_dep)):
        data = get(db, 'ml_dataset:' + body.dataset_id)
        if not training_lock.acquire(blocking=False):
            raise HTTPException(409, 'Ya hay un entrenamiento en curso. Espere a que termine.')
        try:
            run = ml.train(data, body.target, body.features, body.task, body.test_size,
                           body.seed, body.objective, body.minimum_score, body.group_column, body.validation_size)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        finally:
            training_lock.release()
        run['created_by'] = p['username']
        put(db, 'ml_run:' + run['id'], run)
        core.audit(db, p, 'ml_train', 'ml', request, {'run_id': run['id'], 'dataset_id': data['id'], 'metrics': run['metrics']})
        db.commit()
        return public_run(run)

    @app.post('/api/ml/runs/{run_id}/activate')
    def activate(run_id: str, request: Request, p=Depends(write), db=Depends(core.session_dep)):
        run = get(db, 'ml_run:' + run_id)
        if not run['eligible']:
            raise HTTPException(422, 'El modelo debe superar el baseline y alcanzar la métrica mínima configurada.')
        put(db, 'ml_active', {'run_id': run_id, 'activated_at': ml.now(), 'activated_by': p['username']})
        core.audit(db, p, 'ml_activate', 'ml', request, {'run_id': run_id})
        db.commit()
        return {'active_run_id': run_id}

    @app.post('/api/ml/deactivate')
    def deactivate(request: Request, p=Depends(write), db=Depends(core.session_dep)):
        put(db, 'ml_active', {'run_id': None, 'deactivated_at': ml.now()})
        core.audit(db, p, 'ml_deactivate', 'ml', request)
        db.commit()
        return {'active_run_id': None}

    @app.post('/api/ml/predict')
    def predict(body: PredictInput, request: Request, p=Depends(read), db=Depends(core.session_dep)):
        if len(json.dumps(body.records)) > 100_000:
            raise HTTPException(422, 'El lote de predicción supera 100 KB.')
        active = db.get(Setting, 'ml_active')
        if not active or not active.value.get('run_id'):
            raise HTTPException(409, 'Active un modelo evaluado antes de predecir.')
        run = get(db, 'ml_run:' + active.value['run_id'])
        try:
            result = ml.predict(run, body.records)
        except (ValueError, TypeError) as exc:
            raise HTTPException(422, str(exc)) from exc
        # Persist counters, never prediction inputs (which can be sensitive).
        key = 'ml_monitor:' + run['id']
        monitor = db.get(Setting, key)
        previous = monitor.value if monitor else {'predictions': 0, 'review_required': 0, 'unknown_categories': 0}
        counts = {'predictions': previous['predictions'] + len(result['results']),
                  'review_required': previous['review_required'] + sum(r['requires_review'] for r in result['results']),
                  'unknown_categories': previous['unknown_categories'] + sum(bool(r['unseen_categories']) for r in result['results']),
                  'last_prediction_at': ml.now()}
        put(db, key, counts)
        core.audit(db, p, 'ml_predict', 'ml', request, {'run_id': run['id'], 'count': len(body.records)})
        db.commit()
        return result

    @app.get('/api/ml/monitor')
    def monitor(p=Depends(read), db=Depends(core.session_dep)):
        return {item.key.removeprefix('ml_monitor:'): item.value for item in db.scalars(select(Setting).where(Setting.key.startswith('ml_monitor:')))}


def math_isfinite(value):
    import math
    return math.isfinite(value)
