"""Connect the trained reentry model to the primary application and handoff."""
import json
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
p=ROOT/'frontend/src/App.tsx';s=p.read_text(encoding='utf-8')
if "import ReentryAI" not in s:s="import ReentryAI from './ReentryAI';\n"+s
s=s.replace("{ to: '/', label: t(\"Resumen\")", "{ to: '/operations', label: t(\"Resumen\")")
s=re.sub(r"\{ to: '/ai', label:.*?roles: \['Administrador', 'Analista'\] \},", "{ to: '/', label: language() === 'en' ? 'AI engine' : 'Motor de IA', icon: Activity, roles: ['Administrador', 'Analista', 'Gestor', 'Auditor'] },",s)
s=s.replace('<Route path="/" element={<Dashboard />}/>', '<Route path="/" element={<ReentryAI canPredict={user.role === \'Administrador\' || user.role === \'Analista\'}/>}/><Route path="/operations" element={<Dashboard />}/>')
s=re.sub(r'<Route path="/ai" element=\{user\.role.*?<Navigate to="/"/>\}/>', '<Route path="/ai" element={<ReentryAI canPredict={user.role === \'Administrador\' || user.role === \'Analista\'}/>}/>', s)
p.write_text(s,encoding='utf-8')
p=ROOT/'frontend/src/Tranco.tsx';s=p.read_text(encoding='utf-8')
s=s.replace('Este estudio reproduce reglas deterministas; no entrena modelos ni elige una regla óptima.', 'El sistema integra predicción de reingreso y doce reglas deterministas. Consulte el motor de IA para entrenamiento y evaluación temporal.')
s=s.replace('This study replays deterministic rules; it does not train models or select an optimal policy.', 'The system integrates reentry prediction and twelve deterministic policies. Open the AI engine for training and temporal evaluation.')
p.write_text(s,encoding='utf-8')
p=ROOT/'streamlit_app/app.py';s=p.read_text(encoding='utf-8')
if 'def reentry_engine()' not in s:
    fn='''def reentry_engine():
    en=st.selectbox('Idioma / Language',['Español','English'])=='English'
    data=api('/api/research/tranco/ai')
    report=data['report']
    st.title('Domain reentry AI engine' if en else 'Motor de IA de reingreso de dominios')
    st.caption('Tranco · CRISP-DM · '+report['selected_model'])
    st.write('Predict reentry into top 100000 within 14 days.' if en else 'Predice el reingreso al top 100 000 en 14 días.')
    cols=st.columns(3)
    for col,key in zip(cols,['average_precision','roc_auc','f1']):col.metric(key,round(report['test'][key],3))
    st.warning('Single test week; limited recall; human review required.' if en else 'Una sola semana de prueba; sensibilidad limitada; requiere revisión humana.')
    if st.session_state.user['role'] in ('Administrador','Analista'):
        with st.form('reentry_prediction'):
            previous=st.number_input('Previous rank' if en else 'Posición anterior',1,100000,99000)
            onset=st.number_input('First absence rank (200001 = unobserved)' if en else 'Posición en primera ausencia (200001 = no observado)',100001,200001,105000)
            submit=st.form_submit_button('Predict' if en else 'Predecir')
        if submit:
            result=api('/api/research/tranco/predict','POST',{'previous_rank':previous,'onset_rank':onset})
            st.metric('P(reentry / 14 d)',f"{100*result['probability_reentry_14d']:.1f}%")
            st.json(result)
    st.subheader('CRISP-DM')
    table(report['crisp_dm'])
    st.subheader('EDA')
    table(report['eda']['weeks'])
    table([dict(feature=k,**v) for k,v in report['eda']['feature_summary'].items()])
    st.subheader('Training and validation' if en else 'Entrenamiento y validación')
    table([dict(split=k,**v) for k,v in report['splits'].items()])
    table([dict(model=k,**{a:b for a,b in v.items() if a!='confusion_matrix'}) for k,v in report['validation_candidates_at_0_5'].items()])
    st.subheader('Test')
    st.json({'selected':report['test'],'baseline':report['baseline_test'],'threshold':report['threshold']})
    table(data['historical_test_examples'])
    st.download_button('Download experiment / Descargar experimento',json.dumps(report,ensure_ascii=False,indent=2),'tranco-ai-report.json','application/json')


'''
    s=s.replace('def main():',fn+'def main():')
    s=s.replace('ROUTES = {',"ROUTES = {\n    'Motor IA Tranco': ['Administrador', 'Analista', 'Gestor', 'Auditor'],")
    s=s.replace("name in ('Estudio Tranco','Evaluación de IA')", "name in ('Motor IA Tranco','Estudio Tranco')")
    s=s.replace("views = {", "views = {'Motor IA Tranco': reentry_engine, ")
    s=s.replace('Reproducción histórica de doce reglas deterministas; no hay entrenamiento ni inferencia de vulnerabilidades.', 'Doce reglas deterministas y motor predictivo de reingreso; el entrenamiento se consulta en Motor IA Tranco.')
    s=s.replace('Historical replay of twelve deterministic policies; no model training or vulnerability inference.', 'Twelve deterministic policies and a reentry prediction engine; see Motor IA Tranco for training.')
p.write_text(s,encoding='utf-8')
p=ROOT/'backend/app/chat.py';s=p.read_text(encoding='utf-8')
s=s.replace('It compares twelve deterministic policies without training models.', 'The updated system centrally trains and serves a Tranco 14-day reentry model under CRISP-DM and compares twelve deterministic policies. The selected histogram gradient boosting model was tested on 3243 episodes: ROC AUC 0.763, F1 0.212, AP 0.147. Do not claim strong recall or production validation.')
p.write_text(s,encoding='utf-8')
report=json.loads((ROOT/'datasets/tranco/ai_report.json').read_text(encoding='utf-8'))
(ROOT/'backend/constraints-ai.txt').write_text(f"scikit-learn=={report['versions']['sklearn']}\nnumpy=={report['versions']['numpy']}\npandas=={report['versions']['pandas']}\n",encoding='utf-8')
p=ROOT/'backend/Dockerfile';s=p.read_text().replace('COPY requirements.txt .','COPY requirements.txt constraints-ai.txt ./').replace('pip install --no-cache-dir -r requirements.txt','pip install --no-cache-dir -r requirements.txt -c constraints-ai.txt');p.write_text(s)
p=ROOT/'README.md';s=p.read_text(encoding='utf-8')
s=re.sub(r'## Alineación con el artículo de Tranco.*?(?=## |\Z)', '',s,count=1,flags=re.S)
s='''## Motor de IA central y artículo actualizado

La pantalla principal de React y el motor Streamlit usan el modelo entrenado de reingreso al top 100 000 de Tranco en 14 días. Incluye CRISP-DM, EDA, preparación, entrenamiento, selección en validación, prueba temporal e inferencia auditada. El análisis de doce reglas permanece como referencia empírica.

Datos reales: datasets/tranco/, diez listas verificadas (2 millones de registros), 21 194 episodios. Reproducción: `python scripts/align_tranco.py` y `python scripts/train_tranco_ai.py`. Instalar dependencias con `pip install -r backend/requirements.txt -c backend/constraints-ai.txt`.

Resultados nuevos: backend/app/data/tranco/ai_report.json y datasets/tranco/ai_report.json. El artículo actualizado describe el experimento ejecutado; la versión original permanece intacta. No se ha desplegado ni publicado esta actualización. Las notas históricas posteriores pueden describir estados anteriores del proyecto.

'''+s
p.write_text(s,encoding='utf-8')
for path in (ROOT/'datasets/README.md',ROOT/'datasets/tranco/README.md'):
    s=path.read_text(encoding='utf-8').replace('No hay etiquetas de vulnerabilidad ni entrenamiento supervisado en este estudio.', 'El motor central usa etiquetas de reingreso observadas en las listas posteriores, sin etiquetas de vulnerabilidad. episodes.csv conserva las 21 194 filas y su asignación a los conjuntos.')
    s+='\n## Experimento de IA integrado\n\nEjecutar `python scripts/train_tranco_ai.py` con las restricciones backend/constraints-ai.txt. Entrenamiento: 10 369 episodios; validación: 1 625; prueba: 3 243. Se excluyen semanas de separación y dominios repetidos entre conjuntos. Solo se usan variables disponibles en la primera ausencia. ai_report.json documenta CRISP-DM, EDA, selección, métricas y versiones; test_predictions.csv contiene la reproducción histórica de prueba. El modelo serializado confiable reside en backend/app/data/tranco/. No cargar modelos proporcionados por usuarios.\n'
    path.write_text(s,encoding='utf-8')
p=ROOT/'deployment/HANDOFF.md';s=p.read_text(encoding='utf-8').replace('Install requirements.txt.','Install requirements.txt with constraints-ai.txt.').replace('No model-training result is claimed by the article.', 'The updated article includes the executed CRISP-DM reentry experiment. Model inference is central in React and Streamlit.')
s+='\n## Central trained model\n\nInstall `pip install -r backend/requirements.txt -c backend/constraints-ai.txt`. Ship backend/app/data/tranco/reentry_model.joblib, ai_report.json and test_examples.json together. The API verifies the model hash and sklearn version before inference and fails with 503 on mismatch. Never accept user-uploaded joblib files. Endpoints: GET /api/research/tranco/ai, POST /api/research/tranco/predict (Administrator/Analyst only). All model usage is audited in the configured PostgreSQL database. The predictive model runs in the API process and does not require Ollama; Ollama remains the conversational provider. No external deployment has been performed.\n'
p.write_text(s,encoding='utf-8')
print('Central model integrated in React, Streamlit, API, Docker and documentation.')
