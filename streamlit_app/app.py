"""Primary Spanish Streamlit application; never opens databases or scanner sockets."""
import json
import os
import sys
from pathlib import Path
from datetime import date
from urllib.parse import urlencode

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    from streamlit_app.client import APIError, request
except ModuleNotFoundError:
    from client import APIError, request

COLORS = {'Crítica': '#e65767', 'Alta': '#e88c63', 'Media': '#d9b85a', 'Baja': '#72a9cf'}
ROUTES = {
    'Motor IA Tranco': ['Administrador', 'Analista', 'Gestor', 'Auditor'],
    'Estudio Tranco': ['Administrador', 'Analista', 'Gestor', 'Auditor'],
    'Panorama general': ['Administrador', 'Analista', 'Gestor'],
    'Mapa de superficie': ['Administrador', 'Analista', 'Gestor'],
    'Inventario': ['Administrador', 'Analista'],
    'Hallazgos': ['Administrador', 'Analista'],
    'Comparar monitoreos': ['Administrador', 'Analista'],
    'Historial y monitoreo': ['Administrador', 'Analista'],
    'Reportes': ['Administrador', 'Analista', 'Gestor'],
    'Revisión humana': ['Administrador', 'Analista'],
    'Evaluación de IA': ['Administrador', 'Analista'],
    'Administración': ['Administrador'],
    'Auditoría': ['Administrador', 'Auditor'],
}


def api(path, method='GET', payload=None, binary=False):
    return request(path, st.session_state.get('token'), method, payload, binary)


def table(rows):
    if not rows:
        st.info('No hay registros para esta selección.')
    else:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width='stretch')


def heading(title, description):
    st.caption('ASM LITE  /  MONITOREO AUTORIZADO')
    st.title(title)
    st.caption(description)


def dashboard():
    heading('Panorama general', 'Inventario, prioridad y evolución calculados desde los registros persistidos.')
    data = api('/api/asm/dashboard')
    cols = st.columns(4)
    for c, title, key in zip(cols, ['Activos', 'Hallazgos abiertos', 'Certificados por vencer', 'Revisión humana'],
                             ['assets_total', 'findings_open', 'certificates_expiring', 'review_queue']):
        c.metric(title, data[key])
    c1, c2 = st.columns([1, 1.4])
    severity = pd.DataFrame([{'Severidad': k, 'Hallazgos': v} for k, v in data['severity'].items()])
    c1.plotly_chart(px.bar(severity, x='Severidad', y='Hallazgos', color='Severidad', color_discrete_map=COLORS, title='Prioridad de hallazgos'), width='stretch')
    if data['trend']:
        c2.plotly_chart(px.line(pd.DataFrame(data['trend']), x='week', y=['assets', 'findings'], markers=True,
                               labels={'value': 'Cantidad', 'week': 'Ejecución', 'variable': 'Serie'}, title='Evolución por ejecución'), width='stretch')
    else:
        c2.info('Las tendencias aparecerán después del primer monitoreo.')
    st.caption('Último monitoreo: ' + str(data.get('last_scan') or 'Sin ejecuciones'))
    with st.expander('Fuente y límites de medición'):
        st.json(data['measurement'])
    with st.expander('Estado de servicios'):
        st.json(api('/api/system/status'))


def surface():
    heading('Mapa de superficie externa', 'Relación entre dominio, activo y servicio. Un activo observado no implica una vulnerabilidad.')
    if st.session_state.user['role'] == 'Gestor':
        data = api('/api/asm/dashboard')['surface_by_domain']
        if data:
            st.plotly_chart(px.treemap(pd.DataFrame(data), path=['domain'], values='assets', title='Activos por dominio autorizado'), width='stretch')
        else:
            st.info('Sin activos registrados.')
        return
    rows = api('/api/asm/assets')
    if not rows:
        st.info('El mapa se completará con observaciones autorizadas o una demostración identificada.')
        return
    for r in rows:
        r['service'] = f"{r['protocol'].upper()} :{r['port']}"
        r['change'] = r.get('diff_state', 'persistent')
        r['count'] = 1
    st.plotly_chart(px.sunburst(pd.DataFrame(rows), path=['root_domain', 'fqdn', 'service'], values='count',
                               color='change', color_discrete_map={'new': '#35c2b7', 'changed': '#e5ba66', 'removed': '#748291', 'persistent': '#537a9c'}), width='stretch')
    st.caption('Nuevo: turquesa · Modificado: ámbar · Removido: gris · Persistente: azul. Las IP rotativas no definen identidad.')


def inventory():
    heading('Inventario de activos', 'Identidad estable por FQDN y puerto con procedencia y fechas de observación.')
    rows = api('/api/asm/assets')
    c1, c2, c3 = st.columns(3)
    domain = c1.selectbox('Dominio', ['Todos'] + sorted({r['root_domain'] for r in rows}))
    technology = c2.text_input('Tecnología contiene')
    state = c3.selectbox('Estado', ['Todos', 'active', 'removed'])
    c1, c2, c3 = st.columns(3)
    port = c1.number_input('Puerto (0 = todos)', min_value=0, max_value=65535, value=0)
    from_date = c2.date_input('Observado desde', value=None)
    until = c3.date_input('Observado hasta', value=None)
    filtered = [r for r in rows if (domain == 'Todos' or r['root_domain'] == domain)
                and (state == 'Todos' or r['status'] == state)
                and (not port or r['port'] == port)
                and technology.lower() in ' '.join(r.get('technologies', [])).lower()
                and (not from_date or str(r.get('last_seen', ''))[:10] >= from_date.isoformat())
                and (not until or str(r.get('last_seen', ''))[:10] <= until.isoformat())]
    table(filtered)
    if filtered:
        selected = st.selectbox('Consultar detalle del activo', filtered, format_func=lambda r: f"{r['fqdn']}:{r['port']}")
        with st.expander('Ficha del activo y hallazgos asociados'):
            st.json(api('/api/asm/assets/' + str(selected['id'])))


def findings(review=False):
    heading('Centro de revisión humana' if review else 'Gestión de hallazgos', 'La evidencia y el contexto determinan la decisión. La confianza del LLM no es una probabilidad calibrada.')
    if review:
        rows = api('/api/asm/review-queue')
    else:
        c1, c2, c3 = st.columns(3)
        severity = c1.selectbox('Severidad', ['Todas', 'Crítica', 'Alta', 'Media', 'Baja'])
        status = c2.selectbox('Estado', ['Todos', 'nuevo', 'abierto', 'en_remediacion', 'resuelto', 'falso_positivo', 'aceptado'])
        category = c3.text_input('Categoría exacta')
        query = {k: v for k, v in [('severity', severity if severity != 'Todas' else ''), ('status', status if status != 'Todos' else ''), ('category', category)] if v}
        rows = api('/api/asm/findings?' + urlencode(query))
    table([{k: r.get(k) for k in ('id', 'category', 'severity', 'status', 'confidence', 'diff_state')} for r in rows])
    if not rows:
        return
    selected = st.selectbox('Hallazgo', rows, format_func=lambda r: f"#{r['id']} · {r['category']} · {r['severity']}")
    detail = api('/api/asm/findings/' + str(selected['id']))
    c1, c2 = st.columns([1, 1.3])
    with c1:
        st.subheader('Evidencia registrada')
        st.json(detail.get('evidence', {}))
    with c2:
        st.subheader('Interpretación y acción')
        st.write(detail.get('explanation', detail.get('llm_explanation', 'Sin evaluación')))
        st.write(detail.get('recommendation', ''))
        st.caption('Confianza declarada: ' + str(detail.get('confidence', 0)))
        if st.button('Evaluar evidencia con Ollama'):
            with st.spinner('Solicitando evaluación local…'):
                st.json(api(f"/api/asm/findings/{selected['id']}/evaluate", 'POST'))
    assignees = api('/api/asm/assignees')
    with st.form('review_finding'):
        state = st.selectbox('Nuevo estado', ['nuevo', 'abierto', 'en_remediacion', 'resuelto', 'falso_positivo', 'aceptado'], index=['nuevo', 'abierto', 'en_remediacion', 'resuelto', 'falso_positivo', 'aceptado'].index(detail['status']))
        assignee = st.selectbox('Asignar responsable', [None] + assignees, format_func=lambda u: 'Conservar asignación' if u is None else u['full_name'])
        comment = st.text_area('Comentario o justificación')
        if st.form_submit_button('Guardar revisión'):
            payload = {'status': state, 'comment': comment or None}
            if assignee:
                payload['assignee_id'] = assignee['id']
            api(f"/api/asm/findings/{selected['id']}", 'PATCH', payload)
            st.success('Revisión registrada en la bitácora.')
    with st.expander('Comentarios e historial'):
        table(api(f"/api/asm/findings/{selected['id']}/comments"))
        table(detail.get('history', []))


def compare():
    heading('Comparación de monitoreos', 'Compare dos instantáneas del mismo alcance. Un fallo de observación no confirma una remoción.')
    rows = api('/api/asm/scans')
    if len(rows) < 2:
        st.info('Se necesitan dos ejecuciones registradas del mismo alcance.')
        return
    label = lambda r: f"#{r['id']} · {r['started_at']} · {r['status']}"
    c1, c2 = st.columns(2)
    first = c1.selectbox('Ejecución inicial', rows, index=len(rows)-1, format_func=label)
    last = c2.selectbox('Ejecución final', rows, format_func=label)
    if st.button('Comparar instantáneas'):
        data = api(f"/api/asm/compare?before={first['id']}&after={last['id']}")
        if not data['complete']:
            st.warning('El ciclo final fue parcial: los ausentes solo se marcan como no observados.')
        for title, key in [('Nuevos', 'new'), ('Modificados', 'changed'), ('Removidos o no observados', 'removed_or_unobserved')]:
            st.subheader(title)
            table(data[key])


def scans():
    heading('Historial y monitoreo', 'Demostración explícita sin red o ejecución condicionada a alcance y ventana aprobados.')
    tab1, tab2 = st.tabs(['Monitorear', 'Historial'])
    with tab1:
        with st.form('monitor'):
            mode = st.selectbox('Modo', ['Demostración simulada sin red', 'Laboratorio autorizado'])
            domain = st.text_input('Dominio autorizado', 'demo.asm.test')
            cycle = st.selectbox('Ciclo de demostración', [1, 2])
            justification = st.text_area('Justificación', 'Comprobación funcional en laboratorio controlado.')
            confirmation = st.checkbox('Confirmo el modo y el alcance indicados')
            if st.form_submit_button('Ejecutar monitoreo', disabled=not confirmation):
                demo = mode.startswith('Demostración')
                with st.spinner('Procesando el ciclo. No cierre esta sesión…'):
                    result = api('/api/monitor/run', 'POST', {'mode': 'demo' if demo else 'authorized', 'domain': domain,
                                 'demo_cycle': cycle, 'justification': justification, 'confirmation': 'DEMO-SIN-RED' if demo else 'AUTORIZO-SCAN'})
                    st.success('Monitoreo finalizado: ' + result['status'])
                    st.json(result)
        st.caption('La demo crea únicamente activos *.demo.asm.test identificados como SIMULADOS. No realiza CT, DNS, sondeos ni inferencia LLM.')
        if st.session_state.user['role'] == 'Administrador':
            with st.expander('Automatización n8n con evidencia existente'):
                if st.button('Ejecutar workflow local de n8n'):
                    with st.spinner('Esperando la ejecución de n8n…'):
                        st.json(api('/api/automation/local/run', 'POST'))
                table(api('/api/automation/local/runs'))
    with tab2:
        table(api('/api/asm/scans'))
        with st.expander('Trazabilidad de ciclos y fallos'):
            st.json(api('/api/monitor/runs'))


def reports():
    heading('Centro de reportes', 'Documentos ejecutivos, operativos y técnicos generados por la API.')
    rows = api('/api/asm/scans')
    selected = st.selectbox('Fuente', [None] + rows, format_func=lambda r: 'Estado actual del sistema' if r is None else f"Ejecución #{r['id']} · {r['started_at']}")
    kind = st.selectbox('Formato', ['pdf', 'xlsx', 'docx'])
    if st.button('Preparar descarga'):
        path = f"/api/asm/reports/{selected['id']}?format={kind}" if selected else '/api/asm/reports/' + kind
        content = api(path, binary=True)
        st.download_button('Descargar informe', content, file_name='asm-lite.' + kind,
                           mime={'pdf': 'application/pdf', 'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}[kind], on_click='ignore')


def ai_evaluation():
    heading('Evaluación de inteligencia artificial', 'El LLM interpreta evidencia; el clasificador supervisado es un complemento opcional.')
    st.info('Las puntuaciones de referencia sintética describen el banco de prueba, no la eficacia sobre vulnerabilidades reales.')
    experiments = api('/api/ai/experiments')
    if experiments:
        table([{k: r.get(k) for k in ('id', 'created_at', 'model', 'prompt_version', 'cases', 'macro_f1', 'citation_valid_rate', 'review_rate')} for r in experiments])
        selected = st.selectbox('Informe experimental', experiments, format_func=lambda r: r['id'])
        st.json(selected)
        st.download_button('Descargar experimento', json.dumps(selected, ensure_ascii=False, indent=2), 'experimento-ia.json', 'application/json', on_click='ignore')
    else:
        st.info('No existen experimentos importados. El protocolo reproducible se ejecuta con scripts/evaluate-llm.py.')
    with st.expander('Clasificador complementario con CRISP-DM'):
        overview = api('/api/ml/overview')
        st.write('Solo entrenar con un corpus suficiente, etiquetas independientes y grupos de activos que permitan separar entrenamiento, validación y prueba.')
        table([{k: r.get(k) for k in ('id', 'created_at', 'objective', 'algorithm', 'task', 'eligible')} for r in overview['runs']])
        if st.session_state.user['role'] == 'Administrador':
            if st.button('Preparar dataset de hallazgos revisados'):
                result = api('/api/ml/datasets/findings', 'POST')
                st.json(result['eda'])
            if overview['datasets']:
                data = st.selectbox('Dataset revisado', [d for d in overview['datasets'] if d['source'] == 'reviewed_findings'], format_func=lambda d: d['name'] + ' · ' + str(d['row_count']) + ' filas')
                if data:
                    detail = api('/api/ml/datasets/' + data['id'])
                    st.json(detail['eda'])
                    features = st.multiselect('Entradas verificadas', [c['name'] for c in detail['eda']['columns'] if c['name'] not in ('severity', 'asset_group') and c['missing'] < detail['row_count']])
                    objective = st.text_input('Objetivo del clasificador', 'Apoyar la priorización de hallazgos revisados por analistas.')
                    if st.button('Entrenar con partición 70/15/15'):
                        with st.spinner('Entrenando solo con el corpus seleccionado…'):
                            st.json(api('/api/ml/train', 'POST', {'dataset_id': data['id'], 'objective': objective, 'features': features, 'target': 'severity', 'task': 'classification', 'test_size': .15, 'validation_size': .15}))


def admin():
    heading('Administración', 'Usuarios, alcance y parámetros operativos con autorización aplicada por FastAPI.')
    t1, t2, t3 = st.tabs(['Dominios autorizados', 'Usuarios y roles', 'Alertas y tickets'])
    with t1:
        rows = api('/api/asm/scope')
        table(rows)
        selected = st.selectbox('Registro', [None] + rows, format_func=lambda d: 'Nuevo dominio' if d is None else d['domain'])
        current = selected or {}
        with st.form('scope'):
            domain = st.text_input('Dominio raíz', current.get('domain', ''))
            owner = st.text_input('Propietario', current.get('owner', ''))
            ref = st.text_input('Referencia de autorización escrita', current.get('authorization_ref', ''))
            expiry = st.text_input('Vencimiento ISO 8601 con zona horaria', current.get('authorization_expires_at') or '')
            ports = st.multiselect('Puertos aprobados', [80, 443, 8080, 8443], default=current.get('approved_ports', [443]))
            coordinated = st.checkbox('Coordinación con IDS documentada', current.get('ids_coordinated', False))
            window = st.text_input('Descripción de la ventana acordada', current.get('scan_window') or '')
            source = st.text_input('IP fija de origen', current.get('source_ip') or '')
            enabled = st.checkbox('Habilitar alcance', current.get('enabled', False))
            if st.form_submit_button('Guardar alcance'):
                body = {'domain': domain, 'owner': owner, 'authorization_ref': ref, 'authorization_expires_at': expiry or None,
                        'approved_ports': ports, 'ids_coordinated': coordinated, 'scan_window': window or None, 'source_ip': source or None, 'enabled': enabled}
                api('/api/asm/scope' + ('/' + str(selected['id']) if selected else ''), 'PUT' if selected else 'POST', body)
                st.success('Alcance guardado. Los controles adicionales del scanner siguen siendo obligatorios.')
    with t2:
        users = api('/api/users')
        table(users)
        with st.form('create_user'):
            username = st.text_input('Nombre de usuario')
            fullname = st.text_input('Nombre completo')
            password = st.text_input('Contraseña inicial (mínimo 12 caracteres)', type='password')
            role = st.selectbox('Rol inicial', ['Analista', 'Gestor', 'Auditor', 'Administrador'])
            if st.form_submit_button('Crear usuario'):
                api('/api/users', 'POST', {'username': username, 'full_name': fullname, 'password': password, 'role': role})
                st.success('Usuario creado.')
        if users:
            selected = st.selectbox('Usuario que desea editar', users, format_func=lambda u: u['username'])
            with st.form('edit_user'):
                role = st.selectbox('Rol', ['Administrador', 'Analista', 'Gestor', 'Auditor'], index=['Administrador', 'Analista', 'Gestor', 'Auditor'].index(selected['role']))
                active = st.checkbox('Cuenta activa', selected['active'])
                if st.form_submit_button('Actualizar cuenta'):
                    api('/api/users/' + str(selected['id']), 'PATCH', {'role': role, 'active': active})
                    st.success('Cuenta actualizada.')
    with t3:
        settings = api('/api/automation/settings')
        with st.form('alerts'):
            enabled = st.checkbox('Preparar alertas internas', settings['enabled'])
            tickets = st.checkbox('Preparar tickets', settings['create_tickets'])
            if st.form_submit_button('Guardar política'):
                api('/api/automation/settings', 'PUT', {'enabled': enabled, 'channels': ['outbox'], 'create_tickets': tickets, 'ticket_provider': 'manual'})
                st.success('Política guardada.')
        st.caption('Los canales externos requieren configuración y autorización específicas; una alerta en outbox no demuestra entrega.')
        outbox=api('/api/automation/outbox')
        table(outbox)
        if outbox:
            notification=st.selectbox('Alerta a reconocer',outbox,format_func=lambda r:f"#{r['id']} · {r['status']}")
            if st.button('Reconocer alerta interna'):
                api(f"/api/automation/outbox/{notification['id']}/acknowledge",'POST',{'note':'Reconocida desde Streamlit'})
                st.success('Reconocimiento registrado.')
        tickets_rows=api('/api/tickets')
        table(tickets_rows)
        if tickets_rows:
            ticket=st.selectbox('Ticket local',tickets_rows,format_func=lambda r:f"#{r['id']} · {r['status']}")
            ticket_state=st.selectbox('Estado del ticket',['pending','in_progress','closed'])
            if st.button('Actualizar ticket local'):
                api('/api/tickets/'+str(ticket['id']),'PATCH',{'status':ticket_state})
                st.success('Ticket actualizado.')


def audit():
    heading('Bitácora de auditoría', 'Consulta de operaciones. La API no ofrece modificación ni eliminación de registros.')
    c1, c2 = st.columns(2)
    action = c1.text_input('Acción exacta')
    module = c2.text_input('Módulo exacto')
    table(api('/api/audit?' + urlencode({'limit': 200, **({'action': action} if action else {}), **({'module': module} if module else {})})))
    if st.button('Preparar exportación de bitácora'):
        content = api('/api/audit/export', binary=True)
        st.download_button('Descargar CSV de auditoría', content, 'audit.csv', 'text/csv', on_click='ignore')


def tranco_study():
    en = st.selectbox('Idioma / Language', ['Español', 'English']) == 'English'
    data = api('/api/research/tranco')
    st.title('Tranco · Article' if en else 'Tranco · Artículo')
    st.caption('2025-09-29 — 2025-12-01 · 10 lists · 2,000,000 records')
    st.info('Twelve deterministic policies and a reentry prediction engine; see Motor IA Tranco for training.' if en else 'Doce reglas deterministas y motor predictivo de reingreso; el entrenamiento se consulta en Motor IA Tranco.')
    cols = st.columns(3)
    for col, label, value in zip(cols, ['Exit episodes' if en else 'Episodios de salida', 'Reentries / 14 d' if en else 'Reingresos / 14 d', 'Sustained absences' if en else 'Ausencias sostenidas'], [data['episodes'],data['return_14d'],data['sustained']]):
        col.metric(label,value)
    table(data['policies'])
    st.subheader('Weekly sensitivity' if en else 'Sensibilidad semanal')
    table(data['weeks'])
    st.subheader('Cutoff sensitivity' if en else 'Sensibilidad al corte')
    table(data['cutoffs'])
    st.subheader('Sources / SHA-256' if en else 'Fuentes / SHA-256')
    table(data['sources'])
    st.download_button('JSON', json.dumps(data, ensure_ascii=False, indent=2), 'tranco-study.json', 'application/json')


def reentry_engine():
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


def main():
    st.set_page_config(page_title='ASM Lite | Superficie externa', page_icon='◈', layout='wide', initial_sidebar_state='expanded')
    st.markdown('<style>.block-container{padding-top:2rem;max-width:1550px} [data-testid="stMetric"]{border:1px solid #52647855;border-radius:12px;padding:18px} h1{letter-spacing:-.035em} [data-testid="stSidebar"]{border-right:1px solid #52647855}</style>', unsafe_allow_html=True)
    if not st.session_state.get('token'):
        _, center, _ = st.columns([1, 1.2, 1])
        with center:
            st.caption('MONITOREO DE SUPERFICIE EXTERNA')
            st.title('ASM Lite')
            st.write('Evidencia autorizada, seguimiento e inteligencia artificial local.')
            with st.form('login'):
                username = st.text_input('Usuario')
                password = st.text_input('Contraseña', type='password')
                if st.form_submit_button('Ingresar', type='primary'):
                    try:
                        response = request('/api/auth/login', method='POST', payload={'username': username, 'password': password})
                        st.session_state['token'] = response['access_token']
                        st.rerun()
                    except APIError as exc:
                        st.error(str(exc))
            st.caption('La aplicación inicia sin datos simulados. El modo de demostración se ejecuta mediante una acción explícita.')
        return
    try:
        st.session_state['user'] = api('/api/auth/me')
        user = st.session_state.user
        with st.sidebar:
            st.title('◈ ASM Lite')
            st.caption('Superficie externa / evidencia local')
            pages = [name for name, roles in ROUTES.items() if user['role'] in roles and (os.getenv('ASM_ENGINE_ONLY','false').lower()!='true' or name in ('Motor IA Tranco','Estudio Tranco'))]
            if not pages:
                st.error('El motor requiere rol Administrador o Analista.');st.stop()
            page = st.radio('Navegación', pages)
            st.divider()
            st.write(user['full_name'])
            st.caption(user['role'])
            if st.button('Cerrar sesión'):
                try:
                    api('/api/auth/logout', 'POST')
                finally:
                    st.session_state.clear()
                st.rerun()
        views = {'Motor IA Tranco': reentry_engine, 'Estudio Tranco': tranco_study, 'Panorama general': dashboard, 'Mapa de superficie': surface, 'Inventario': inventory,
                 'Hallazgos': findings, 'Comparar monitoreos': compare, 'Historial y monitoreo': scans,
                 'Reportes': reports, 'Revisión humana': lambda: findings(True), 'Administración': admin,
                 'Evaluación de IA': ai_evaluation, 'Auditoría': audit}
        views[page]()
    except APIError as exc:
        if exc.status == 401:
            st.session_state.clear()
            st.warning('La sesión expiró. Vuelva a ingresar.')
            if st.button('Volver al acceso'):
                st.rerun()
        else:
            st.error(str(exc))


if __name__ == '__main__':
    main()
