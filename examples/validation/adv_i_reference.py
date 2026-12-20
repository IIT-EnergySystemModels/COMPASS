"""Independent merit-order enumeration, primal audit and common-distribution policy evaluation."""
from __future__ import annotations
import argparse
import csv
from itertools import product
import json
import math
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"python"))
from multi_year_data import CASES, load_study

FIXTURE = Path(__file__).with_name("adv_i_reference_objectives.json")
MW_TOL = 1e-5
EUR_TOL = 0.15


def close(x,y,tol):
    if not math.isfinite(x) or abs(x-y)>tol:
        raise ValueError(f"Expected {y}, found {x} (tolerance {tol})")


def annual_cost(s,node,stock):
    """Dispatch the fixed stock independently in marginal cost order; return cost/ENS components."""
    capacity = {g:s.assets[g]["pExistingPowerCapacity"] for g in s.assets}
    for g,count in zip(s.candidates,stock):
        capacity[g] += count*s.assets[g]["pMaxNewCapacity"]
    investment = sum(capacity[g]*s.assets[g]["pAnnualInvestmentCost"] for g in s.candidates)
    order = sorted(s.assets,key=lambda g:s.assets[g]["pVariableCost"])
    fuel = ens = 0.0
    for k in s.states:
        if k[0] != node:
            continue
        left = s.demand[k]
        for g in order:
            take = min(left,capacity[g]*s.availability[k][g])
            fuel += s.hours[k]*take*s.assets[g]["pVariableCost"]
            left -= take
        ens += s.hours[k]*left
    return investment,fuel,ens*s.penalty,ens


def evaluate(s,stocks):
    """Evaluate a fixed policy on a specified distribution with fresh merit-order dispatch."""
    result = [0.0]*4
    for node,r in s.nodes.items():
        values=annual_cost(s,node,stocks[node])
        for i,v in enumerate(values):
            result[i]+=r.probability*(r.discount if i<3 else 1)*v
    return dict(zip(("investment","generation","shortage","ens_mwh"),result))


def optimum(s):
    """Enumerate eight root additions and eight additions in each second-year node.

    Each second-year decision is independent conditional on root stock. Enumerating
    the local options for each root yields the exact optimum without a MIP solver.
    """
    blocks=list(product((0,1),repeat=len(s.candidates)))
    stocks=list(product((0,1,2),repeat=len(s.candidates)))
    costs={h:{q:sum(annual_cost(s,h,q)[:3]) for q in (blocks if h=="Y1" else stocks)} for h in s.nodes}
    best=None
    for q in blocks:
        selected={"Y1":q}
        total=costs["Y1"][q]
        for h,r in s.nodes.items():
            if h=="Y1":
                continue
            alternatives=[tuple(a+b for a,b in zip(q,x)) for x in blocks]
            value,stock=min((costs[h][v],v) for v in alternatives)
            selected[h]=stock
            total+=r.probability*r.discount*value
        if best is None or total<best[0]:
            best=(total,selected)
    return best


def full_policy(s,stocks):
    if "Y2" in s.nodes:
        return {"Y1":stocks["Y1"],"Low":stocks["Y2"],"High":stocks["Y2"]}
    return stocks


def reference():
    full=load_study("both")
    rows={}
    for case in CASES:
        s=load_study(case)
        value,stocks=optimum(s)
        components=evaluate(s,stocks)
        tested=evaluate(full,full_policy(s,stocks))
        rows[case]={"objective":value,"stocks":stocks,**components,
                    "full_objective":sum(tested[k] for k in ("investment","generation","shortage")),
                    "full_ens_mwh":tested["ens_mwh"]}
    return rows


def read_index(directory,name,keys):
    with (directory/(name+".csv")).open(newline="",encoding="utf-8") as f:
        rows=list(csv.DictReader(f))
    result={tuple(r[k] for k in keys):r for r in rows}
    if len(rows)!=len(result):
        raise ValueError(f"Duplicate {name} keys")
    return result


def audit(directory,refs):
    """Validate complete domains, per-node capacity carry-over, dispatch and NPV."""
    results=read_index(directory,"results",("case_id",))
    builds=read_index(directory,"builds",("case_id","node","g"))
    dispatch=read_index(directory,"dispatch",("case_id","node","sc","n"))
    if set(results)!={(c,) for c in CASES}:
        raise ValueError("Missing or unexpected result cases")
    expected_builds=set(); expected_dispatch=set(); summary=[]
    full=load_study("both")
    for case in CASES:
        s=load_study(case); row=results[case,]
        if row["status"]!="optimal":
            raise ValueError(f"Invalid status {row}")
        nnode,nstate,ng,ncand=len(s.nodes),len(s.states),len(s.assets),len(s.candidates)
        for field,want in (("variables",nnode*(ng+2*ncand)+nstate*(ng+1)),
                           ("constraints",nnode*(ng+ncand)+nstate*(ng+1)),("binaries",nnode*ncand)):
            close(float(row[field]),want,0)
        for field in ("build_s","solve_s"):
            if not math.isfinite(float(row[field])) or float(row[field])<0:
                raise ValueError(f"Invalid time {field}: {row[field]}")
        stocks={}; caps={}; investment=fuel=shortage=ens=0.0
        for h,node in s.nodes.items():
            caps[h]={g:s.assets[g]["pExistingPowerCapacity"] for g in s.assets}
            counts=[]
            for g in s.candidates:
                key=case,h,g;expected_builds.add(key);r=builds[key]
                v=float(r["fraction"]); b=round(v); size=s.assets[g]["pMaxNewCapacity"]
                if b not in (0,1): raise ValueError(f"Invalid binary {key}: {v}")
                close(v,b,MW_TOL)
                prior=0 if node.parent=="-" else caps[node.parent][g]
                installed=prior+b*size
                close(float(r["new_mw"]),b*size,MW_TOL);close(float(r["installed_mw"]),installed,MW_TOL)
                caps[h][g]=installed;counts.append(round(installed/size))
                investment+=node.probability*node.discount*installed*s.assets[g]["pAnnualInvestmentCost"]
            stocks[h]=tuple(counts)
        for k in s.states:
            key=(case,*k);expected_dispatch.add(key);r=dispatch[key];h=k[0];node=s.nodes[h]
            u=float(r["unserved_mw"])
            if not math.isfinite(u) or not -MW_TOL<=u<=s.demand[k]+MW_TOL:
                raise ValueError(f"Invalid shortage {key}")
            output={g:float(r[g]) for g in s.assets}
            for g,p in output.items():
                if not math.isfinite(p) or not -MW_TOL<=p<=caps[h][g]*s.availability[k][g]+MW_TOL:
                    raise ValueError(f"Invalid output {key}/{g}: {p}")
            close(sum(output.values())+u,s.demand[k],MW_TOL)
            weight=node.probability*s.hours[k]
            fuel+=node.discount*weight*sum(output[g]*s.assets[g]["pVariableCost"] for g in s.assets)
            shortage+=node.discount*weight*u*s.penalty;ens+=weight*u
        value=float(row["objective"])
        close(investment+fuel+shortage,value,EUR_TOL)
        close(value,refs[case]["objective"],EUR_TOL)
        tested=evaluate(full,full_policy(s,stocks)); full_cost=sum(tested[k] for k in ("investment","generation","shortage"))
        if full_cost<refs["both"]["objective"]-EUR_TOL:
            raise ValueError("Fixed policy beats the fully stochastic optimum")
        summary.append({"case_id":case,"objective":value,"investment":investment,"generation":fuel,
            "shortage":shortage,"ens_mwh":ens,"full_objective":full_cost,"full_ens_mwh":tested["ens_mwh"],
            **{k:row[k] for k in ("variables","constraints","binaries","build_s","solve_s")}})
        print(f"{case}: NPV EUR {value:,.6f}; common-distribution EUR {full_cost:,.6f}")
    if set(builds)!=expected_builds or set(dispatch)!=expected_dispatch:
        raise ValueError("Unexpected decision/dispatch keys")
    with (directory/"summary.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(summary[0]),lineterminator="\n");w.writeheader();w.writerows(summary)
    return summary


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("directories",nargs="*",type=Path)
    ap.add_argument("--regenerate",action="store_true");args=ap.parse_args()
    refs=reference()
    if args.regenerate:
        FIXTURE.write_text(json.dumps(refs,indent=2)+"\n",encoding="utf-8")
    saved=json.loads(FIXTURE.read_text(encoding="utf-8"))
    for c in CASES:
        close(refs[c]["objective"],saved[c]["objective"],EUR_TOL)
        close(refs[c]["full_objective"],saved[c]["full_objective"],EUR_TOL)
    summaries=[audit(d,refs) for d in args.directories]
    if len(summaries)>1:
        for first,other in zip(summaries[0],summaries[1]):
            close(float(first["objective"]),float(other["objective"]),EUR_TOL)
    print("16G-ADV-I independent enumeration and requested solution audits passed")
