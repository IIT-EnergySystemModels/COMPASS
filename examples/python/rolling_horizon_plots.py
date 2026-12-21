"""Plot planned and implemented UC schedules in the style of the JuMP tutorial."""
from __future__ import annotations

import csv
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
import numpy as np

from rolling_horizon_data import WEEK,load_week,windows

COLORS={"thermal":"#5e6777","wind":"#268a80","solar":"#e9b44c","other":"#b8a7ce",
        "discharge":"#4776b6","ens":"#c44e52","charge":"#7d9ac5"}
LABELS={"thermal":"Thermal","wind":"Wind","solar":"Solar","other":"Other generation",
        "discharge":"Storage discharge","ens":"Unserved","charge":"Storage charge"}


def read(path):
    with Path(path).open(newline="",encoding="utf-8") as f:
        return list(csv.DictReader(f))


def shade(ax,w):
    """Distinguish committed (dark) and discarded look-ahead (light) time."""
    ax.axvspan(w.start-1,w.implemented_end,color="#7299b6",alpha=.19,zorder=0)
    ax.axvspan(w.implemented_end,w.end,color="#7299b6",alpha=.07,zorder=0)
    ax.axvline(w.implemented_end,color="#355d7f",linestyle="--",linewidth=.8)


def input_windows(week):
    fig,axes=plt.subplots(3,1,figsize=(10,6.6),sharex=True,layout="constrained")
    x=np.arange(1,193)
    demand=[week.h(week.n[(i-1)%WEEK],"pDemand") for i in x]
    avail=[sum(week.q(week.n[(i-1)%WEEK],g,"pMaxOutput") for g in week.g
               if week.a(g,"technology") in ("Wind","Solar")) for i in x]
    for ax,w,k in zip(axes,[windows("rolling")[0],windows("rolling")[1],windows("rolling")[-1]],[1,2,7]):
        shade(ax,w)
        ax.plot(x,demand,color="#333333",label="Demand")
        ax.plot(x,avail,color=COLORS["wind"],label="Available wind + solar")
        ax.axvline(WEEK,color="#777777",linestyle=":",linewidth=1)
        ax.set_title(f"Window {k}: hours {w.start}–{w.end}; implement {w.start}–{w.implemented_end}",loc="left",fontsize=10)
        ax.set_ylabel("MW")
        ax.set_xlim(0,192)
        ax.set_xticks(range(0,193,24))
    axes[0].legend(loc="upper right",ncol=2,fontsize=8)
    axes[-1].set_xlabel("Hour (169–192: repeated first day, forecast only)")
    return fig


def step_values(values):
    a=np.asarray(values,dtype=float)
    return np.r_[a,a[-1]]


def dispatch(ax,rows):
    """Stack generation plus ENS against demand, with charging below zero."""
    hours=np.array([int(r["hour"]) for r in rows])
    x=np.arange(hours[0]-1,hours[-1]+1)
    groups=("thermal","wind","solar","other","discharge","ens")
    ax.stackplot(x,*[step_values([r[k] for r in rows]) for k in groups],
                 labels=[LABELS[k] for k in groups],colors=[COLORS[k] for k in groups],step="post")
    ax.fill_between(x,-step_values([r["charge"] for r in rows]),0,step="post",
                    color=COLORS["charge"],label=LABELS["charge"],alpha=.8)
    ax.step(x,step_values([r["demand"] for r in rows]),where="post",color="#252525",linewidth=.8,label="Demand")
    ax.axhline(0,color="#888888",linewidth=.5)
    ax.set_ylabel("MW")
    ax.set_xticks(range(0,193,24))


def planned_windows(directory,week):
    raw=read(Path(directory)/"values.csv")
    x={(int(r["window"]),r["name"],r["n"],r["g"]):float(r["value"]) for r in raw if r["case"]=="rolling"}
    ws=windows("rolling")
    fig,axes=plt.subplots(len(ws),1,figsize=(10,11.5),sharex=True,sharey=True,layout="constrained")
    for k,(ax,w) in enumerate(zip(axes,ws),1):
        rows=[]
        for i in w.ids:
            h=int(i[1:])
            def v(f,g=""):
                return x[k,f,i,g]
            rows.append(dict(hour=h,demand=week.h(week.n[(h-1)%WEEK],"pDemand"),
                             thermal=sum(v("vOutput",g) for g in week.t),
                             wind=sum(v("vOutput",g) for g in week.g if week.a(g,"technology")=="Wind"),
                             solar=sum(v("vOutput",g) for g in week.g if week.a(g,"technology")=="Solar"),
                             other=sum(v("vOutput",g) for g in week.g if g not in week.t+week.e and
                                       week.a(g,"technology") not in ("Wind","Solar")),
                             discharge=sum(v("vOutput",g) for g in week.e),charge=sum(v("vCharge",g) for g in week.e),
                             ens=v("vUnservedPower")))
        shade(ax,w)
        dispatch(ax,rows)
        ax.axvline(WEEK,color="#777777",linestyle=":",linewidth=.9)
        ax.set_xlim(0,192)
        ax.set_title(f"Window {k} | implement {w.start}–{w.implemented_end}",loc="left",fontsize=9)
    handles,labels=axes[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc="outside upper center",ncol=4,fontsize=8)
    axes[-1].set_xlabel("Hour (blue dashed: implementation boundary; grey dotted: week end)")
    return fig


def weekly_dispatch(weekly):
    fig,axes=plt.subplots(2,1,figsize=(10,5.5),sharex=True,sharey=True,layout="constrained")
    for ax,case in zip(axes,("full","rolling")):
        dispatch(ax,[r for r in weekly if r["case"]==case])
        ax.set_xlim(0,WEEK)
        ax.set_xticks(range(0,WEEK+1,24))
        ax.set_title("Full 168-hour solution" if case=="full" else "Stitched rolling schedule",loc="left")
    handles,labels=axes[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc="outside upper center",ncol=4,fontsize=8)
    axes[-1].set_xlabel("Implemented hour")
    return fig


def storage_states(weekly,week):
    fig,axes=plt.subplots(2,2,figsize=(10,5.2),sharex=True,layout="constrained")
    for ax,g in zip(axes.flat,week.e):
        initial=week.a(g,"pInitialStorage")
        for case,label,color in (("full","Full","#333333"),("rolling","Rolling","#247b92")):
            rows=[r for r in weekly if r["case"]==case]
            ax.plot(np.arange(WEEK+1),[initial]+[float(r["s_"+g]) for r in rows],label=label,color=color)
        for i in range(24,WEEK,24):
            ax.axvline(i,color="#a5a5a5",linewidth=.5,linestyle=":")
        ax.scatter([0,WEEK],[initial,initial],s=23,facecolor="white",edgecolor="#202020",zorder=5)
        ax.set_title(g)
        ax.set_ylabel("MWh")
        ax.set_xlim(0,WEEK)
        ax.set_xticks(range(0,WEEK+1,24))
        ax.set_ylim(-.04*week.a(g,"pMaxStorage"),1.04*week.a(g,"pMaxStorage"))
    axes[0,0].legend(fontsize=8,loc="upper right")
    for ax in axes[-1,:]:ax.set_xlabel("Implemented hour")
    return fig


def commitment_states(weekly,week):
    fig,axes=plt.subplots(2,1,figsize=(10,6.5),sharex=True,layout="constrained")
    cmap=ListedColormap(["#e5e7eb","#256b93"])
    for ax,case in zip(axes,("full","rolling")):
        rows=[r for r in weekly if r["case"]==case]
        z=np.array([[float(r["u_"+g]) for r in rows] for g in week.t])
        ax.imshow(z,cmap=cmap,vmin=0,vmax=1,aspect="auto",interpolation="nearest",extent=(0,WEEK,len(week.t)-.5,-.5))
        ax.set_yticks(range(len(week.t)),week.t,fontsize=8)
        ax.set_title("Full week" if case=="full" else "Rolling",loc="left")
        ax.set_xticks(range(0,WEEK+1,24))
        for i in range(24,WEEK,24):ax.axvline(i,color="white",linewidth=.6,linestyle=":")
    fig.legend(handles=[Patch(color=cmap(0),label="Off"),Patch(color=cmap(1),label="On")],
               loc="outside upper center",ncol=2,fontsize=9)
    axes[-1].set_xlabel("Implemented hour")
    return fig


def cost_curves(weekly):
    fig,ax=plt.subplots(figsize=(9,3.7),layout="constrained")
    for case,label,color in (("full","Full","#333333"),("rolling","Rolling","#247b92")):
        rows=[r for r in weekly if r["case"]==case]
        ax.plot(range(WEEK+1),[0]+[float(r["cumulative_cost"])/1e6 for r in rows],label=label,color=color)
    ax.legend()
    ax.set(xlabel="Implemented hour",ylabel="Cumulative cost (million EUR)",xlim=(0,WEEK),xticks=range(0,WEEK+1,24))
    return fig
