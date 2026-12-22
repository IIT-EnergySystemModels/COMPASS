"""Visualise the selected 16G-AGG-U dispatch and reserve allocations."""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

HERE = Path(__file__).resolve().parent
DEST = HERE.parents[2]/"chapters/10-trade-off-modelling/figures/agg-u-dispatch.svg"
with (HERE/"variants/16G-AGG-U/schedule.csv").open(newline="") as stream:
    rows=list(csv.DictReader(stream))
matplotlib.rcParams.update({"font.size":11,"svg.fonttype":"none","svg.hashsalt":"COMPASS-AGG-U"})
fig, axes=plt.subplots(2,2,figsize=(9.6,5.8),sharex=True,sharey="row",
                       gridspec_kw={"height_ratios":[1.45,1]})
cluster="#247b91"
backup="#d29035"
x=np.arange(1,5)
for col,method in enumerate(("Classic CUC","State-aware CUC")):
    records=[r for r in rows if r["method"]==method]
    assert len(records)==4
    get=lambda key:np.array([float(r[key]) for r in records])
    ax=axes[0,col]
    g,e=get("cluster_output_MW"),get("backup_output_MW")
    ax.bar(x,g,color=cluster,width=.65)
    ax.bar(x,e,bottom=g,color=backup,width=.65)
    ax.plot(x,get("residual_demand_MW"),"o",color="#222",markersize=4,zorder=3)
    ax.set_title("Classic CUC" if col==0 else "State-aware CUC = individual UC",weight="bold",fontsize=12)
    ax.set_ylim(0,385)
    ax=axes[1,col]
    up,bu=get("cluster_up_MW"),get("backup_up_MW")
    down,bd=-get("cluster_down_MW"),-get("backup_down_MW")
    ax.bar(x,up,color=cluster,width=.65)
    ax.bar(x,bu,bottom=up,color=backup,width=.65)
    ax.bar(x,down,color=cluster,width=.65)
    ax.bar(x,bd,bottom=down,color=backup,width=.65)
    ax.axhline(0,color="#555",linewidth=.8)
    ax.set_ylim(-50,50)
    ax.set_xticks(x,[str(i) for i in x])
    ax.set_xlabel("Hour")
    for ax in axes[:,col]:
        ax.grid(axis="y",alpha=.2)
        ax.set_axisbelow(True)
        ax.spines[["top","right"]].set_visible(False)
# Annotate the physically impossible first interval, not every bar.
axes[0,0].text(1,355,"Infeasible replay",color="#ac3828",fontsize=10,ha="center",weight="bold")
axes[0,0].set_ylabel("Dispatch (MW)")
axes[1,0].set_ylabel("Reserve (MW)\nup (+), down (−)")
fig.legend(handles=[Patch(facecolor=cluster,label="CCGT cluster"),Patch(facecolor=backup,label="Flexible backup")],
           loc="upper center",ncol=2,frameon=False,bbox_to_anchor=(.5,.99))
fig.subplots_adjust(left=.12,right=.98,top=.87,bottom=.1,wspace=.16,hspace=.22)
DEST.parent.mkdir(parents=True,exist_ok=True)
fig.savefig(DEST,metadata={"Date":None})
