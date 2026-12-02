"""Evaluate rank bands and weekly variation in the ten published Tranco lists."""
import csv
import io
import json
import zipfile
from collections import Counter
from pathlib import Path
from statistics import median, quantiles

ROOT = Path(__file__).resolve().parent
BANDS = (110000, 125000, 150000)
FORENSIC_DATES = ("2025-10-06", "2025-10-13", "2025-10-20", "2025-10-27")

def save(name, rows):
    with (ROOT / name).open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def psl_rules(path):
    return {row.strip() for row in path.read_text(encoding="utf-8-sig").splitlines()
            if row.strip() and not row.lstrip().startswith("//")}

def forensics(dates, rankings, cohorts):
    rows = []
    psl = ROOT / "forensics"
    if not all((psl / f"psl-{day}.dat").exists() for day in FORENSIC_DATES):
        raise FileNotFoundError("Download the pinned Public Suffix List snapshots first.")
    cisco_rows = {}
    for day in FORENSIC_DATES:
        with zipfile.ZipFile(psl / f"cisco-{day}.zip") as archive:
            with archive.open("top-1m.csv") as source:
                cisco_rows[day] = sum(1 for row in csv.reader(io.TextIOWrapper(source, encoding="utf-8")) if row)
    for previous, day in zip(FORENSIC_DATES, FORENSIC_DATES[1:]):
        t = dates.index(day)
        config = json.loads((ROOT / "tranco200" / f"{day}.json").read_text(encoding="utf-8-sig"))["configuration"]
        prev_config = json.loads((ROOT / "tranco200" / f"{previous}.json").read_text(encoding="utf-8-sig"))["configuration"]
        r0 = psl_rules(psl / f"psl-{previous}.dat")
        r1 = psl_rules(psl / f"psl-{day}.dat")
        changed = r0 ^ r1
        exact = set()
        wildcard = set()
        for item in changed:
            item = item.lstrip("!")
            group = wildcard if item.startswith("*.") else exact
            labels = item.removeprefix("*.").split(".")
            group.add(".".join(label.encode("idna").decode("ascii").lower() for label in labels))
        def on_changed_rule(domain):
            parts = domain.split(".")
            return any(".".join(parts[i:]) in exact or (i > 0 and ".".join(parts[i:]) in wildcard)
                       for i in range(len(parts)))
        exits = cohorts[t-1] - cohorts[t]
        returned = exits & (cohorts[t+1] | cohorts[t+2])
        bucket = Counter("100001–110000" if 100000 < rankings[t].get(x,200001) <= 110000
                         else "110001–200000" if x in rankings[t] else "outside_top_200000" for x in exits)
        rows.append({"previous":previous,"date":day,
                     "same_provider_configuration":all(config[key]==prev_config[key]
                                                       for key in ("providers","combinationMethod","filterPLD","filterTLD","listPrefix")),
                     "list_id":json.loads((ROOT / "tranco200" / f"{day}.json").read_text(encoding="utf-8-sig"))["list_id"],
                     "exits":len(exits),"return_7d":len(exits & cohorts[t+1]),"return_14d":len(returned),
                     "rank_100001_110000":bucket["100001–110000"],
                     "rank_110001_200000":bucket["110001–200000"],
                     "outside_top_200000":bucket["outside_top_200000"],
                     "psl_rules_added":len(r1-r0),"psl_rules_removed":len(r0-r1),
                     "cisco_published_rows_previous":cisco_rows[previous],
                     "cisco_published_rows_current":cisco_rows[day],
                     "exit_domains_matching_changed_public_psl_rule":sum(on_changed_rule(x) for x in exits)})
    return rows

def main():
    data = json.loads((ROOT/"results.json").read_text(encoding="utf-8"))
    dates = [item["date"] for item in data["sources"]]
    rankings = []
    for day in dates:
        with (ROOT/"tranco200"/f"{day}.csv").open(newline="",encoding="utf-8-sig") as file:
            rankings.append({name.lower():int(rank) for rank,name in csv.reader(file)})
    cohorts = [{x for x,r in w.items() if r<=100000} for w in rankings]
    counts = {key:Counter() for key in ("T1","T2","T3","B110","B125","B150","H110_T2")}
    for t in range(1,len(dates)-2):
        exits = cohorts[t-1] - cohorts[t]
        future = exits & (cohorts[t+1] | cohorts[t+2])
        persistent = exits - future
        second = exits - cohorts[t+1]
        decisions = {"T1":(exits,set(),set()),"T2":(set(),second,set()),"T3":(set(),set(),persistent)}
        for band in BANDS:
            immediate = {x for x in exits if rankings[t].get(x,200001)>band}
            decisions[f"B{band//1000}"] = (immediate,set(),set())
            if band==110000:
                decisions["H110_T2"] = (immediate,second-immediate,set())
        for key, delayed in decisions.items():
            for delay, alerts in zip((0,7,14),delayed):
                counts[key][f"day_{delay}"] += len(alerts)
                counts[key]["followed_by_return"] += len(alerts & future)
                counts[key]["persistent_flagged"] += len(alerts & persistent)
            counts[key]["persistent_total"] += len(persistent)
    policies = []
    for policy,c in counts.items():
        alerts = sum(c[f"day_{days}"] for days in (0,7,14))
        policies.append({"policy":policy,"alerts":alerts,
                         "reduction_pct":100*(data["cutoffs"][-1]["episodes"]-alerts)/data["cutoffs"][-1]["episodes"],
                         "alerts_with_return_14d":c["followed_by_return"],
                         "prolonged_unflagged":c["persistent_total"]-c["persistent_flagged"],
                         "flags_day_0":c["day_0"],"flags_day_7":c["day_7"],"flags_day_14":c["day_14"],
                         "mean_delay_days":sum(days*c[f"day_{days}"] for days in (0,7,14))/alerts})
    primary = data["cutoffs"][-1]
    assert [p["alerts"] for p in policies[:3]] == [primary[f"k{i}_alerts"] for i in (1,2,3)]
    assert all(p["alerts"] == p["flags_day_0"]+p["flags_day_7"]+p["flags_day_14"] for p in policies)
    assert policies[3]["alerts"]>=policies[4]["alerts"]>=policies[5]["alerts"]
    assert policies[-1]["prolonged_unflagged"] == 0
    sensitivity=[]
    for row in data["cutoffs"]:
        weekly = [r["return_14d_pct"] for r in data["weeks"] if row["cutoff"]==r["cutoff"]]
        q1,_,q3 = quantiles(weekly,n=4,method="inclusive")
        sensitivity.append(dict(row,median_pct=median(weekly),q1_pct=q1,q3_pct=q3,
                                min_pct=min(weekly),max_pct=max(weekly),
                                visible_pct=100*row["still_present_in_top_200k_at_onset"]/row["episodes"],
                                delta_2=100*(row["episodes"]-row["k2_alerts"])/row["episodes"],
                                delta_3=100*(row["episodes"]-row["k3_alerts"])/row["episodes"]))
    weeks = forensics(dates,rankings,cohorts)
    for name,rows in (("policies.csv",policies),("sensitivity.csv",sensitivity),("forensics.csv",weeks)):
        save(name,rows)
    (ROOT/"extensions.json").write_text(json.dumps({"policies":policies,"sensitivity":sensitivity,"forensics":weeks},indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":
    main()
