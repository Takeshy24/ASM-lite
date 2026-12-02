"""Export only the public-source corpus used by the article, never the full DB."""
import csv
import hashlib
import json
import sqlite3
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DB=ROOT/'backend/asm_lite.db'
OUT=ROOT/'datasets/article-corpus'
OUT.mkdir(parents=True,exist_ok=True)
with sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True) as db:
    db.row_factory=sqlite3.Row
    assets=[dict(r) for r in db.execute("SELECT id,root_domain,fqdn,port,protocol FROM external_assets WHERE root_domain IN ('badssl.com','appspot.com','public-firing-range.appspot.com') ORDER BY id")]
    ids={a['id'] for a in assets}
    findings=[]
    for row in db.execute('SELECT id,asset_id,category,base_severity,evidence FROM findings ORDER BY id'):
        r=dict(row)
        if r['asset_id'] not in ids:continue
        evidence=json.loads(r['evidence'])
        if evidence.get('dataset') not in ('Google Firing Range v0.48','badssl.com public testbed'):continue
        asset=next(a for a in assets if a['id']==r['asset_id'])
        findings.append({'record_id':r['id'],'asset_id':r['asset_id'],'fqdn':asset['fqdn'],'port':asset['port'],
                         'category':r['category'],'reference_severity':r['base_severity'],
                         'dataset_source':evidence['dataset'],'source_url':evidence['source_url'],
                         'published_case':evidence['published_case'],
                         'observation_type':'imported_published_test_case','independent_expert_label':False})
assets=[a for a in assets if a['id'] in {f['asset_id'] for f in findings} or a['fqdn']=='hsts.badssl.com']
assert len(assets)==6 and len(findings)==9,'The local corpus no longer matches the article; review provenance before release.'
for name,rows in [('assets',assets),('findings',findings)]:
    (OUT/(name+'.json')).write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    with (OUT/(name+'.csv')).open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
manifest={'dataset_id':'asm-article-public-corpus-v1','assets':len(assets),'findings':len(findings),
          'sources':[{'name':'Google Firing Range','repository':'https://github.com/google/firing-range'},
                     {'name':'badssl.com','repository':'https://github.com/chromium/badssl.com'}],
          'provenance':'Export of the actual public-source records imported into the local installation and described in the manuscript.',
          'limitations':['Published laboratory cases, not production incidents.','Imported descriptions, not current network measurements.',
                         'Reference severities are operational labels, not independent expert ground truth.','Nine findings are insufficient for operational supervised training.'],
          'licensing':'Original sources retain their licenses. No CC0 relicensing of third-party material is claimed. Review original licenses before public redistribution.',
          'files':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(OUT.glob('*')) if p.suffix in ('.csv','.json') and p.name!='manifest.json'}}
(OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'assets':len(assets),'findings':len(findings),'output':str(OUT)}))
