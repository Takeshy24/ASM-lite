"""Package the actual article inputs and reproduce its twelve policies offline."""
import csv
import hashlib
import json
import shutil
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'doc_work/jart/real/mejoras'
DEST = ROOT / 'datasets/tranco'
if not SOURCE.is_dir():
    SOURCE = DEST

def replay():
    DEST.mkdir(parents=True, exist_ok=True)
    sources = list(csv.DictReader((SOURCE/'sources.csv').open(encoding='utf-8')))
    rankings = []
    for source in sources:
        raw = SOURCE/'tranco200'/f"{source['date']}.csv"
        assert hashlib.sha256(raw.read_bytes()).hexdigest() == source['sha256']
        rows = list(csv.reader(raw.open(encoding='utf-8-sig', newline='')))
        assert [int(r) for r, _ in rows] == list(range(1, 200001))
        ranks = {d.lower(): int(r) for r, d in rows}
        assert len(ranks) == 200000
        rankings.append(ranks)
        target = DEST/'tranco200'/raw.name
        target.parent.mkdir(exist_ok=True)
        if raw.resolve() != target.resolve(): shutil.copy2(raw, target)
    for name in ('sources.csv', 'analyze.py', 'extensions.py', 'factorial.py', 'paired_audit.py',
                 'weekly_metrics.csv', 'cutoff_metrics.csv', 'paired_audit.csv', 'factorial.csv', 'results.json'):
        if SOURCE.resolve() != DEST.resolve(): shutil.copy2(SOURCE/name, DEST/name)
    # analyze.py also verifies the archived ranking configuration metadata.
    for raw in (SOURCE/'tranco200').glob('*.json'):
        if SOURCE.resolve() != DEST.resolve(): shutil.copy2(raw, DEST/'tranco200'/raw.name)
    cohorts = [{d for d, r in week.items() if r <= 100000} for week in rankings]
    policies = []
    for kind, band, k in [('T', None, k) for k in (1, 2, 3)] + [('B', b, 1) for b in (110000,125000,150000)] + [('H', b, k) for b in (110000,125000,150000) for k in (2,3)]:
        total = Counter()
        for t in range(1, 8):
            exits = cohorts[t-1] - cohorts[t]
            returns7 = exits & cohorts[t+1]
            returns14 = (exits - returns7) & cohorts[t+2]
            sustained = exits - returns7 - returns14
            confirmed = exits.copy()
            for offset in range(1, k):
                confirmed -= cohorts[t+offset]
            deep = {d for d in exits if rankings[t].get(d, 200001) > band} if band else set()
            immediate = exits if kind == 'T' and k == 1 else deep
            delayed = (confirmed - immediate) if kind != 'B' else set()
            alerts = immediate | delayed
            total.update(episodes=len(exits), alerts=len(alerts), immediate=len(immediate), delayed=len(delayed),
                         earlier_common=len(deep & confirmed) if kind=='H' else 0,
                         additional=len(deep-confirmed) if kind=='H' else 0,
                         sustained=len(sustained), sustained_missed=len(sustained-alerts),
                         delay_sum=len(delayed)*7*(k-1), return_7d=len(returns7), return_14d_only=len(returns14))
        assert total['episodes']==21194 and total['sustained']==16877
        if kind in ('T','H'): assert total['sustained_missed']==0
        policies.append(dict(policy=f'T{k}' if kind=='T' else f'B{band//1000}' if kind=='B' else f'H{band//1000}-{k}',
                             **total, mean_delay_days=total['delay_sum']/total['alerts'], reduction_pct=100*(1-total['alerts']/total['episodes'])))
    for ref in csv.DictReader((SOURCE/'factorial.csv').open(encoding='utf-8')):
        actual = next(p for p in policies if p['policy']==ref['policy'])
        for key in ('episodes','alerts','immediate','delayed','earlier_common','additional','sustained','sustained_missed','delay_sum'):
            assert actual[key]==int(ref[key]), (ref['policy'],key)
    analysis = json.loads((DEST/'results.json').read_text(encoding='utf-8'))
    result = {'title':'Reversibilidad de salidas y anticipación de avisos en Tranco',
              'source':'G12_VelasquezDiaz_Verastegui_Revision_Rubrica.docx',
              'records':2000000, 'publications':10, 'cutoff':100000,
              'episodes':21194, 'return_14d':4317, 'sustained':16877,
              'late_returns':733, 'extended_episodes':11384,
              'period':['2025-09-29','2025-12-01'], 'sources':sources,
              'policies':policies, 'weeks':analysis['weeks'], 'cutoffs':analysis['cutoffs'],
              'limitations': ['Popularity changes do not establish vulnerabilities or asset ownership.',
                              'Historical replay; no supervised model training or optimal policy selection.',
                              'Overlapping windows and repeated domains are dependent observations.']}
    for path in (DEST/'study.json', ROOT/'backend/app/data/tranco/study.json'):
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (DEST/'SHA256SUMS.txt').write_text(''.join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(DEST).as_posix()}\n" for p in sorted(DEST.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.txt'),encoding='utf-8')
    print('Verified: 10 SHA-256 inputs, 2,000,000 rows, 12 policies, 6 factorial comparisons.')

if __name__ == '__main__':
    replay()
