"""Audit actual window and stitched UC solutions using the independent Chapter 3 affine model.

No optimisation package is needed to run this checker. The optional SciPy reference
runner is separate, so CI can independently validate both modeling languages.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"python"))
from compare import empty_bundle
from uc_data import Case, cost_components, key
from uc_reference import model
from rolling_horizon_data import (WEEK, REL_GAP, boundary_rows, domains, load_week, solution_key, subcase, windows)

ABS=1e-5
COST_ABS=0.05


def require(condition,message):
    if not condition:
        raise ValueError(message)


def near(actual,expected,tolerance=ABS):
    return math.isfinite(actual) and abs(actual-expected)<=tolerance


def read(path):
    with path.open(newline="",encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write(path,rows):
    with path.open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def independent_bundle(c,target):
    """Move the existing independent terminal row to the actual physical-week boundary."""
    b=empty_bundle()
    model(c,b)
    b["rows"]=[r for r in b["rows"] if r[1]!="eStorageTerminal"]
    b["terms"]=[r for r in b["terms"] if r[1]!="eStorageTerminal"]
    if target:
        for g in c.e:
            k=key("terminal",g)
            val=c.a(g,"pTerminalStorage")
            b["rows"].append((c.label,"eStorageTerminal",k,"MWh","constraint",val,val,0))
            b["terms"].append((c.label,"eStorageTerminal",k,"vStorage",key("e",(target,g)),1))
    return b


def audit(c,x,target):
    """Check complete primal keys, independent bounds, integrality, all linear rows and costs."""
    b=independent_bundle(c,target)
    variables=b["variables"]
    expected={r[1:3] for r in variables}
    require(set(x)==expected,f"{c.label}/{c.n[0]}: missing or surplus primal values")
    max_residual=0.0
    for _,name,idx,_,domain,lb,ub in variables:
        val=x[name,idx]
        require(math.isfinite(val),f"Nonfinite {name}/{idx}")
        violation=max(0,lb-val if lb is not None else 0,val-ub if ub is not None else 0,
                      abs(val-round(val)) if domain=="binary" else 0)
        require(violation<=ABS,f"{name}/{idx}: variable violation {violation}")
        max_residual=max(max_residual,violation)
    activity=defaultdict(float)
    for _,family,idx,var,k,coefficient in b["terms"]:
        activity[family,idx]+=coefficient*x[var,k]
    rows=0
    for _,family,idx,_,sense,lb,ub,constant in b["rows"]:
        if sense!="constraint":
            continue
        rows+=1
        z=activity[family,idx]+constant
        violation=max(0,lb-z if lb is not None else 0,z-ub if ub is not None else 0)
        require(violation<=ABS,f"{c.n[0]} {family}/{idx}: residual {violation}")
        max_residual=max(max_residual,violation)
    costs=cost_components(c,x)
    require(near(sum(costs.values()),activity["eTotalCost","-"],COST_ABS),"Cost component reconstruction")
    return costs,max_residual,(len(variables),rows,sum(r[4]=="binary" for r in variables))


def reconstruct_boundary(week,stitched,last):
    """Independently recover the last output/storage and elapsed time from committed history.

    Look backwards to the last transition, carrying initial history only if the
    entire implemented sequence has the initial status. Never examine discarded plans.
    """
    if last==0:
        return {(g,f):v for g,f,v in boundary_rows(week)}
    n=week.n[:last]
    result={}
    for g in week.t:
        status=round(stitched[solution_key("vCommitment",n[-1],g)])
        age=0.0
        for i in reversed(n):
            if round(stitched[solution_key("vCommitment",i,g)])!=status:
                break
            age+=week.h(i,"pDuration")
        else:
            if status==week.a(g,"pInitialCommitment"):
                age+=week.a(g,"pInitialUpTime" if status else "pInitialDownTime")
        result.update({(g,"pInitialCommitment"):status,
                       (g,"pInitialOutput"):stitched[solution_key("vOutput",n[-1],g)],
                       (g,"pInitialUpTime"):age if status else 0,
                       (g,"pInitialDownTime"):0 if status else age})
    for g in week.e:
        result[g,"pInitialStorage"]=stitched[solution_key("vStorage",n[-1],g)]
    return result


def slice_cost(c,x,kept):
    subset=Case(c.label,c.assets,{i:c.time[i] for i in kept},
                {(i,g):c.profile[i,g] for i in kept for g in c.g})
    return sum(cost_components(subset,x).values())


def metrics(week,x):
    def v(f,i,g=""):
        return x[solution_key(f,i,g)]
    return {"ens_mwh":sum(week.h(i,"pDuration")*v("vUnservedPower",i) for i in week.n),
            "starts":round(sum(v("vStartup",i,g) for i in week.n for g in week.t)),
            "shutdowns":round(sum(v("vShutdown",i,g) for i in week.n for g in week.t)),
            "nuclear_mwh":sum(v("vOutput",i,g)*week.h(i,"pDuration") for i in week.n for g in week.t
                              if week.a(g,"technology")=="Nuclear"),
            "renewable_curtailment_mwh":sum(week.h(i,"pDuration")*(week.q(i,g,"pMaxOutput")-v("vOutput",i,g))
                                for i in week.n for g in week.g if week.a(g,"technology") in ("Wind","Solar"))}


def verify(directory):
    week=load_week()
    plan={}
    for r in read(directory/"windows.csv"):
        k=(r["case"],int(r["window"]))
        require(k not in plan,f"Duplicate window {k}")
        plan[k]=r
    expected={(case,k) for case in ("full","rolling") for k,w in enumerate(windows(case),1)}
    require(set(plan)==expected,"Incorrect window coverage")
    values=defaultdict(dict)
    for r in read(directory/"values.csv"):
        k=(r["case"],int(r["window"])); j=solution_key(r["name"],r["n"],r["g"])
        require(k in expected and j not in values[k],f"Duplicate/unexpected solution key {k}/{j}")
        values[k][j]=float(r["value"])
    boundaries=defaultdict(dict)
    for r in read(directory/"boundaries.csv"):
        k=(r["case"],int(r["window"])); j=(r["g"],r["field"])
        require(k in expected and j not in boundaries[k],f"Duplicate/unexpected boundary key {k}/{j}")
        boundaries[k][j]=float(r["value"])
    summaries,detail,weekly=[],[],[]
    for case in ("full","rolling"):
        stitched={}
        accounted=0.0
        stats=[]
        max_violation=0.0
        for k,w in enumerate(windows(case),1):
            idx=case,k; row=plan[idx]; x=values[idx]
            require((int(row["start"]),int(row["end"]),int(row["implemented_end"]),row["target"] or None)
                    ==(w.start,w.end,w.implemented_end,w.target),f"Wrong window {idx}")
            actual=boundaries[idx]
            wanted=reconstruct_boundary(week,stitched,w.start-1)
            require(set(wanted)==set(actual),f"Boundary keys {idx}")
            for j,val in wanted.items():
                require(near(actual[j],val),f"Wrong boundary {idx}/{j}: {actual[j]} != {val}")
            c=subcase(week,w,week.assets)
            for (g,f),val in actual.items():
                c.assets[g][f]=val
            costs,residual,dims=audit(c,x,w.target)
            max_violation=max(residual,max_violation)
            obj,bound,gap=(float(row[f]) for f in ("objective","bound","gap"))
            require(near(sum(costs.values()),obj,COST_ABS) and math.isfinite(bound) and bound<=obj+COST_ABS,
                    f"Incorrect objective/bound {idx}")
            require(near(gap,max(0,(obj-bound)/max(abs(obj),1e-12)),1e-8),f"Incorrect relative gap {idx}")
            require(row["status"] in ("optimal_within_tolerance","time_limit") and gap<=0.005,
                    f"Unacceptably large solver gap or missing status {idx}: {gap}")
            if row["status"]=="optimal_within_tolerance":
                require(gap<=REL_GAP+1e-7,f"Optimal tolerance not satisfied {idx}")
            require(dims==tuple(int(row[f]) for f in ("variables","rows","binaries")),f"Wrong dimensions {idx}")
            for f in ("build_s","solve_s"):
                require(math.isfinite(float(row[f])) and float(row[f])>=0,f"Invalid timer {idx}")
            remaining=sum((c.a(g,"pMinUpTime")-c.a(g,"pInitialUpTime") if c.a(g,"pInitialCommitment") else
                          c.a(g,"pMinDownTime")-c.a(g,"pInitialDownTime"))>ABS for g in c.t)
            kept=set(w.kept)
            for f,i,g in domains(c):
                if i not in kept:continue
                j=solution_key(f,i,g)
                require(j not in stitched,f"Double-counted implemented state {j}")
                stitched[j]=x[j]
            real_cost=slice_cost(c,x,w.kept)
            accounted+=real_cost
            detail.append(dict(**row,implemented_cost=real_cost,lookahead_cost=obj-real_cost,
                               outstanding_obligations=remaining,max_violation=residual))
            stats.append(row)
        costs,residual,dims=audit(week,stitched,week.n[-1])
        total=sum(costs.values())
        require(near(total,accounted,COST_ABS),"Double-counted or missing implemented time cost")
        max_violation=max(max_violation,residual)
        summary=dict(case=case,objective=total,**costs,**metrics(week,stitched),
                     max_variables=max(int(r["variables"]) for r in stats),
                     max_rows=max(int(r["rows"]) for r in stats),
                     max_binaries=max(int(r["binaries"]) for r in stats),
                     total_build_s=sum(float(r["build_s"]) for r in stats),
                     total_solve_s=sum(float(r["solve_s"]) for r in stats),
                     max_window_gap=max(float(r["gap"]) for r in stats),
                     max_violation=max_violation)
        summaries.append(summary)
        cumulative=0.0
        for i in week.n:
            cumulative+=slice_cost(week,stitched,[i])
            def v(f,g=""):
                return stitched[solution_key(f,i,g)]
            avail=sum(week.q(i,g,"pMaxOutput") for g in week.g if week.a(g,"technology") in ("Solar","Wind"))
            weekly.append(dict(case=case,hour=int(i[1:]),demand=week.h(i,"pDemand"),wind_solar_available=avail,
                               thermal=sum(v("vOutput",g) for g in week.t),
                               nuclear=sum(v("vOutput",g) for g in week.t if week.a(g,"technology")=="Nuclear"),
                               wind=sum(v("vOutput",g) for g in week.g if week.a(g,"technology")=="Wind"),
                               solar=sum(v("vOutput",g) for g in week.g if week.a(g,"technology")=="Solar"),
                               other=sum(v("vOutput",g) for g in week.g if g not in week.t+week.e and
                                         week.a(g,"technology") not in ("Wind","Solar")),
                               discharge=sum(v("vOutput",g) for g in week.e),charge=sum(v("vCharge",g) for g in week.e),
                               ens=v("vUnservedPower"),cumulative_cost=cumulative,
                               **{f"s_{g}":v("vStorage",g) for g in week.e},
                               **{f"u_{g}":round(v("vCommitment",g)) for g in week.t}))
        print(f"{directory.name} {case}: implemented EUR {total:,.2f}; ENS {summary['ens_mwh']:,.2f} MWh; "
              f"peak {summary['max_variables']} variables; max residual {max_violation:.2g}")
    full,rolling=summaries
    bound=float(plan["full",1]["bound"])
    require(rolling["objective"]>=bound-COST_ABS,"Feasible rolling schedule beats certified full lower bound")
    for r in summaries:
        r["full_bound"]=bound
        r["excess_vs_full_incumbent_pct"]=100*(r["objective"]/full["objective"]-1)
        r["excess_vs_full_bound_pct"]=100*(r["objective"]/bound-1)
    write(directory/"summary.csv",summaries)
    write(directory/"window_metrics.csv",detail)
    write(directory/"weekly.csv",weekly)
    return full,rolling


def verify_all(directories):
    results=[verify(d) for d in directories]
    # Multiple globally valid UC incumbents are possible, and alternative near-optimal
    # window decisions can lead to different subsequent states. Compare certified
    # full-horizon intervals rather than demanding identical rolling trajectories.
    low=max(r[0]["full_bound"] for r in results)
    high=min(r[0]["objective"] for r in results)
    require(low<=high+COST_ABS,f"Full-horizon optimum intervals do not overlap: {low}, {high}")
    print("16G-ADV-R complete planned-window and implemented-week audits passed")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories",nargs="+",type=Path)
    verify_all(parser.parse_args().directories)
