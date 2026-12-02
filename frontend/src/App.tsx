import ReentryAI from './ReentryAI';
import Tranco from './Tranco';
import Chat from './Chat';
import { t, language, setLanguage } from './locale';
import Automation from './Automation';
import { useEffect, useState, type ReactNode } from 'react';
import { NavLink, Navigate, Route, Routes, useNavigate } from 'react-router-dom';
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, ResponsiveContainer, Tooltip, Treemap, XAxis, YAxis } from 'recharts';
import { api, download, login } from './api';
type IconProps = {
    size?: number;
    className?: string;
};
const makeIcon = (glyph: string) => ({ size = 18, className }: IconProps) => <span aria-hidden className={className} style={{ fontSize: size }}>{glyph}</span>;
const Activity = makeIcon('◉'), AlertTriangle = makeIcon('△'), BarChart3 = makeIcon('▥'), Box = makeIcon('□'), Download = makeIcon('↓'), FileClock = makeIcon('◷'), LogOut = makeIcon('↪'), Moon = makeIcon('◐'), Search = makeIcon('⌕'), Settings = makeIcon('⚙'), Shield = makeIcon('◇'), Sun = makeIcon('○');
type User = {
    username: string;
    full_name: string;
    role: 'Administrador' | 'Analista' | 'Gestor' | 'Auditor';
};
type Dash = {
    authorized_domains: number;
    assets_total: number;
    assets_new: number;
    assets_changed: number;
    assets_removed: number;
    certificates_expiring: number;
    findings_open: number;
    findings_remediation: number;
    findings_resolved: number;
    review_queue: number;
    severity: Record<string, number>;
    surface_by_domain: {
        domain: string;
        assets: number;
        new: number;
        changed: number;
    }[];
    trend: {
        week: string;
        findings: number;
        assets: number;
        new: number;
        resolved: number;
    }[];
    measurement: {
        source: string;
        updated_at: string;
        scope: string;
        limitations: string;
    };
};
type Asset = {
    id: number;
    fqdn: string;
    root_domain: string;
    ip_address?: string;
    port: number;
    protocol: string;
    technologies: string[];
    status: string;
    diff_state: string;
};
type Finding = {
    id: number;
    category: string;
    severity: string;
    status: string;
    diff_state: string;
    confidence: number;
    recommendation: string;
    asset_id: number;
    assignee?: {
        full_name: string;
    };
    comment_count: number;
};
const severityColor: Record<string, string> = { Crítica: '#b42318', Alta: '#e32d24', Media: '#f79009', Baja: '#1570ef' };
const navItems = [
    { to: '/tranco', label: language() === 'en' ? 'Tranco · Article' : 'Tranco · Artículo', icon: BarChart3, roles: ['Administrador', 'Analista', 'Gestor', 'Auditor'] },
    { to: '/operations', label: t("Resumen"), icon: BarChart3, roles: ['Administrador', 'Analista', 'Gestor'] },
    { to: '/chat', label: t("Asistente"), icon: Activity, roles: ['Administrador', 'Analista', 'Gestor', 'Auditor'] },
    { to: '/assets', label: t("Activos"), icon: Box, roles: ['Administrador', 'Analista'] },
    { to: '/findings', label: t("Hallazgos"), icon: AlertTriangle, roles: ['Administrador', 'Analista'] },
    { to: '/scans', label: t("Ejecuciones"), icon: Activity, roles: ['Administrador', 'Analista'] },
    { to: '/', label: language() === 'en' ? 'AI engine' : 'Motor de IA', icon: Activity, roles: ['Administrador', 'Analista', 'Gestor', 'Auditor'] },
    { to: '/reports', label: t("Reportes"), icon: Download, roles: ['Administrador', 'Analista', 'Gestor'] },
    { to: '/automation', label: t("Automatizaci\u00F3n local"), icon: Activity, roles: ['Administrador'] },
    { to: '/audit', label: t("Bit\u00E1cora"), icon: FileClock, roles: ['Administrador', 'Auditor'] },
    { to: '/settings', label: t("Configuraci\u00F3n"), icon: Settings, roles: ['Administrador'] }
];
function Login({ done }: {
    done: (u: User) => void;
}) { const [error, setError] = useState(''); const [busy, setBusy] = useState(false); return <main className="grid min-h-screen place-items-center bg-slate-50 dark:bg-navy-950 p-5"><select aria-label="Language / Idioma" className="input absolute right-5 top-5 max-w-28" value={language()} onChange={e => setLanguage(e.target.value)}><option value="es">{t("Espa\u00F1ol")}</option><option value="en">{t("English")}</option></select><form className="w-full max-w-md rounded-2xl border border-slate-700 bg-white dark:bg-navy-900 p-8 shadow-2xl" onSubmit={async (e) => { e.preventDefault(); setBusy(true); setError(''); const form = new FormData(e.currentTarget); try {
    await login(String(form.get('username')), String(form.get('password')));
    done(await api<User>('/api/auth/me'));
}
catch (x) {
    setError((x as Error).message);
}
finally {
    setBusy(false);
} }}><div className="mb-7 grid h-12 w-12 place-items-center rounded-xl bg-cyan-500 text-navy-950"><Shield /></div><p className="text-xs font-bold tracking-[.24em] text-cyan-500">{t("EXTERNAL ATTACK SURFACE")}</p><h1 className="mt-2 text-3xl font-black text-slate-900 dark:text-white">{t("ASM Lite")}</h1><p className="mt-2 text-sm text-slate-400">{t("Consola local para evidencia autorizada y trazable.")}</p><label className="mt-7 block text-sm text-slate-700 dark:text-slate-300">{t("Usuario")}<input className="input mt-2" name="username" defaultValue="admin" required/></label><label className="mt-4 block text-sm text-slate-700 dark:text-slate-300">{t("Contrase\u00F1a")}<input className="input mt-2" name="password" type="password" required/></label>{error && <p className="mt-4 text-sm text-red-400">{error}</p>}<button className="btn mt-6 w-full" disabled={busy}>{busy ? t('Validando...') : t("Ingresar")}</button><p className="mt-5 text-center text-xs text-slate-500">{t("Escaneo externo deshabilitado por defecto")}</p></form></main>; }
function Layout({ user, setUser }: {
    user: User;
    setUser: (u: null) => void;
}) { const [dark, setDark] = useState(localStorage.getItem('asm_theme') !== 'light'); const navigate = useNavigate(); useEffect(() => { document.documentElement.classList.toggle('dark', dark); localStorage.setItem('asm_theme', dark ? 'dark' : 'light'); }, [dark]); return <div className="min-h-screen lg:grid lg:grid-cols-[255px_1fr]"><aside className="border-r border-slate-800 bg-navy-950 p-5 text-white lg:min-h-screen"><div className="flex items-center gap-3 px-2 py-4"><span className="grid h-10 w-10 place-items-center rounded-lg bg-cyan-500 text-navy-950"><Shield size={22}/></span><div><b>{t("ASM Lite")}</b><p className="text-xs text-slate-500">{t("Attack Surface")}</p></div></div><nav className="mt-6 grid gap-1">{navItems.filter(x => x.roles.includes(user.role)).map(({ to, label, icon: Icon }) => <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm ${isActive ? 'bg-cyan-500/15 font-bold text-cyan-400' : 'text-slate-400 hover:bg-white/5 hover:text-white'}`}><Icon size={18}/>{label}</NavLink>)}</nav><div className="mt-8 border-t border-slate-800 pt-5"><p className="px-3 text-sm font-bold">{user.full_name}</p><p className="px-3 text-xs text-slate-500">{user.role}</p><button className="mt-3 flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-slate-400 hover:bg-white/5" onClick={() => { void api('/api/auth/logout', { method: 'POST' }).finally(() => { localStorage.removeItem('asm_token'); setUser(null); navigate('/'); }); }}><LogOut size={17}/>{t("Cerrar sesi\u00F3n")}</button></div></aside><section><header className="flex h-16 items-center justify-between border-b border-slate-200 bg-white px-5 dark:border-slate-800 dark:bg-navy-900"><div className="hidden items-center gap-2 text-sm text-slate-400 md:flex"><Search size={17}/>{t("Datos persistidos y alcance autorizado")}</div><div className="flex items-center gap-3"><select aria-label="Language / Idioma" className="input max-w-28" value={language()} onChange={e => setLanguage(e.target.value)}><option value="es">{t("Espa\u00F1ol")}</option><option value="en">{t("English")}</option></select><span className="badge bg-amber-100 text-amber-800 dark:bg-amber-400/10 dark:text-amber-300">{t("LABORATORIO")}</span><button aria-label={t("Cambiar tema")} onClick={() => setDark(!dark)}>{dark ? <Sun size={19}/> : <Moon size={19}/>}</button></div></header><main className="p-5 lg:p-8"><Routes><Route path="/tranco" element={<Tranco />}/><Route path="/chat" element={<Chat />}/><Route path="/" element={<ReentryAI canPredict={user.role === 'Administrador' || user.role === 'Analista'}/>}/><Route path="/operations" element={<Dashboard />}/><Route path="/assets" element={<Assets />}/><Route path="/findings" element={<Findings />}/><Route path="/scans" element={<Scans />}/><Route path="/reports" element={<Reports />}/><Route path="/ai" element={<ReentryAI canPredict={user.role === 'Administrador' || user.role === 'Analista'}/>}/><Route path="/automation" element={<Automation />}/><Route path="/audit" element={<Audit />}/><Route path="/settings" element={<Scope />}/><Route path="*" element={<Navigate to="/"/>}/></Routes></main></section></div>; }
function Head({ eyebrow, title, desc }: {
    eyebrow: string;
    title: string;
    desc: string;
}) { return <div className="mb-7"><p className="text-xs font-bold tracking-[.18em] text-cyan-500">{eyebrow}</p><h1 className="mt-1 text-3xl font-black text-navy-900 dark:text-white">{title}</h1><p className="muted mt-2">{desc}</p></div>; }
function Loading() { return <div className="panel grid min-h-48 place-items-center"><span className="animate-pulse text-cyan-500">{t("Cargando datos persistidos...")}</span></div>; }
function Chart({ title, note, children }: {
    title: string;
    note: string;
    children: ReactNode;
}) { return <div className="panel p-5"><h2 className="font-bold">{title}</h2><div className="mt-4">{children}</div><p className="mt-3 border-t border-slate-200 pt-3 text-xs leading-5 text-slate-500 dark:border-slate-700">{note}</p></div>; }
function Dashboard() { const [data, setData] = useState<Dash>(); const [error, setError] = useState(''); useEffect(() => { api<Dash>('/api/asm/dashboard').then(setData).catch(e => setError(e.message)); }, []); if (!data)
    return error ? <p className="text-red-500">{error}</p> : <Loading />; const cards = [[t("Activos"), data.assets_total, `${data.assets_new} ${t('nuevos')}`], [t("Hallazgos abiertos"), data.findings_open, `${data.findings_remediation} ${t('en remediación')}`], ['Certificados <30 días', data.certificates_expiring, t("Seg\u00FAn fecha observada")], [t("Cola humana"), data.review_queue, t("Confianza bajo umbral")]]; const severity = Object.entries(data.severity).map(([name, value]) => ({ name, value })); return <><Head eyebrow={t("PANORAMA OPERATIVO")} title={t("Superficie externa")} desc={t("Indicadores calculados exclusivamente desde la base de datos del sistema.")}/><div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{cards.map(([label, value, note]) => <div className="panel p-5" key={String(label)}><p className="text-xs font-bold uppercase tracking-wider text-slate-500">{label}</p><p className="mt-2 text-3xl font-black">{value}</p><p className="muted mt-2">{note}</p></div>)}</div><div className="mt-5 grid gap-5 xl:grid-cols-2"><Chart title={t("Hallazgos por severidad")} note={t("Mide hallazgos no resueltos por nivel. Fuente: findings; el color expresa prioridad, no probabilidad.")}><ResponsiveContainer width="100%" height={260}><BarChart data={severity}><CartesianGrid strokeDasharray="3 3" opacity={.2}/><XAxis dataKey="name"/><YAxis allowDecimals={false}/><Tooltip /><Bar dataKey="value" name="Hallazgos">{severity.map(x => <Cell key={x.name} fill={severityColor[x.name] || '#64748b'}/>)}</Bar></BarChart></ResponsiveContainer></Chart><Chart title={t("Tendencia por ejecuci\u00F3n")} note={t("Compara activos y hallazgos registrados en cada ciclo completo; no implica causalidad ni cobertura de Internet.")}><ResponsiveContainer width="100%" height={260}><LineChart data={data.trend}><CartesianGrid strokeDasharray="3 3" opacity={.2}/><XAxis dataKey="week"/><YAxis allowDecimals={false}/><Tooltip /><Legend /><Line type="monotone" dataKey="assets" stroke="#13b8a6" name="Activos"/><Line type="monotone" dataKey="findings" stroke="#7f56d9" name="Hallazgos"/></LineChart></ResponsiveContainer></Chart><Chart title={t("Mapa de superficie por dominio")} note={t("Treemap agrupado por dominio ra\u00EDz. El tama\u00F1o representa activos observados, no nivel de riesgo.")}><ResponsiveContainer width="100%" height={260}><Treemap data={data.surface_by_domain.map(x => ({ name: x.domain, size: x.assets }))} dataKey="size" stroke="#fff" fill="#123b5d"/></ResponsiveContainer></Chart><div className="panel p-5"><h2 className="font-bold">{t("Trazabilidad de medici\u00F3n")}</h2><dl className="mt-4 grid gap-3 text-sm"><div><dt className="font-bold">{t("Fuente")}</dt><dd className="muted">{data.measurement.source}</dd></div><div><dt className="font-bold">{t("Alcance")}</dt><dd className="muted">{data.measurement.scope}</dd></div><div><dt className="font-bold">{t("Actualizaci\u00F3n")}</dt><dd className="muted">{new Date(data.measurement.updated_at).toLocaleString(language()==='en'?'en-US':'es-PE')}</dd></div><div><dt className="font-bold">{t("Limitaci\u00F3n")}</dt><dd className="muted">{data.measurement.limitations}</dd></div></dl></div></div></>; }
function Assets() { const [rows, setRows] = useState<Asset[]>(); useEffect(() => { api<Asset[]>('/api/asm/assets').then(setRows); }, []); return <><Head eyebrow="INVENTARIO" title={t("Activos externos")} desc={t("Identidad estable por FQDN y puerto; los cambios de IP no crean activos nuevos.")}/>{!rows ? <Loading /> : <DataTable heads={['Activo', 'Dominio', 'IP', 'Servicio', 'Tecnologías', 'Estado', 'Cambio']} rows={rows.map(a => [a.fqdn, a.root_domain, a.ip_address || 'No observado', `${a.protocol.toUpperCase()} :${a.port}`, (a.technologies || []).join(', ') || 'Sin identificar', a.status, a.diff_state])}/>}</>; }
function Findings() { const [rows, setRows] = useState<Finding[]>(); const reload = () => api<Finding[]>('/api/asm/findings').then(setRows); useEffect(() => { void reload(); }, []); return <><Head eyebrow={t("GESTI\u00D3N DE RIESGO")} title={t("Hallazgos")} desc={t("Evidencia medida, regla determinista, explicaci\u00F3n local y revisi\u00F3n humana.")}/>{!rows ? <Loading /> : <div className="panel overflow-auto"><table><thead><tr>{[t("Severidad"), t("Categor\u00EDa"), t("Estado"), t("Diff"), t("Confianza"), t("Responsable"), t("Acci\u00F3n")].map(x => <th key={x}>{x}</th>)}</tr></thead><tbody>{rows.map(f => <tr key={f.id}><td><span className="badge text-white" style={{ background: severityColor[f.severity] || '#64748b' }}>{f.severity}</span></td><td>{f.category}</td><td>{f.status.replaceAll('_', t(" "))}</td><td>{f.diff_state}</td><td>{Math.round(f.confidence * 100)}{t("%")}</td><td>{f.assignee?.full_name || t("Sin asignar")}</td><td><select className="input min-w-36" value={f.status} onChange={async (e) => { await api(`/api/asm/findings/${f.id}`, { method: 'PATCH', body: JSON.stringify({ status: e.target.value, comment: 'Actualización desde consola ASM Lite' }) }); void reload(); }}>{['nuevo', 'abierto', 'en_remediacion', 'resuelto', 'falso_positivo', 'aceptado'].map(s => <option key={s}>{s}</option>)}</select></td></tr>)}</tbody></table></div>}</>; }
function Scans() { const [rows, setRows] = useState<Record<string, any>[]>(); useEffect(() => { api<Record<string, any>[]>('/api/asm/scans').then(setRows); }, []); return <><Head eyebrow="MONITOREO" title={t("Historial de ejecuciones")} desc={t("Cada ciclo conserva totales, estado, alcance y trazabilidad temporal.")}/>{!rows ? <Loading /> : <DataTable heads={['ID', 'Inicio', 'Origen', 'Dominios', 'Activos', 'Nuevos', 'Removidos', 'Estado']} rows={rows.map(s => [s.id, new Date(s.started_at).toLocaleString(language()==='en'?'en-US':'es-PE'), s.trigger, (s.domains || []).join(', '), s.assets_found, s.assets_new, s.assets_removed, s.status])}/>}</>; }
function Reports() { const [busy, setBusy] = useState(''); return <><Head eyebrow="ENTREGABLES" title={t("Reportes trazables")} desc={t("PDF gerencial, Excel operativo y Word t\u00E9cnico generados desde los registros actuales.")}/><div className="grid gap-4 md:grid-cols-3">{(['pdf', 'xlsx', 'docx'] as const).map(kind => <button key={kind} className="panel p-6 text-left hover:border-cyan-500" onClick={async () => { setBusy(kind); try {
    await download(kind);
}
finally {
    setBusy('');
} }}><Download className="text-cyan-500"/><b className="mt-5 block text-lg">{kind === 'pdf' ? t("Informe gerencial PDF") : kind === 'xlsx' ? t("Libro operativo Excel") : t("Informe t\u00E9cnico Word")}</b><p className="muted mt-2">{busy === kind ? 'Generando...' : t("Descargar con identificaci\u00F3n y evidencia")}</p></button>)}</div></>; }
function Audit() { const [rows, setRows] = useState<Record<string, any>[]>(); useEffect(() => { api<Record<string, any>[]>('/api/audit?limit=200').then(setRows); }, []); return <><Head eyebrow="CONTROL" title={t("Bit\u00E1cora inmutable")} desc={t("Registro append-only de actores, m\u00F3dulos, acciones y fechas.")}/>{!rows ? <Loading /> : <DataTable heads={['Fecha', 'Usuario', 'Rol', 'Módulo', 'Acción', 'IP']} rows={rows.map(x => [new Date(x.ts).toLocaleString(language()==='en'?'en-US':'es-PE'), x.username || 'servicio', x.role, x.module, x.action, x.ip || '-'])}/>}</>; }
function Scope() { const [rows, setRows] = useState<Record<string, any>[]>(); useEffect(() => { api<Record<string, any>[]>('/api/asm/scope').then(setRows); }, []); return <><Head eyebrow={t("ADMINISTRACI\u00D3N")} title={t("Alcance autorizado")} desc={t("La observaci\u00F3n activa requiere autorizaci\u00F3n, puertos, coordinaci\u00F3n IDS, ventana e IP de origen.")}/>{!rows ? <Loading /> : <DataTable heads={['Dominio', 'Propietario', 'Referencia', 'Puertos', 'IDS', 'Ventana', 'IP origen', 'Estado']} rows={rows.map(x => [x.domain, x.owner, x.authorization_ref, (x.approved_ports || []).join(', '), x.ids_coordinated ? 'Coordinado' : 'Pendiente', x.scan_window || 'Pendiente', x.source_ip || 'Pendiente', x.enabled ? 'Habilitado' : 'Pendiente'])}/>}</>; }
function DataTable({ heads, rows }: {
    heads: string[];
    rows: (string | number)[][];
}) { return <div className="panel overflow-auto"><table><thead><tr>{heads.map(h => <th key={h}>{h}</th>)}</tr></thead><tbody>{rows.length ? rows.map((row, i) => <tr key={i}>{row.map((cell, j) => <td key={j}>{cell}</td>)}</tr>) : <tr><td colSpan={heads.length} className="py-16 text-center text-slate-500">{t("No existen registros para los filtros actuales.")}</td></tr>}</tbody></table></div>; }
export default function App() { const [user, setUser] = useState<User | null>(); const [loading, setLoading] = useState(true); useEffect(() => { api<User>('/api/auth/me').then(setUser).catch(() => setUser(null)).finally(() => setLoading(false)); }, []); if (loading)
    return <main className="grid min-h-screen place-items-center bg-navy-950 text-cyan-500">{t("Inicializando consola segura...")}</main>; return user ? <Layout user={user} setUser={setUser}/> : <Login done={setUser}/>; }
