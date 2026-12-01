"""Compute domain-list transitions from the archived Tranco CSVs."""
import csv
import hashlib
import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
START = date(2025, 9, 29)
DATES = [(START + timedelta(weeks=i)).isoformat() for i in range(10)]
CUTOFFS = (10_000, 50_000, 100_000)
FOLLOW_UP = 2

def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def main():
    sources, rankings = [], []
    configurations = set()
    for day in DATES:
        raw = HERE / "tranco200" / f"{day}.csv"
        meta = json.loads(raw.with_suffix(".json").read_text(encoding="utf-8-sig"))
        cfg = meta["configuration"]
        assert meta["available"] and cfg["endDate"] == day
        assert (date.fromisoformat(cfg["endDate"]) - date.fromisoformat(cfg["startDate"])).days == 29
        configurations.add((tuple(cfg["providers"]), cfg["combinationMethod"], cfg["filterPLD"]))
        with raw.open(encoding="utf-8-sig", newline="") as file:
            rows = [(int(rank), domain.lower()) for rank, domain in csv.reader(file)]
        assert [rank for rank, _ in rows] == list(range(1, 200_001)), day
        ranking = dict((domain, rank) for rank, domain in rows)
        assert len(ranking) == 200_000 and all(ranking), day
        rankings.append(ranking)
        archive_id = meta["list_id"]
        sources.append({"date":day, "list_id":archive_id, "rows":len(ranking),
                        "download":f"https://tranco-list.eu/download/{archive_id}/200000",
                        "sha256":hashlib.sha256(raw.read_bytes()).hexdigest()})
    assert len(configurations) == 1 and len({row["list_id"] for row in sources}) == len(DATES)
    manifest = HERE / "sources.csv"
    if manifest.is_file():
        with manifest.open(encoding="utf-8", newline="") as file:
            expected = {(r["date"], r["list_id"]):r["sha256"] for r in csv.DictReader(file)}
        if expected != {(r["date"], r["list_id"]):r["sha256"] for r in sources}:
            raise ValueError("Downloaded Tranco releases did not match the archived manifest.")
    cutoffs, weeks = [], []
    for cutoff in CUTOFFS:
        cohorts = [{domain for domain, rank in ranking.items() if rank <= cutoff} for ranking in rankings]
        totals = Counter()
        for t in range(1, len(DATES) - FOLLOW_UP):
            missing = cohorts[t-1] - cohorts[t]
            one_week = missing & cohorts[t+1]
            two_weeks = (missing - one_week) & cohorts[t+2]
            no_return = missing - one_week - two_weeks
            assert len(missing) == len(one_week) + len(two_weeks) + len(no_return)
            edge = sum(rankings[t-1][domain] > 0.9*cutoff for domain in one_week | two_weeks)
            also_ranked = sum(domain in rankings[t] for domain in missing)
            counts = {"episodes":len(missing), "return_7d":len(one_week),
                      "return_14d_only":len(two_weeks), "no_return_14d":len(no_return),
                      "still_present_in_top_200k_at_onset":also_ranked,
                      "rapid_returns_previously_in_bottom_decile":edge}
            weeks.append({"cutoff":cutoff, "onset":DATES[t], **counts})
            totals.update(counts)
        returns = totals["return_7d"] + totals["return_14d_only"]
        for week in [row for row in weeks if row["cutoff"] == cutoff]:
            week_returns = week["return_7d"] + week["return_14d_only"]
            week["return_14d_pct"] = round(100*week_returns/week["episodes"], 6)
            week["pooled_return_14d_pct_without_week"] = round(
                100*(returns-week_returns)/(totals["episodes"]-week["episodes"]), 6
            )
        unique = len(set.union(*cohorts))
        subset_k3_alerts = subset_late_returns = 0
        for t in range(1, len(DATES)-4):
            absent_three = cohorts[t-1] - (cohorts[t] | cohorts[t+1] | cohorts[t+2])
            subset_k3_alerts += len(absent_three)
            subset_late_returns += len(absent_three & (cohorts[t+3] | cohorts[t+4]))
        def pct(k):
            return round(100*k/totals["episodes"], 6)
        cutoffs.append({
            "cutoff":cutoff, "unique_domains":unique, **totals,
            "return_14d_total":returns, "return_14d_pct":pct(returns),
            "k1_alerts":totals["episodes"],
            "k2_alerts":totals["episodes"]-totals["return_7d"],
            "k3_alerts":totals["no_return_14d"],
            "k1_alerts_with_return":returns,
            "k2_alerts_with_return":totals["return_14d_only"], "k3_alerts_with_return":0,
            "extended_cohort_k3_alerts":subset_k3_alerts,
            "extended_cohort_returns_days_21_28":subset_late_returns,
        })
        check = {k:0 for k in (1,2,3)}
        for t in range(1, len(DATES)-FOLLOW_UP):
            unavailable = cohorts[t-1].copy()
            for k in check:
                unavailable.difference_update(cohorts[t+k-1])
                check[k] += len(unavailable)
        assert all(check[k] == cutoffs[-1][f"k{k}_alerts"] for k in check)
    for name, rows in (("sources.csv",sources),("weekly_metrics.csv",weeks),("cutoff_metrics.csv",cutoffs)):
        write_csv(HERE/name,rows)
    (HERE/"results.json").write_text(json.dumps({"sources":sources,"cutoffs":cutoffs,"weeks":weeks},indent=2)+"\n",encoding="utf-8")
    print(json.dumps(cutoffs,indent=2))

if __name__ == "__main__":
    main()
