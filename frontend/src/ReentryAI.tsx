import { useEffect, useState } from 'react';
import { api } from './api';
import { language } from './locale';

export default function ReentryAI({ canPredict = true }: { canPredict?: boolean }) {
    const en = language() === 'en';
    const t = (es:string, english:string) => en ? english : es;
    const [data,setData]=useState<any>();
    const [error,setError]=useState('');
    const [result,setResult]=useState<any>();
    const [busy,setBusy]=useState(false);
    useEffect(()=>{api<any>('/api/research/tranco/ai').then(setData).catch(e=>setError(e.message));},[]);
    if(!data)return <p role={error?'alert':undefined}>{error||t('Cargando motor de IA…','Loading AI engine…')}</p>;
    const r=data.report;
    const phases=[['Comprensión del negocio','Business understanding'],['Comprensión y EDA','Understanding and EDA'],['Preparación','Preparation'],['Entrenamiento','Training'],['Evaluación','Evaluation'],['Uso del modelo','Model use']];
    return <section className="space-y-5">
        <h1 className="text-2xl font-bold">{t('Motor de IA para seguimiento de dominios','AI engine for domain monitoring')}</h1>
        <p>{t('Predice el reingreso al top 100 000 de Tranco en 14 días. Entrenado con episodios reales; la decisión de revisión sigue en manos del analista.', 'Predicts reentry into the Tranco top 100,000 within 14 days. Trained on real episodes; review decisions remain with the analyst.')}</p>
        <div className="grid gap-3 md:grid-cols-4">{[[t('Modelo entrenado','Trained model'),r.selected_model],['AP / test',r.test.average_precision.toFixed(3)],['ROC AUC / test',r.test.roc_auc.toFixed(3)],['F1 / test',r.test.f1.toFixed(3)]].map(([label,v])=><div key={label} className="panel p-4"><p>{label}</p><strong>{v}</strong></div>)}</div>
        <p>{t('Prueba temporal:','Temporal test:')} {r.test.n} {t('episodios;','episodes;')} {r.test.positives} {t('reingresos. AP de referencia:','reentries. Baseline AP:')} {r.baseline_test.average_precision.toFixed(3)}. {t('El F1 y la sensibilidad son limitados; se necesita validación en otros períodos.', 'F1 and recall are limited; validation in other periods is needed.')}</p>
        {canPredict&&<form className="panel space-y-3 p-5" onSubmit={async e=>{e.preventDefault();const form=new FormData(e.currentTarget);setBusy(true);setError('');setResult(null);try{setResult(await api('/api/research/tranco/predict',{method:'POST',body:JSON.stringify({previous_rank:Number(form.get('previous')),onset_rank:Number(form.get('onset'))})}));}catch(err:any){setError(err.message);}finally{setBusy(false);}}}>
            <h2 className="text-xl font-bold">{t('Evaluar una salida del corte','Evaluate a cutoff exit')}</h2>
            <label className="block">{t('Posición anterior (1–100 000)','Previous rank (1–100,000)')}<input className="input block mt-1" name="previous" type="number" min="1" max="100000" defaultValue="99000" required/></label>
            <label className="block">{t('Posición en la primera ausencia (100 001–200 001)','Rank at first absence (100,001–200,001)')}<input className="input block mt-1" name="onset" type="number" min="100001" max="200001" defaultValue="105000" required/></label>
            <p>{t('Use 200 001 si no aparece entre los primeros 200 000. Los valores se procesan localmente en Python y la consulta queda auditada.', 'Use 200,001 when absent from the observed top 200,000. Values are processed in Python and the request is audited.')}</p>
            <button className="btn" disabled={busy}>{busy?t('Evaluando…','Evaluating…'):t('Predecir reingreso','Predict reentry')}</button>
        </form>}
        {error&&<p role="alert">{error}</p>}
        {result&&<div className="panel p-5" role="status"><h2>{t('Probabilidad estimada de reingreso','Estimated reentry probability')}: {(100*result.probability_reentry_14d).toFixed(1)}%</h2><p>{t('Clasificación al umbral validado:','Classification at the validation threshold:')} {result.predicted_reentry_14d?t('reingreso','reentry'):t('sin reingreso','no reentry')} ({result.threshold.toFixed(3)}).</p><p>{t('Requiere revisión humana. No implica vulnerabilidad ni autoriza retirar un activo.', 'Human review required. Does not imply a vulnerability or authorize asset retirement.')}</p></div>}
        <h2 className="text-xl font-bold">CRISP-DM</h2>
        <div className="grid gap-3 md:grid-cols-3">{phases.map(([es,english],i)=><div className="panel p-4" key={es}><b>{i+1}. {t(es,english)}</b><p className="mt-2 text-sm">{en?r.crisp_dm[i].result:[`Estimar reingreso a 14 días para apoyar la revisión.`,`${r.episodes} episodios; 4 317 positivos. Integridad SHA-256 y EDA por semana.`,`Cuatro variables de la primera ausencia. Separación temporal y dominios sin solapamiento.`,`Regresión logística y gradient boosting; selección en validación.`,`AP, ROC AUC, Brier, precisión, sensibilidad, F1 y matriz de confusión.`,`Inferencia en FastAPI, React y Streamlit; auditoría y revisión humana.`][i]}</p></div>)}</div>
        <details className="panel p-4"><summary>{t('EDA: distribución semanal y calidad','EDA: weekly distribution and quality')}</summary><p>{t('Celdas faltantes','Missing cells')}: {r.eda.missing_cells}</p><table className="w-full text-sm"><thead><tr><th>{t('Inicio','Onset')}</th><th>n</th><th>{t('Reingresos','Reentries')}</th><th>%</th></tr></thead><tbody>{r.eda.weeks.map((w:any)=><tr key={w.onset}><td>{w.onset}</td><td>{w.size}</td><td>{w.sum}</td><td>{(100*w.mean).toFixed(2)}</td></tr>)}</tbody></table></details>
        <h2 className="text-xl font-bold">{t('Separación de datos','Data separation')}</h2>
        <div className="panel overflow-x-auto p-4"><table className="w-full"><thead><tr>{['Split','n',t('Positivos','Positives'),t('Inicio','Onset'),t('Etiquetas hasta','Labels through')].map(h=><th key={h} className="text-left p-2">{h}</th>)}</tr></thead><tbody>{Object.entries(r.splits).map(([name,s]:[string,any])=><tr key={name}><td>{name}</td><td>{s.n}</td><td>{s.positives}</td><td>{s.onset_min} — {s.onset_max}</td><td>{s.labels_until}</td></tr>)}</tbody></table></div>
        <p>{t('Semanas de separación: 27/10 y 10/11. Se excluyen dominios usados en conjuntos anteriores. Las ventanas móviles de Tranco todavía generan dependencia temporal.', 'Embargo weeks: Oct 27 and Nov 10. Domains used in earlier splits are excluded. Tranco rolling windows still cause temporal dependence.')}</p>
        <a className="btn inline-block" href={import.meta.env.VITE_ENGINE_URL||'http://127.0.0.1:8502'} target="_blank" rel="noreferrer">{t('Abrir motor Python en Streamlit','Open Python engine in Streamlit')}</a>
        <details><summary>{t('Reproducción histórica del conjunto de prueba','Historical test replay')}</summary><p>{t('Predicciones archivadas; las etiquetas se conocieron después del inicio de cada episodio.', 'Archived predictions; labels became available after episode onset.')}</p><div className="overflow-auto max-h-80"><table className="w-full text-sm"><thead><tr><th>Domain</th><th>P(reentry)</th><th>Observed 14d</th></tr></thead><tbody>{data.historical_test_examples.map((e:any)=><tr key={e.domain}><td>{e.domain}</td><td>{e.probability_reentry_14d.toFixed(3)}</td><td>{e.reentry_14d}</td></tr>)}</tbody></table></div></details>
    </section>;
}
