"""Reproducible REAL Ollama calls on an explicitly synthetic, rule-conditioned bank."""
import argparse
import hashlib
import json
import statistics
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
import psutil
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score


ROOT = Path(__file__).resolve().parents[1]


def rss():
    total = 0
    for process in psutil.process_iter(['name', 'memory_info']):
        try:
            if 'ollama' in (process.info['name'] or '').lower():
                total += process.info['memory_info'].rss
        except (psutil.Error, OSError):
            pass
    return total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', default='http://127.0.0.1:8002')
    parser.add_argument('--ollama-url', default='http://127.0.0.1:11434')
    parser.add_argument('--models', nargs='+', default=['llama3.2:3b'])
    parser.add_argument('--prompts', nargs='+', default=['evidence-v1', 'evidence-v2'])
    parser.add_argument('--output', default=str(ROOT/'output/validation/llm-benchmark.json'))
    args = parser.parse_args()
    source = ROOT/'ai-service/evaluation/cases.json'
    bank = json.loads(source.read_text(encoding='utf-8'))
    metadata = httpx.get(args.url+'/metadata', timeout=5).json()
    installed_response = httpx.get(args.ollama_url+'/api/tags', timeout=5)
    installed_response.raise_for_status()
    installed = {m['name']: m for m in installed_response.json().get('models', [])}
    reports = []
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    for model in args.models:
        if model not in installed:
            raise RuntimeError('Modelo no instalado: '+model+'. No se descarga automáticamente.')
        for prompt in args.prompts:
            rows = []
            for case in bank['cases']:
                payload = {'fqdn':'case-'+case['id']+'.evaluation.test','category':case['category'],
                           'base_severity':case['severity'],'evidence':case['evidence'],'prompt_version':prompt,'model_name':model}
                stop = threading.Event()
                memory = []
                def sample():
                    while not stop.is_set():
                        memory.append(rss())
                        stop.wait(.25)
                thread = threading.Thread(target=sample, daemon=True)
                thread.start()
                started = time.perf_counter()
                row = {'case_id':case['id'],'expected_category':case['category'],'expected_adjustment':case['reference_adjustment'],
                       'input_sha256':hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()}
                try:
                    response = httpx.post(args.url+'/asm/evaluate', json=payload, timeout=180)
                    response.raise_for_status()
                    result = response.json()
                    row.update(result=result, schema_valid=True,
                               citation_valid=bool(result.get('evidencia_citada')) and set(result['evidencia_citada']).issubset(case['evidence']),
                               prompt_sha256=response.headers.get('X-ASM-Prompt-SHA256'))
                except (httpx.HTTPError, ValueError, KeyError) as exc:
                    row.update(schema_valid=False, citation_valid=False, error=type(exc).__name__)
                finally:
                    row['latency_seconds'] = time.perf_counter()-started
                    stop.set();thread.join(timeout=2)
                    row['ollama_peak_rss_bytes'] = max(memory, default=0)
                row['human_review'] = not row['schema_valid'] or row['result']['confianza'] < .85
                row['human_annotation'] = {'explanation_supported':None,'recommendation_appropriate':None,'unsupported_claim':None,'reviewer':None}
                rows.append(row)
                print(model,prompt,case['id'],round(row['latency_seconds'],2),'s', 'ok' if row['schema_valid'] else 'failed',flush=True)
            truth = [r['expected_category'] for r in rows]
            predicted = [r['result']['categoria'] if r['schema_valid'] else '__invalid__' for r in rows]
            labels = sorted(set(truth))
            latencies = [r['latency_seconds'] for r in rows]
            report = {'model':model,'prompt_version':prompt,'cases':len(rows),'accuracy':float(accuracy_score(truth,predicted)),
                      'macro_f1':float(f1_score(truth,predicted,labels=labels,average='macro',zero_division=0)),
                      'citation_valid_rate':sum(r['citation_valid'] for r in rows)/len(rows),
                      'review_rate':sum(r['human_review'] for r in rows)/len(rows),
                      'report':{'dataset_version':bank['dataset_version'],'dataset_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
                                'created_at':datetime.now(timezone.utc).isoformat(),'model_metadata':installed[model],
                                'prompt_metadata':metadata,'labels':labels,'matrix_labels':labels+(['__invalid__'] if '__invalid__' in predicted else []),'confusion_matrix':confusion_matrix(truth,predicted,labels=labels+(['__invalid__'] if '__invalid__' in predicted else [])).tolist(),
                                'per_category':classification_report(truth,predicted,labels=labels,output_dict=True,zero_division=0),
                                'schema_valid_rate':sum(r['schema_valid'] for r in rows)/len(rows),
                                'adjustment_agreement':sum(r['schema_valid'] and r['result']['ajuste_severidad']==r['expected_adjustment'] for r in rows)/len(rows),
                                'latency_mean_seconds':statistics.mean(latencies),'latency_median_seconds':statistics.median(latencies),
                                'latency_max_seconds':max(latencies),'ollama_peak_rss_bytes':max(r['ollama_peak_rss_bytes'] for r in rows),
                                'human_supported_explanation_rate':None,'human_appropriate_recommendation_rate':None,'human_unsupported_claim_rate':None,
                                'limits':'Evidencia sintética y categoría candidata visible al modelo; mide concordancia pospolítica, no clasificación independiente. Una observación por caso y configuración; sin inferencia poblacional. Citas válidas no prueban sustento semántico. RSS local incluye procesos Ollama y no estima VRAM.',
                                'cases':rows}}
            reports.append(report)
            output.write_text(json.dumps(reports,ensure_ascii=False,indent=2),encoding='utf-8')
    print(output)


if __name__=='__main__':main()
