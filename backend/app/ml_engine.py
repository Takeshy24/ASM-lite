"""Local, bounded tabular learning. No network access and no user-supplied pickles."""
from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
import math
from datetime import datetime, timezone
from uuid import uuid4

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (accuracy_score, classification_report, confusion_matrix,
                             f1_score, mean_absolute_error, mean_squared_error, r2_score)
from sklearn.model_selection import GroupShuffleSplit, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

MAX_ROWS = 5000
MAX_COLUMNS = 40
MAX_CSV_BYTES = 2_000_000


def now():
    return datetime.now(timezone.utc).isoformat()


def clean_json(value):
    """Convert numpy values and nonfinite numbers for strict JSON storage/responses."""
    if isinstance(value, dict):
        return {str(k): clean_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean_json(v) for v in value]
    if hasattr(value, 'item'):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def read_csv(content: str):
    if len(content.encode('utf-8')) > MAX_CSV_BYTES:
        raise ValueError('El CSV supera el límite de 2 MB.')
    try:
        reader = csv.reader(io.StringIO(content.lstrip('\ufeff')), strict=True)
        header = next(reader)
        header = [name.strip() for name in header]
        if not 2 <= len(header) <= MAX_COLUMNS or any(not c or len(c) > 100 for c in header):
            raise ValueError('Use entre 2 y 40 columnas con nombres de 1 a 100 caracteres.')
        if len(set(header)) != len(header):
            raise ValueError('Hay nombres de columnas duplicados.')
        rows = []
        for line in reader:
            if not line or all(not v.strip() for v in line):
                continue
            if len(line) != len(header):
                raise ValueError('Todas las filas deben tener el mismo número de columnas.')
            if len(rows) >= MAX_ROWS:
                raise ValueError('El límite es de 5000 filas por dataset.')
            if any(len(v) > 2000 for v in line):
                raise ValueError('Cada celda admite hasta 2000 caracteres.')
            rows.append({k: v.strip() or None for k, v in zip(header, line)})
    except (csv.Error, StopIteration) as exc:
        raise ValueError('CSV inválido. Use UTF-8, cabecera y separador coma.') from exc
    if not rows:
        raise ValueError('El dataset no contiene filas.')
    return rows


def frame(rows):
    df = pd.DataFrame(rows)
    for column in df:
        values = df[column].replace('', None)
        numeric = pd.to_numeric(values, errors='coerce')
        if values.notna().any() and numeric[values.notna()].notna().all():
            df[column] = numeric.astype(float).replace([np.inf, -np.inf], np.nan)
        else:
            df[column] = values.map(lambda x: str(x) if pd.notna(x) else np.nan)
    return df


def eda(rows):
    df = frame(rows)
    columns = []
    for name in df:
        s = df[name]
        numeric = pd.api.types.is_numeric_dtype(s)
        item = {'name': name, 'type': 'numeric' if numeric else 'categorical',
                'missing': int(s.isna().sum()), 'unique': int(s.nunique())}
        if numeric:
            item['stats'] = clean_json(s.describe().to_dict())
            if s.notna().any():
                counts, bins = np.histogram(s.dropna(), bins=min(10, max(1, s.nunique())))
                item['distribution'] = [{'name': f'{bins[i]:.3g} – {bins[i+1]:.3g}', 'count': int(n)} for i, n in enumerate(counts)]
        else:
            item['distribution'] = [{'name': str(k), 'count': int(v)} for k, v in s.value_counts().head(10).items()]
        columns.append(item)
    return {'rows': len(df), 'columns': columns, 'duplicates': int(df.duplicated().sum()),
            'missing_cells': int(df.isna().sum().sum()),
            'correlations': clean_json(df.select_dtypes(include='number').corr().to_dict()),
            'preview': rows[:10]}


def dataset(name, rows, source, group_column=None):
    digest = hashlib.sha256(json.dumps(rows, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return {'id': uuid4().hex, 'name': name, 'created_at': now(), 'source': source,
            'sha256': digest, 'rows': rows, 'eda': eda(rows), 'group_column': group_column}


def train(data, target, features, task, test_size, seed, objective, minimum_score, group_column=None, validation_size=.15):
    df = frame(data['rows'])
    group_column = data.get('group_column') or group_column
    if target not in df or not features or len(set(features)) != len(features):
        raise ValueError('Seleccione una variable objetivo y variables de entrada sin duplicados.')
    if target in features or any(f not in df for f in features):
        raise ValueError('La variable objetivo no puede usarse como entrada.')
    if group_column and (group_column not in df or group_column in features or group_column == target):
        raise ValueError('La columna de agrupación debe existir y quedar fuera del objetivo y las entradas.')
    selected = list(dict.fromkeys(features + [target] + ([group_column] if group_column else [])))
    prepared = df[selected].dropna(subset=[target] + ([group_column] if group_column else []))
    missing_target = len(df) - len(prepared)
    # Identical predictors cannot appear in both partitions or have conflicting labels.
    conflicts = prepared.groupby(features, dropna=False)[target].nunique()
    if (conflicts > 1).any():
        raise ValueError('Hay entradas idénticas con etiquetas contradictorias. Revise las variables y etiquetas.')
    before = len(prepared)
    prepared = prepared.drop_duplicates(subset=features).reset_index(drop=True)
    if len(prepared) < 20:
        raise ValueError('Se requieren al menos 20 filas únicas con objetivo válido.')
    if any(prepared[f].notna().sum() == 0 for f in features):
        raise ValueError('Excluya las variables completamente vacías.')
    x = prepared[features].copy()
    y = prepared[target]
    if task == 'classification':
        y = y.astype(str)
        counts = y.value_counts()
        if not 2 <= len(counts) <= 20 or counts.min() < 3:
            raise ValueError('Clasificación requiere entre 2 y 20 clases y al menos 3 filas únicas por clase.')
    else:
        y = pd.to_numeric(y, errors='coerce')
        if y.isna().any() or y.nunique() < 2:
            raise ValueError('Regresión requiere un objetivo numérico finito y no constante.')
    indices = np.arange(len(x))
    if not .1 <= test_size <= .4 or not .1 <= validation_size <= .3 or test_size + validation_size >= .6:
        raise ValueError('Particiones inválidas: reserve validación y prueba sin reducir entrenamiento por debajo del 40%.')
    if group_column:
        if prepared[group_column].nunique() < 5:
            raise ValueError('Se requieren al menos 5 grupos independientes.')
        tr, te = next(GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed).split(x, y, prepared[group_column]))
    else:
        try:
            tr, te = train_test_split(indices, test_size=test_size, random_state=seed,
                                      stratify=y if task == 'classification' else None)
        except ValueError as exc:
            raise ValueError('La partición no admite todas las clases. Aumente datos o tamaño de prueba.') from exc
    # Reserve validation BEFORE tuning; neither validation nor test enters CV fitting.
    try:
        if group_column:
            train_pos, validation_pos = next(GroupShuffleSplit(n_splits=1, test_size=validation_size/(1-test_size), random_state=seed+1).split(x.iloc[tr], y.iloc[tr], prepared[group_column].iloc[tr]))
            va = tr[validation_pos]
            tr = tr[train_pos]
        else:
            tr, va = train_test_split(tr, test_size=validation_size/(1-test_size), random_state=seed+1,
                                     stratify=y.iloc[tr] if task == 'classification' else None)
    except ValueError as exc:
        raise ValueError('Datos insuficientes para separar entrenamiento, validación y prueba.') from exc
    if len(va) < 3 or task == 'classification' and (set(y.iloc[tr]) != set(y) or set(y.iloc[va]) != set(y)):
        raise ValueError('Todas las clases deben estar representadas en entrenamiento y validación.')
    if len(te) < 5 or (task == 'classification' and (set(y.iloc[tr]) != set(y) or set(y.iloc[te]) != set(y))):
        raise ValueError('La partición requiere al menos 5 filas de prueba y todas las clases en ambas particiones.')
    numeric = [c for c in features if pd.api.types.is_numeric_dtype(x[c])]
    categorical = [c for c in features if c not in numeric]
    preprocessing = ColumnTransformer([
        ('numeric', Pipeline([('impute', SimpleImputer(strategy='median', keep_empty_features=True)), ('scale', StandardScaler())]), numeric),
        ('categorical', Pipeline([('impute', SimpleImputer(strategy='constant', fill_value='sin_dato')),
                                  ('encode', OneHotEncoder(handle_unknown='ignore', max_categories=30))]), categorical),
    ])
    if task == 'classification':
        estimators = [('logistic_regression', LogisticRegression(max_iter=1000, class_weight='balanced', random_state=seed)),
                      ('random_forest', RandomForestClassifier(n_estimators=80, max_depth=12, class_weight='balanced', random_state=seed, n_jobs=1))]
        baseline = DummyClassifier(strategy='most_frequent')
        scoring = lambda truth, pred: f1_score(truth, pred, average='macro', zero_division=0)
    else:
        estimators = [('ridge', Ridge(solver='lsqr')),
                      ('random_forest', RandomForestRegressor(n_estimators=80, max_depth=12, random_state=seed, n_jobs=1))]
        baseline = DummyRegressor(strategy='mean')
        scoring = r2_score
    # Model selection is confined to training via cross validation; holdout used once.
    from sklearn.base import clone
    from sklearn.model_selection import GroupKFold, StratifiedKFold, KFold, cross_val_score
    train_x, test_x, train_y, test_y = x.iloc[tr], x.iloc[te], y.iloc[tr], y.iloc[te]
    groups = prepared[group_column].iloc[tr] if group_column else None
    folds = min(3, int(train_y.value_counts().min())) if task == 'classification' else 3
    if groups is not None:
        folds = min(folds, groups.nunique())
        cv = GroupKFold(n_splits=folds) if folds >= 2 else None
    else:
        cv = StratifiedKFold(n_splits=folds, shuffle=True, random_state=seed) if task == 'classification' else KFold(n_splits=3, shuffle=True, random_state=seed)
    if folds < 2 or cv is None:
        raise ValueError('No hay suficientes datos de entrenamiento para validación cruzada.')
    candidates = []
    pipelines = {}
    for name, estimator in estimators:
        pipeline = Pipeline([('prepare', clone(preprocessing)), ('model', estimator)])
        scores = cross_val_score(pipeline, train_x, train_y, cv=cv, groups=groups,
                                 scoring='f1_macro' if task == 'classification' else 'r2', error_score='raise')
        if not np.isfinite(scores).all():
            raise ValueError('La validación no produjo métricas finitas. Revise los datos.')
        pipeline.fit(train_x, train_y)
        validation_score = float(scoring(y.iloc[va], pipeline.predict(x.iloc[va])))
        candidates.append({'algorithm': name, 'cv_score': float(scores.mean()), 'cv_std': float(scores.std()), 'validation_score': validation_score})
        pipelines[name] = pipeline
    winner = max(candidates, key=lambda c: (c['validation_score'], c['cv_score']))['algorithm']
    pipeline = pipelines[winner].fit(train_x, train_y)
    predicted = pipeline.predict(test_x)
    baseline.fit(train_x, train_y)
    baseline_score = float(scoring(test_y, baseline.predict(test_x)))
    if task == 'classification':
        labels = sorted(set(y))
        metrics = {'f1_macro': float(scoring(test_y, predicted)), 'accuracy': float(accuracy_score(test_y, predicted)),
                   'labels': labels, 'confusion_matrix': confusion_matrix(test_y, predicted, labels=labels).tolist(),
                   'per_class': classification_report(test_y, predicted, labels=labels, output_dict=True, zero_division=0)}
        score = metrics['f1_macro']
    else:
        metrics = {'r2': float(r2_score(test_y, predicted)), 'mae': float(mean_absolute_error(test_y, predicted)),
                   'rmse': float(math.sqrt(mean_squared_error(test_y, predicted)))}
        score = metrics['r2']
    buffer = io.BytesIO()
    joblib.dump(pipeline, buffer)
    run = {'id': uuid4().hex, 'created_at': now(), 'dataset_id': data['id'], 'dataset_sha256': data['sha256'],
           'objective': objective, 'task': task, 'target': target, 'features': features,
           'numeric': numeric, 'categorical': categorical, 'algorithm': winner, 'seed': seed,
           'test_size': test_size, 'validation_size': validation_size, 'train_rows': len(tr), 'validation_rows': len(va), 'test_rows': len(te), 'group_column': group_column,
           'split': {'strategy': 'grouped' if group_column else 'stratified' if task == 'classification' else 'random',
                     'train_indices': tr.tolist(), 'validation_indices': va.tolist(), 'test_indices': te.tolist(),
                     'group_overlap': False if group_column else None},
           'preparation': {'missing_target_or_group_removed': missing_target, 'duplicate_inputs_removed': before - len(prepared),
                           'numeric_imputation': 'median', 'scaling': 'standard', 'categorical_encoding': 'one_hot',
                           'fit_scope': 'training_only', 'cv_folds': int(folds)},
           'candidates': candidates, 'metrics': metrics, 'baseline_score': baseline_score,
           'minimum_score': minimum_score, 'eligible': bool(score >= minimum_score and score > baseline_score),
           'versions': {'sklearn': sklearn.__version__, 'pandas': pd.__version__},
           'limitations': 'Evaluación local con partición reservada; no demuestra validez en producción. Probabilidades sin calibrar. Revisar fuga semántica, sesgo y deriva.',
           'model_blob': base64.b64encode(buffer.getvalue()).decode()}
    return clean_json(run)


def predict(run, records):
    if run['versions']['sklearn'] != sklearn.__version__:
        raise ValueError('La versión de scikit-learn cambió. Reentrene antes de predecir.')
    required = set(run['features'])
    if any(set(row) != required for row in records):
        raise ValueError('Cada registro debe contener exactamente las variables de entrada del modelo.')
    x = pd.DataFrame(records)
    for name in run['numeric']:
        original = x[name]
        x[name] = pd.to_numeric(original, errors='coerce')
        if (original.notna() & x[name].isna()).any() or np.isinf(x[name]).any():
            raise ValueError(f'La variable {name} requiere números finitos o null.')
    for name in run['categorical']:
        x[name] = x[name].map(lambda v: str(v) if v is not None else np.nan)
    # Only bytes generated by this process and persisted in the authenticated DB.
    pipeline = joblib.load(io.BytesIO(base64.b64decode(run['model_blob'])))
    values = pipeline.predict(x[run['features']])
    probabilities = pipeline.predict_proba(x[run['features']]) if run['task'] == 'classification' else None
    results = []
    for i, value in enumerate(values):
        confidence = float(max(probabilities[i])) if probabilities is not None else None
        unseen = []
        if run['categorical']:
            encoder = pipeline.named_steps['prepare'].named_transformers_['categorical'].named_steps['encode']
            unseen = [c for c, known in zip(run['categorical'], encoder.categories_) if pd.notna(x.iloc[i][c]) and x.iloc[i][c] not in known]
        results.append({'prediction': value.item() if hasattr(value, 'item') else value,
                        'confidence': confidence, 'unseen_categories': unseen,
                        'requires_review': bool(confidence is None or confidence < .85 or unseen)})
    return {'run_id': run['id'], 'task': run['task'], 'results': results}
