"""Generate the four manuscript exhibits from the published-list replays."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "figures"
BASE = json.loads((ROOT/"results.json").read_text(encoding="utf-8"))
EXTRA = json.loads((ROOT/"extensions.json").read_text(encoding="utf-8"))
BLUE, RUST, TEAL = "#214f70", "#a95832", "#32776f"
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":9,"axes.spines.top":False,"axes.spines.right":False,
                     "axes.axisbelow":True,"pdf.fonttype":42})
OUT.mkdir(exist_ok=True)

def save(fig, name):
    fig.savefig(OUT/f"{name}.png", dpi=320, facecolor="white")
    fig.savefig(OUT/f"{name}.pdf", facecolor="white")
    plt.close(fig)

primary = BASE["cutoffs"][-1]
weekly = [w for w in BASE["weeks"] if w["cutoff"] == 100000]
fig,(left,right)=plt.subplots(1,2,figsize=(8,3.25),layout="constrained",gridspec_kw={"width_ratios":[1.5,1]})
x = range(len(weekly))
no_return=[r["no_return_14d"] for r in weekly]
returned=[r["return_7d"]+r["return_14d_only"] for r in weekly]
left.bar(x,no_return,color=BLUE,label="Sin reingreso en 14 días")
left.bar(x,returned,bottom=no_return,color=RUST,label="Reingreso en 14 días")
left.set_xticks(list(x),[w["onset"][8:] + (" oct" if w["onset"][5:7]=="10" else " nov") for w in weekly],
                rotation=28,ha="right")
left.set_ylabel("Episodios")
left.set_title("(a) Semana de la primera ausencia",loc="left")
left.legend(fontsize=7.3,frameon=False)
groups=["Día 7","Día 14","Sin reingreso"]
sizes=[primary["return_7d"],primary["return_14d_only"],primary["no_return_14d"]]
right.bar(groups,sizes,color=[TEAL,RUST,BLUE])
right.set_title("(b) Momento del primer reingreso",loc="left")
right.set_ylim(0,19000)
for i,n in enumerate(sizes):
    right.text(i,n+380,f"{n:,}".replace(","," "),ha="center",fontsize=8)
for ax in (left,right):
    ax.grid(axis="y",color="#e3e6e8")
save(fig,"figura_1")

policies=EXTRA["policies"]
labels=["k = 1","k = 2","k = 3","B110","B125","B150","H110–2"]
positions=list(range(len(labels)))
fig,(left,right)=plt.subplots(1,2,figsize=(8,3.35),layout="constrained",sharey=True)
left.barh(positions,[100*p["alerts"]/primary["episodes"] for p in policies],color=BLUE,label="Episodios con aviso")
left.barh(positions,[100*p["prolonged_unflagged"]/primary["episodes"] for p in policies],
          left=[100*p["alerts"]/primary["episodes"] for p in policies],color=RUST,label="Ausencia sostenida sin aviso")
left.set_yticks(positions,labels)
left.invert_yaxis()
left.set_xlim(0,100)
left.set_xlabel("Porcentaje de las 21 194 salidas")
left.set_title("(a) Avisos y ausencias sin aviso",loc="left")
left.legend(fontsize=7.0,loc="lower center",bbox_to_anchor=(.51,-.39),frameon=False)
right.scatter([p["mean_delay_days"] for p in policies],positions,color=[BLUE]*3+[RUST]*3+[TEAL],s=48,zorder=3)
right.set_xlim(-1,15)
right.set_xticks([0,4,7,10,14])
right.set_xlabel("Días desde la primera ausencia")
right.set_title("(b) Demora media entre avisados",loc="left")
for ax in (left,right):
    ax.grid(axis="x",color="#e3e6e8")
save(fig,"figura_2")

fig,(left,right)=plt.subplots(1,2,figsize=(8,3.1),layout="constrained")
for ax,keys,color,title in [(left,"return_14d_pct",BLUE,"(a) Reingreso en 14 días"),
                            (right,"visible_pct",TEAL,"(b) Visible en el top 200 000")]:
    data=[r[keys] for r in EXTRA["sensitivity"]]
    ax.bar(["10 000","50 000","100 000"],data,color=color,width=.64)
    ax.set_title(title,loc="left")
    ax.set_ylim(0,110)
    ax.yaxis.set_major_formatter(PercentFormatter(100))
    ax.set_xlabel("Corte de rango")
    ax.grid(axis="y",color="#e3e6e8")
    for i,v in enumerate(data):
        ax.text(i,v+2,f"{v:.2f} %".replace(".",","),ha="center",fontsize=8)
save(fig,"figura_3")

fig,ax=plt.subplots(figsize=(8,3.15),layout="constrained")
ax.set(xlim=(0,10),ylim=(0,5));ax.axis("off")
def state(x,y,label,fill):
    ax.text(x,y,label,ha="center",va="center",weight="bold",
            bbox={"boxstyle":"round,pad=.48","facecolor":fill,"edgecolor":BLUE})
def arrow(start,end,label,x,y):
    ax.annotate("",xy=end,xytext=start,arrowprops={"arrowstyle":"-|>","color":BLUE,"linewidth":1.3})
    ax.text(x,y,label,ha="center",va="center",fontsize=8)
state(1.5,3.65,"Observado\nActivo","#e8f1f5")
state(5,3.65,"Ausente\nEn observación","#f7efe7")
state(8.55,3.65,"Elegible\npara revisión","#f7efe7")
state(1.5,1.0,"Reactivado","#edf4f1")
state(8.55,1.0,"Baja confirmada","#edf4f1")
arrow((2.28,3.65),(3.99,3.65),"Primera ausencia",3.13,4.25)
arrow((6.01,3.65),(7.56,3.65),"Umbral cumplido",6.79,4.25)
arrow((8.55,3.21),(8.55,1.40),"Verificación\nexterna",9.25,2.25)
arrow((1.5,1.43),(1.5,3.20),"Registro activo",.72,2.35)
arrow((4.56,3.21),(2.35,1.22),"Reingreso",3.66,2.0)
arrow((7.50,3.37),(2.35,1.01),"Reingreso durante la revisión",5.60,1.48)
ax.text(5,.23,"Se conserva el historial de observaciones, alertas y decisiones.",ha="center",fontsize=8.5,color=BLUE)
save(fig,"figura_4")
