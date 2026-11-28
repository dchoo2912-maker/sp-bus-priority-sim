import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":9,"axes.edgecolor":"#9c9c9c","axes.labelcolor":"#333",
  "xtick.color":"#555","ytick.color":"#555","axes.spines.top":False,"axes.spines.right":False})
ORDER=["fixed","fixed_coord","actuated","mp","occ_mp","xu_tsp","mp_bus"]
LABEL={"fixed":"Fixed","fixed_coord":"Fixed, coordinated","actuated":"Actuated","mp":"Max-pressure",
       "occ_mp":"OCC-MP","xu_tsp":"MP-TSP","mp_bus":"Our rule"}
COL={"mp_bus":"#257de0","fixed":"#f47230","fixed_coord":"#00b894","actuated":"#f2a600","mp":"#ee7fac","occ_mp":"#008a17","xu_tsp":"#6a4ce2"}
s=pd.read_csv("results/v2/summary.csv")
OUT="figures/"
def bars(ax,xs,vals,cis,c,w):
    ax.bar(xs,vals,w*0.88,color=c,edgecolor="white",linewidth=0.6,zorder=2)
    if cis is not None: ax.errorbar(xs,vals,yerr=cis,fmt="none",ecolor="#333",elinewidth=0.8,capsize=1.5,zorder=3)
# Figure 1
fig,axes=plt.subplots(1,2,figsize=(7.2,3.3),sharey=True)
for ax,bus,t in zip(axes,["low","high"],["60 buses/h per direction","120 buses/h per direction"]):
    w=0.12
    for k,c in enumerate(ORDER):
        d=s[(s.bus_level==bus)&(s.controller==c)].set_index("car_level").loc[["light","medium","heavy"]]
        bars(ax,np.arange(3)+(k-3)*w,d.person_delay,d.person_delay_ci,COL[c],w)
    ax.set_xticks(range(3),["Light","Medium","Heavy"]); ax.set_xlabel("Car demand"); ax.set_title(t,fontsize=9)
    ax.yaxis.grid(True,color="#e6e6e6",zorder=0)
axes[0].set_ylabel("Delay per person (s)")
fig.legend([Rectangle((0,0),1,1,color=COL[c]) for c in ORDER],[LABEL[c] for c in ORDER],loc="upper center",ncol=7,frameon=False,fontsize=7.5,bbox_to_anchor=(0.5,1.02))
fig.tight_layout(rect=(0,0,1,0.93)); fig.savefig(OUT+"Figure1.png",dpi=300); plt.close(fig)
# Figure 2
d=s[(s.car_level=="medium")&(s.bus_level=="high")].set_index("controller").loc[ORDER]
fig,axes=plt.subplots(1,3,figsize=(7.2,3.0))
for ax,(m,t) in zip(axes,[("car_delay_mean","Per car"),("bus_delay_mean","Per bus"),("ped_delay_mean","Per pedestrian")]):
    v=d[m].values; ax.barh(range(7),v,0.75,color=[COL[c] for c in ORDER],edgecolor="white",zorder=2)
    for i,x in enumerate(v): ax.text(x+max(v)*0.02,i,f"{x:.0f}",va="center",fontsize=7.5,color="#333")
    ax.set_yticks(range(7),[LABEL[c] for c in ORDER] if ax is axes[0] else []); ax.invert_yaxis()
    ax.set_title(t,fontsize=9); ax.set_xlabel("Delay (s)"); ax.set_xlim(0,max(v)*1.18); ax.xaxis.grid(True,color="#e6e6e6",zorder=0)
fig.tight_layout(); fig.savefig(OUT+"Figure2.png",dpi=300); plt.close(fig)
# Figure 3
fig,(a,b)=plt.subplots(2,1,figsize=(7.2,3.6),gridspec_kw={"height_ratios":[2.2,1]})
a.set_xlim(-330,1530); a.set_ylim(-6,6); a.axis("off")
a.add_patch(Rectangle((-300,-2.2),1800,4.4,color="#d9d9d9"))
a.add_patch(Rectangle((-300,-0.55),1800,1.1,color="#b6d5f8"))
a.text(-305,0,"Bus lanes",ha="right",va="center",fontsize=7.5,color="#1757ac")
a.text(-305,1.4,"2 general lanes",ha="right",va="center",fontsize=7.5); a.text(-305,-1.4,"2 general lanes",ha="right",va="center",fontsize=7.5)
for i in range(5):
    x=i*300; a.add_patch(Rectangle((x-6,-5.5),12,11,color="#d9d9d9"))
    a.add_patch(Rectangle((x-9,-2.4),18,4.8,fill=False,ec="#333",lw=0.8,ls=(0,(2,1.5))))
    a.text(x,5.7,f"Signal {i+1}",ha="center",fontsize=7.5)
    if i<4:
        for y in (0.28,-0.28): a.add_patch(Rectangle((x+120,y-0.22),60,0.44,color="#257de0"))
        a.text(x+150,-3.1,"Bus stop (60 m)",ha="center",fontsize=6.5,color="#1757ac")
a.annotate("",xy=(300,-4.6),xytext=(0,-4.6),arrowprops=dict(arrowstyle="<->",lw=0.7,color="#555"))
a.text(150,-5.6,"300 m",ha="center",fontsize=7); a.text(1500,-5.2,"Side streets: 200 m each side",ha="right",fontsize=6.5,color="#555")
a.set_title("Corridor (1.8 km, five signals; widths not to scale)",fontsize=9,loc="left")
seg=[("Main-road green",50,"#00b894"),("Ped. clearance",5,"#9c9c9c"),("Yellow",3,"#f2a600"),("Side-street green",22,"#008a17"),("Ped. clearance",5,"#9c9c9c"),("Yellow",3,"#f2a600")]
x=0
for n,dur,c in seg:
    b.barh(0,dur,left=x,color=c,edgecolor="white",linewidth=1.5,height=0.6)
    if dur>=20: b.text(x+dur/2,0,f"{n}\n{dur} s",ha="center",va="center",fontsize=7.5,color="white")
    else: b.text(x+dur/2,-0.55,f"{dur} s",ha="center",va="top",fontsize=6.5)
    x+=dur
b.set_xlim(0,88); b.set_ylim(-1.1,0.6); b.set_yticks([]); b.spines["left"].set_visible(False)
b.set_xlabel("Time in cycle (s); fixed timing shown, 88 s cycle. Adaptive controllers vary the two green times.",fontsize=7.5)
b.legend([Rectangle((0,0),1,1,color="#9c9c9c"),Rectangle((0,0),1,1,color="#f2a600")],["Pedestrian clearance","Yellow"],loc="upper right",frameon=False,fontsize=7,ncol=2,bbox_to_anchor=(1,1.45))
b.set_title("Signal cycle shared by all controllers",fontsize=9,loc="left")
fig.tight_layout(); fig.savefig(OUT+"Figure3.png",dpi=300); plt.close(fig)
print("ok")
