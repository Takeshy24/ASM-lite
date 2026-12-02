import {t} from './locale';
import { useEffect, useState } from 'react';
import { api } from './api';
export default function Automation() {
    const [runs, setRuns] = useState<any[]>([]), [alerts, setAlerts] = useState<any[]>([]), [tickets, setTickets] = useState<any[]>([]), [busy, setBusy] = useState(false), [error, setError] = useState('');
    const reload = async () => { const [r, a, t] = await Promise.all([api<any[]>('/api/automation/local/runs'), api<any[]>('/api/automation/outbox'), api<any[]>('/api/tickets')]); setRuns(r); setAlerts(a); setTickets(t); };
    useEffect(() => { reload().catch(e => setError(e.message)); }, []);
    return <><h1 className="text-3xl font-black">{t("Automatizaci\u00F3n local con n8n")}</h1><p className="muted mt-3">{t("Procesa la evidencia guardada, crea alertas internas, tickets para prioridades altas y tres reportes. Cada paso queda registrado. No requiere canales externos.")}</p><div className="my-5 flex gap-4"><button className="btn" disabled={busy} onClick={async () => { setBusy(true); setError(''); try {
        await api('/api/automation/local/run', { method: 'POST' });
    }
    catch (e) {
        setError(JSON.stringify((e as Error).message));
    }
    finally {
        await reload();
        setBusy(false);
    } }}>{busy ? t("Ejecutando workflow\u2026") : t("Ejecutar flujo local")}</button><button className="btn" onClick={() => reload()}>{t("Actualizar")}</button><a href="http://127.0.0.1:5678" target="_blank" rel="noreferrer">{t("Abrir n8n \u2197")}</a></div>{error && <p className="text-red-500">{error}</p>}
 <h2 className="my-4 text-xl font-bold">{t("Ejecuciones verificables")}</h2>{runs.map(r => <details className="panel mb-3 p-4" key={r.id} open={r === runs[0]}><summary>{r.started_at}{t("\u00B7")}{r.status}{t("\u00B7")}{r.id}</summary>{r.error && <p className="text-red-500">{r.error}</p>}<ol className="mt-4 space-y-2">{r.steps.map((s: any) => <li key={s.step}><b>{t("\u2713")}{s.step}</b><pre className="overflow-auto text-xs">{JSON.stringify(s.result, null, 2)}</pre></li>)}</ol></details>)}
 <h2 className="my-4 text-xl font-bold">{t("Bandeja de alertas locales")}</h2><div className="panel overflow-auto"><table><thead><tr><th>{t("ID")}</th><th>{t("Hallazgo")}</th><th>{t("Mensaje")}</th><th>{t("Estado")}</th><th>{t("Acci\u00F3n")}</th></tr></thead><tbody>{alerts.map(a => <tr key={a.id}><td>{a.id}</td><td>{a.finding_id}</td><td>{a.payload.category}{t("\u00B7")}{a.payload.severity}<br />{a.payload.message}</td><td>{a.status}</td><td><button disabled={a.status === 'acknowledged'} onClick={async () => { await api(`/api/automation/outbox/${a.id}/acknowledge`, { method: 'POST', body: '{}' }); await reload(); }}>{t("Reconocer")}</button></td></tr>)}</tbody></table></div>
 <h2 className="my-4 text-xl font-bold">{t("Tickets internos")}</h2><div className="panel overflow-auto"><table><thead><tr><th>{t("ID")}</th><th>{t("Hallazgo")}</th><th>{t("Referencia")}</th><th>{t("Estado")}</th></tr></thead><tbody>{tickets.map(t => <tr key={t.id}><td>{t.id}</td><td>{t.finding_id}</td><td>{t.external_id || t("Local")}</td><td><select className="input" value={t.status} onChange={async (e) => { await api(`/api/tickets/${t.id}`, { method: 'PATCH', body: JSON.stringify({ status: e.target.value }) }); await reload(); }}>{['pending', 'in_progress', 'closed'].map(s => <option key={s}>{s}</option>)}</select></td></tr>)}</tbody></table></div></>;
}
