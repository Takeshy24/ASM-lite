"""Reproduce all six rank-band/confirmation combinations on SHA-256-checked inputs."""
import csv
import hashlib
from pathlib import Path
from collections import Counter
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
with (ROOT / "sources.csv").open(encoding="utf-8", newline="") as f:
    sources = list(csv.DictReader(f))
ranks = []
for source in sources:
    path = ROOT / "tranco200" / (source["date"] + ".csv")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == source["sha256"]
    with path.open(encoding="utf-8-sig", newline="") as f:
        ranks.append({name.lower(): int(rank) for rank, name in csv.reader(f)})
cohorts = [{name for name, rank in week.items() if rank <= 100000} for week in ranks]
rows = []
for band in (110000, 125000, 150000):
    for k in (2, 3):
        totals = Counter()
        for t in range(1, len(cohorts) - 2):
            exits = cohorts[t-1] - cohorts[t]
            sustained = exits - cohorts[t+1] - cohorts[t+2]
            confirmation = exits - cohorts[t+1]
            if k == 3:
                confirmation -= cohorts[t+2]
            immediate = {name for name in exits if ranks[t].get(name, 200001) > band}
            delayed = confirmation - immediate
            common_early = immediate & confirmation
            totals.update(episodes=len(exits), alerts=len(immediate | delayed),
                          immediate=len(immediate), delayed=len(delayed),
                          earlier_common=len(common_early), additional=len(immediate-confirmation),
                          sustained=len(sustained), sustained_missed=len(sustained-(immediate|delayed)),
                          delay_sum=7*(k-1)*len(delayed))
        row = dict(policy=f"H{band//1000}-{k}", band=band, k=k, **totals)
        row["mean_delay_days"] = totals["delay_sum"] / totals["alerts"]
        assert totals["sustained"] == 16877 and totals["sustained_missed"] == 0
        rows.append(row)
with (ROOT/"factorial.csv").open("w",encoding="utf-8",newline="") as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":9,"pdf.fonttype":42})
fig, axes=plt.subplots(1,2,figsize=(8,3.3),layout="constrained",sharey=True)
y=list(range(6))
labels=[r["policy"].replace("-", "–") for r in rows]
axes[0].barh(y,[r["additional"] for r in rows],color="#a95832")
axes[0].set_yticks(y,labels)
axes[0].invert_yaxis()
axes[0].set_xlabel("Avisos adicionales frente a su regla temporal (n)")
axes[0].set_title("(a) Reingresos con aviso anticipado",loc="left")
axes[1].barh(y,[r["earlier_common"] for r in rows],color="#214f70")
axes[1].set_xlabel("Avisos comunes adelantados (n)")
axes[1].set_title("(b) Anticipación de 7 días (k=2) o 14 (k=3)",loc="left")
for ax in axes:
    ax.spines[["top","right"]].set_visible(False)
    ax.grid(axis="x",alpha=.2)
    ax.set_axisbelow(True)
for ext in ("png","pdf"):
    fig.savefig(ROOT/f"figura_factorial.{ext}",dpi=320)
print(*rows,sep="\n")
