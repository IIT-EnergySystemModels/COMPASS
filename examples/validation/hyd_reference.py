"""Independent sparse affine matrix and reference objective checks for 16G-HYD.

The reference does not import either modelling implementation. Regeneration
requires SciPy; ordinary validation requires only the standard library.
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from collections import defaultdict
from types import SimpleNamespace
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"python"))
from hydro_data import CASES, VARIABLES, index, load_study
from compare import (SCHEMAS, MODEL_TABLES, empty_bundle, write_bundle, read_bundle,
                     load_policy, digest, validate_bundle, compare_tables, close, require)

FIXTURE=HERE/"hyd_reference_objectives.json"


def model(s,b):
    """Assemble equations independently as sparse coefficient triples."""
    label=s.label
    b["inputs"].extend(s.input_rows())
    def var(f,node,g=None,lb=0,ub=None):
        unit,axis=VARIABLES[f]
        k=f,index(node,axis,g)
        b["variables"].append((label,*k,unit,"continuous",lb,ub))
        return k
    def v(f,node,g=None):
        return f,index(node,VARIABLES[f][1],g)
    def row(f,idx,unit,entries,lb=None,ub=None,sense="constraint"):
        b["rows"].append((label,f,idx,unit,sense,lb,ub,0))
        terms=defaultdict(float)
        for key,coef in entries:
            terms[key]+=coef
        b["terms"].extend((label,f,idx,*k,c) for k,c in terms.items() if c)
    objective=[]
    for node in s.nodes:
        dt=s.duration[node]; weight=s.weights[node]; load=s.demand[node]
        unserved=var("vUnservedPower",node,ub=load)
        objective.append((unserved,weight*dt*s.shortage_cost))
        for g in s.g:
            output=var("vOutput",node,g,ub=s.maximum[node,g])
            objective.append((output,weight*dt*s.a(g,"pVariableCost")))
        for e in s.e:
            var("vCharge",node,e,ub=s.a(e,"pMaxCharge"))
            var("vStorage",node,e,lb=s.a(e,"pMinStorage"),ub=s.a(e,"pMaxStorage"))
            var("vSpillage",node,e,ub=s.inflow[node,e])
        row("eBalance",index(node),"MW",[(unserved,1)]+[(v("vOutput",node,g),1) for g in s.g]+
            [(v("vCharge",node,e),-1) for e in s.e],load,load)
        for e in s.e:
            terms=[(v("vStorage",node,e),1),(v("vCharge",node,e),-dt*s.a(e,"pChargeEfficiency")),
                   (v("vOutput",node,e),dt/s.a(e,"pDischargeEfficiency")),(v("vSpillage",node,e),1)]
            rhs=s.inflow[node,e]
            prev=s.previous[node]
            if prev is None:
                rhs+=s.a(e,"pInitialStorage")
            else:
                terms.append((v("vStorage",prev,e),-1))
            row("eESSInventory",index(node,"e",e),"MWh",terms,rhs,rhs)
        for e in s.pump:
            row("eStoragePowerShare",index(node,"e",e),"1",
                [(v("vCharge",node,e),1/s.a(e,"pMaxCharge")),(v("vOutput",node,e),1/s.maximum[node,e])],ub=1)
        if s.reservoir:
            a=s.reservoir; r=a["r"]; g=a["g"]
            vol=var("vReservoirVolume",node,r,lb=a["pMinReservoirVolume"],ub=a["pMaxReservoirVolume"])
            release=var("vWaterRelease",node,r)
            spill=var("vWaterSpillage",node,r,ub=s.water_inflow[node,r])
            entries=[(vol,1),(release,1),(spill,1)]
            rhs=s.water_inflow[node,r]
            if s.previous[node] is None:
                rhs+=a["pInitialReservoirVolume"]
            else:
                entries.append((v("vReservoirVolume",s.previous[node],r),-1))
            row("eWaterBalance",index(node,"r",r),"hm3",entries,rhs,rhs)
            row("eHydroProduction",index(node,"g",g),"MWh",
                [(v("vOutput",node,g),dt),(release,-a["pHydroConversion"])],0,0)
            if node[1]=="n168":
                target=a["pTerminalReservoirVolume"]
                row("eReservoirTerminal",index(node,"r",r),"hm3",[(vol,1)],target,target)
    for node,e in s.terminal:
        target=s.a(e,"pTerminalStorage")
        row("eStorageTerminal",index(node,"e",e),"MWh",[(v("vStorage",node,e),1)],target,target)
    row("eTotalCost","-","EUR",objective,sense="min")


def solve(s,b):
    """Solve an independently assembled LP and return objective and initial-water dual."""
    import numpy as np
    from scipy.optimize import linprog
    from scipy.sparse import coo_matrix
    variables=b["variables"]; rows=b["rows"]
    vi={r[1:3]:i for i,r in enumerate(variables)}
    eq=[r for r in rows if r[4]=="constraint" and r[5]==r[6]]
    upper=[r for r in rows if r[4]=="constraint" and r[5] is None]
    if len(rows)!=len(eq)+len(upper)+1:
        raise ValueError("Unexpected reference row sense")
    ei={r[1:3]:i for i,r in enumerate(eq)}; ui={r[1:3]:i for i,r in enumerate(upper)}
    ee,eu=[],[]; obj=np.zeros(len(variables))
    for _,name,idx,f,k,coef in b["terms"]:
        j=vi[f,k]
        if name=="eTotalCost": obj[j]=coef
        elif (name,idx) in ei: ee.append((ei[name,idx],j,coef))
        else: eu.append((ui[name,idx],j,coef))
    def matrix(terms,count):
        i,j,v=zip(*terms)
        return coo_matrix((v,(i,j)),shape=(count,len(variables))).tocsc()
    solution=linprog(obj,A_eq=matrix(ee,len(eq)),b_eq=[r[5] for r in eq],
                    A_ub=matrix(eu,len(upper)),b_ub=[r[6] for r in upper],
                    bounds=[r[5:7] for r in variables],method="highs")
    if not solution.success:
        raise RuntimeError(solution.message)
    values={k:float(solution.x[j]) for k,j in vi.items()}
    dual=None
    if s.label=="cyclic":
        dual=float(solution.eqlin.marginals[ei["eESSInventory","sc=WS029|n=n001|e=StorageHydro"]])
    if s.label=="physical_cyclic":
        dual=float(solution.eqlin.marginals[ei["eWaterBalance","sc=WS029|n=n001|r=StorageHydroReservoir"]])
    return {"objective_eur":float(solution.fun),"variables":len(variables),
            "constraint_rows":len(rows)-1,
            "expected_unserved_mwh":sum(s.weights[node]*s.duration[node]*values["vUnservedPower",index(node)] for node in s.nodes),
            "initial_inventory_marginal_cost":dual}


def policy():
    return load_policy(HERE/"hyd_policy.json")


def reference():
    b=empty_bundle()
    p=policy()
    b["provenance"]=[(f,digest(HERE.parent/f)) for f in p["provenance_files"]]
    for label in CASES:
        model(load_study(label),b)
    return b


def regenerate():
    metrics={}
    for label in CASES:
        s=load_study(label)
        b=empty_bundle(); model(s,b)
        metrics[label]=solve(s,b)
        print(label,metrics[label])
    FIXTURE.write_text(json.dumps(metrics,indent=2)+"\n")
    print("Wrote",FIXTURE)


def check(paths):
    p=policy(); fixture=json.loads(FIXTURE.read_text())
    # Reconstruct the independently specified model in the common CSV schema.
    raw=reference()
    expected={t:{tuple(str(x) for x in r[:SCHEMAS[t][1]]):
                  dict(zip(SCHEMAS[t][0].split(),("" if x is None else str(x) for x in r)))
                  for r in raw[t]} for t in SCHEMAS}
    actuals=[]
    for path in paths:
        actual=read_bundle(path)
        validate_bundle(actual,p)
        view=lambda b:{t:b[t] if t in MODEL_TABLES else {} for t in SCHEMAS}
        compare_tables(view(expected),view(actual),p,f"{path} independent model")
        costs={case:float(actual["results"][case,]["objective"]) for case in CASES}
        for case in CASES:
            f=fixture[case]
            close(costs[case],f["objective_eur"],p["tolerances"]["cost_abs"],p["tolerances"]["cost_rel"],case)
            require(sum(k[0]==case for k in actual["variables"])==f["variables"],f"{case}: variable count")
            require(sum(k[0]==case for k in actual["rows"])-1==f["constraint_rows"],f"{case}: row count")
            study=load_study(case)
            ens=sum(study.weights[i]*study.duration[i]*float(actual["values"][case,"vUnservedPower",index(i)]["value"]) for i in study.nodes)
            close(ens,f["expected_unserved_mwh"],p["tolerances"]["physical_abs"],0,f"{case}: ENS")
        marginal=float(actual["metrics"]["cyclic","invariant","initial_inventory_marginal_cost","-"]["value"])
        close(marginal,fixture["cyclic"]["initial_inventory_marginal_cost"],p["tolerances"]["physical_abs"],0,"initial inventory LP dual")
        close(costs["extra_initial"]-costs["cyclic"],marginal,0.01,0,"1 MWh perturbation vs LP dual")
        physical=float(actual["metrics"]["physical_cyclic","invariant","initial_reservoir_marginal_cost","-"]["value"])
        close(physical,fixture["physical_cyclic"]["initial_inventory_marginal_cost"],0.001,0,"physical volume LP dual")
        close(physical/load_study("physical_cyclic").reservoir["pHydroConversion"],marginal,0.001,0,"physical dual conversion")
        close(costs["physical_cyclic"],costs["cyclic"],0.01,0,"equivalent physical volume objective")
        require(costs["free_hydro"]<=costs["cyclic"]+0.01,"Free terminal policy cannot increase optimum")
        require(costs["perfect_info"]<=costs["tree"]+0.01,"Information bound failed")
        require(costs["extra_initial"]<=costs["cyclic"]+0.01,"Selected initial-inventory sensitivity failed")
        actuals.append(actual)
        print(f"{path}: six cases, actual coefficients, objectives and full feasibility verified")
    for other in actuals[1:]:
        compare_tables(actuals[0],other,p,"direct cross-language comparison")
    print(f"{len(actuals)} solver bundle(s); 16G-HYD validation passed")


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("bundles",type=Path,nargs="*")
    ap.add_argument("--regenerate",action="store_true")
    args=ap.parse_args()
    if args.regenerate: regenerate()
    elif args.bundles: check(args.bundles)
    else: ap.error("Supply bundle paths or --regenerate")
