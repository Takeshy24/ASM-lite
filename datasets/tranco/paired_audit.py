"""Paired aggregate audit on the same ten Tranco snapshots."""
import csv, hashlib, json
from pathlib import Path
from statistics import median

base = Path(__file__).resolve().parent
with (base/"sources.csv").open(encoding="utf-8", newline="") as f:
    sources = list(csv.DictReader(f))
rankings = []
for item in sources:
    path = base/"tranco200"/f"{item['date']}.csv"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"]
    with path.open("r",encoding="utf-8-sig",newline="") as f:
        ranks = {domain.lower():int(r) for r,domain in csv.reader(f)}
    assert len(ranks)==200000 and set(ranks.values())==set(range(1,200001))
    rankings.append(ranks)
cohorts = [{d for d,r in w.items() if r<=100000} for w in rankings]
rows = []
for t in range(1,len(cohorts)-2):
    eligible=cohorts[t-1]-cohorts[t]
    temporal=eligible-cohorts[t+1]
    deep={d for d in eligible if rankings[t].get(d,200001)>110000}
    pair=deep&temporal
    extra=deep-temporal
    hybrid=temporal|deep
    sustained=eligible-cohorts[t+1]-cohorts[t+2]
    assert temporal<=hybrid and extra==hybrid-temporal and sustained<=temporal
    assert len(deep)==len(pair)+len(extra)
    rows.append({"date":sources[t]["date"],"eligible":len(eligible),"temporal":len(temporal),
                 "hybrid":len(hybrid),"earlier_matched":len(pair),"additional":len(extra),
                 "sustained":len(sustained),"sustained_earlier":len(pair&sustained),"days_saved_matched":7*len(pair),
                 "pct_earlier_matched":100*len(pair)/len(temporal)})
total={k:sum(r[k] for r in rows) for k in ("eligible","temporal","hybrid","earlier_matched","additional","sustained","sustained_earlier","days_saved_matched")}
assert all(total[k]==v for k,v in {"eligible":21194,"temporal":18249,"hybrid":18311,"earlier_matched":7058,
                                     "additional":62,"sustained":16877,"days_saved_matched":49406}.items())
for row in rows:
    row["pct_earlier_excluding_week"]=100*(total["earlier_matched"]-row["earlier_matched"])/(total["temporal"]-row["temporal"])
with (base/"paired_audit.csv").open("w",encoding="utf-8",newline="") as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
for key,value in total.items():
    print(f"{key}: {value}")
weekly=[r["pct_earlier_matched"] for r in rows]
print("paired pct",round(100*total["earlier_matched"]/total["temporal"],6))
print("weekly range and median",min(weekly),max(weekly),median(weekly))
leaveout=[r["pct_earlier_excluding_week"] for r in rows]
print("leave-one-week-out range",min(leaveout),max(leaveout))
print(json.dumps(rows,indent=2))
