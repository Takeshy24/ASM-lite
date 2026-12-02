import { useEffect, useState } from 'react';
import { api } from './api';
import { language } from './locale';

export default function Tranco() {
    const [data, setData] = useState<any>(null);
    const [error, setError] = useState('');
    const en = language() === 'en';
    const text = (es: string, english: string) => en ? english : es;
    useEffect(() => { api<any>('/api/research/tranco').then(setData).catch(e => setError(String(e.message || e))); }, []);
    if (error) return <p role="alert">{error}</p>;
    if (!data) return <p>{text('Cargando estudio…','Loading study…')}</p>;
    const policies = data.policies as Record<string, any>[];
    return <section className="space-y-5">
        <h1 className="text-2xl font-bold">{text('Tranco · Reproducción del artículo','Tranco · Article reproduction')}</h1>
        <p>{text('Diez listas semanales del 29/09 al 01/12 de 2025. Corte principal: top 100 000. Seguimiento común: 14 días.', 'Ten weekly lists from Sep 29 to Dec 1, 2025. Main cutoff: top 100,000. Common follow-up: 14 days.')}</p>
        <div className="grid gap-3 md:grid-cols-4">{[[text('Registros','Records'),data.records],[text('Episodios de salida','Exit episodes'),data.episodes],[text('Reingresos a 14 días','Reentries within 14 days'),data.return_14d],[text('Ausencias sostenidas','Sustained absences'),data.sustained]].map(([label,value]) => <div className="panel p-4" key={label}><p>{label}</p><strong className="text-2xl">{Number(value).toLocaleString(en?'en-US':'es-PE')}</strong></div>)}</div>
        <p className="panel p-4">{text('Los cambios de popularidad no demuestran vulnerabilidades ni pertenencia de activos. El sistema integra predicción de reingreso y doce reglas deterministas. Consulte el motor de IA para entrenamiento y evaluación temporal.', 'Popularity changes do not establish vulnerabilities or asset ownership. The system integrates reentry prediction and twelve deterministic policies. Open the AI engine for training and temporal evaluation.')}</p>
        <h2 className="text-xl font-bold">{text('Comparación de las doce reglas','Comparison of twelve policies')}</h2>
        <p>{text('T: ausencias consecutivas. B: banda en la primera ausencia. H: banda o confirmación temporal. Bandas: 110 000, 125 000 y 150 000.', 'T: consecutive absences. B: band at first absence. H: band or temporal confirmation. Bands: 110,000, 125,000 and 150,000.')}</p>
        <div className="panel overflow-x-auto"><table className="w-full text-sm"><thead><tr>{[text('Regla','Policy'),text('Avisos','Alerts'),text('Reducción %','Reduction %'),text('Demora media (días)','Mean delay (days)'),text('Ausencias sostenidas sin aviso','Sustained absences missed'),text('Comunes adelantados¹','Common alerts advanced¹'),text('Adicionales¹','Additional alerts¹')].map(h=><th className="p-3 text-left" key={h}>{h}</th>)}</tr></thead><tbody>{policies.map(p=><tr key={p.policy}><td className="p-3">{p.policy}</td><td>{p.alerts}</td><td>{p.reduction_pct.toFixed(2)}</td><td>{p.mean_delay_days.toFixed(2)}</td><td>{p.sustained_missed}</td><td>{p.policy.startsWith('H')?p.earlier_common:'—'}</td><td>{p.policy.startsWith('H')?p.additional:'—'}</td></tr>)}</tbody></table></div>
        <p>{text('¹ Cada híbrido se compara con T2 o T3 según su confirmación. Reingresos tardíos a 21/28 días: 733 de 11 384 episodios elegibles.', '¹ Each hybrid is compared with T2 or T3 according to its confirmation. Late reentries at 21/28 days: 733 of 11,384 eligible episodes.')}</p>
        <h2 className="text-xl font-bold">{text('Fuentes y trazabilidad','Sources and provenance')}</h2>
        <div className="panel overflow-x-auto p-4">{data.sources.map((s:any)=><p key={s.list_id} className="mb-2 break-all"><a className="text-cyan-600 underline" href={s.download}>{s.date} · {s.list_id} · {s.rows}</a><br/><code className="text-xs">SHA-256: {s.sha256}</code></p>)}</div>
    </section>;
}
