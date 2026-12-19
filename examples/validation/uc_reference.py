"""Independent affine-row reference for Chapter 3; solve only when regenerating fixture.

The reference is built directly from the mathematical equations, not extracted from
Pyomo or JuMP. The saved feasible optimum is generated with scipy.optimize.milp.
CI needs only the Python standard library to verify the fixture and both bundles.
"""
from __future__ import annotations
import argparse
import csv
import json
import sys
from pathlib import Path
from collections import defaultdict

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "python"))
from uc_data import CASES, ROWS, VARIABLES, cost_components, key, load_case
from compare import digest, empty_bundle, load_policy, write_bundle

FIXTURE = HERE / "uc_reference_solution.csv"


def model(c, bundle):
    label = c.label
    bundle["inputs"].extend(c.input_rows())
    a, h, q, n, t, g, e, gu = c.a, c.h, c.q, c.n, c.t, c.g, c.e, c.gu
    start = c.hours
    cost = defaultdict(float)
    def v(name, i, j=None):
        unit, axis = VARIABLES[name]
        return name, key(axis, i if j is None else (i, j))
    def variable(name, i, j=None, lb=0, ub=None, binary=False):
        k = v(name, i, j)
        bundle["variables"].append((label, *k, VARIABLES[name][0],
                                    "binary" if binary else "continuous", lb, 1 if binary else ub))
        return k
    def row(name, i, j, entries, lb=None, ub=None):
        unit, axis = ROWS[name]
        idx = key(axis, i if j is None else (i, j))
        bundle["rows"].append((label, name, idx, unit, "constraint", lb, ub, 0))
        terms = defaultdict(float)
        for var, coeff in entries:
            terms[var] += coeff
        for var, coeff in terms.items():
            if coeff:
                bundle["terms"].append((label, name, idx, *var, coeff))
    for k, i in enumerate(n):
        prev = n[k-1] if k else None
        dur = h(i, "pDuration")
        cost[variable("vUnservedPower", i, ub=h(i, "pDemand"))] = dur*h(i,"pUnservedEnergyCost")
        for j in g:
            cost[variable("vOutput", i, j)] = dur*a(j,"pVariableCost")
        for j in t:
            variable("vOutputAboveMin", i, j)
            cost[variable("vCommitment", i, j, binary=True)] = dur*a(j,"pFixedCost")
            cost[variable("vStartup", i, j, binary=True)] = a(j,"pStartupCost")
            cost[variable("vShutdown", i, j, binary=True)] = a(j,"pShutdownCost")
        for j in gu:
            variable("vReserveUp", i, j)
            variable("vReserveDown", i, j)
        for j in e:
            variable("vCharge", i, j, ub=a(j,"pMaxCharge"))
            variable("vStorage", i, j, lb=a(j,"pMinStorage"), ub=a(j,"pMaxStorage"))
            variable("vSpillage", i, j, ub=q(i,j,"pEnergyInflow"))
            if j in c.pump:
                variable("vStorageMode", i, j, binary=True)
        demand = h(i, "pDemand")
        row("eBalance", i, None, [(v("vOutput",i,j),1) for j in g] +
            [(v("vCharge",i,j),-1) for j in e] + [(v("vUnservedPower",i),1)], demand, demand)
        for j in set(g)-set(t):
            row("eMaxOutput", i, j, [(v("vOutput",i,j),1)], ub=q(i,j,"pMaxOutput"))
        for j in t:
            gp, p, uc, su, sd = (v(name,i,j) for name in
                ("vOutput","vOutputAboveMin","vCommitment","vStartup","vShutdown"))
            row("eTotalOutput", i,j,[(gp,1),(uc,-a(j,"pMinOutput")),(p,-1)],0,0)
            head = [(p,1),(uc,a(j,"pMinOutput")-q(i,j,"pMaxOutput"))]
            if j in gu: head.append((v("vReserveUp",i,j),1))
            row("eMaxOutput2ndBlock", i,j,head,ub=0)
            entries = [(uc,1),(su,-1),(sd,1)]
            initial = a(j,"pInitialCommitment")
            if prev: entries.append((v("vCommitment",prev,j),-1))
            rhs = 0 if prev else initial
            row("eUCStrShut", i,j,entries,rhs,rhs)
            row("eStartupShutdownExclusive",i,j,[(su,1),(sd,1)],ub=1)
            ru, rd = a(j,"pRampUp"), a(j,"pRampDown")
            cap, output0 = a(j,"pExistingPowerCapacity"), a(j,"pInitialOutput")
            if ru is not None:
                entries = [(gp,1),(su,-cap)]
                if prev: entries += [(v("vOutput",prev,j),-1),(v("vCommitment",prev,j),-dur*ru)]
                row("eRampUp",i,j,entries,ub=0 if prev else output0+dur*ru*initial)
            if rd is not None:
                entries = [(gp,-1),(uc,-dur*rd),(sd,-cap)]
                if prev: entries.append((v("vOutput",prev,j),1))
                row("eRampDw",i,j,entries,ub=0 if prev else -output0)
            for name, event, length, coeff, upper in (
                    ("eMinUpTime","vStartup",a(j,"pMinUpTime"),-1,0),
                    ("eMinDownTime","vShutdown",a(j,"pMinDownTime"),1,1)):
                if length > 0:
                    row(name,i,j,[(uc,coeff)]+[(v(event,k,j),1) for k in n
                        if 0 <= start[i]-start[k] < length],ub=upper)
            remaining = (a(j,"pMinUpTime")-a(j,"pInitialUpTime") if initial else
                         a(j,"pMinDownTime")-a(j,"pInitialDownTime"))
            if start[i] < remaining:
                row("eInitialCommitment",i,j,[(uc,1)],initial,initial)
        for j in gu:
            row("eMinOutput2ndBlock",i,j,[(v("vReserveDown",i,j),1),
                (v("vOutputAboveMin",i,j),-1)],ub=0)
            for name, var, rate in (("eReserveRampUp","vReserveUp","pRampUp"),
                                    ("eReserveRampDown","vReserveDown","pRampDown")):
                row(name,i,j,[(v(var,i,j),1),(v("vCommitment",i,j),
                    -h(i,"pReserveActivationTime")*a(j,rate))],ub=0)
        for name, var, field in (("eOperReserveUp","vReserveUp","pOperReserveUp"),
                                  ("eOperReserveDw","vReserveDown","pOperReserveDw")):
            row(name,i,None,[(v(var,i,j),1) for j in gu],lb=h(i,field))
        for j in e:
            entries = [(v("vStorage",i,j),1),(v("vCharge",i,j),-dur*a(j,"pChargeEfficiency")),
                       (v("vOutput",i,j),dur/a(j,"pDischargeEfficiency")),(v("vSpillage",i,j),1)]
            rhs = q(i,j,"pEnergyInflow")
            if prev: entries.append((v("vStorage",prev,j),-1))
            else: rhs += a(j,"pInitialStorage")
            row("eESSInventory",i,j,entries,rhs,rhs)
            if j in c.pump:
                row("eChargeMode",i,j,[(v("vCharge",i,j),1),(v("vStorageMode",i,j),-a(j,"pMaxCharge"))],ub=0)
                cap = q(i,j,"pMaxOutput")
                row("eDischargeMode",i,j,[(v("vOutput",i,j),1),(v("vStorageMode",i,j),cap)],ub=cap)
    for j in e:
        target = a(j,"pTerminalStorage")
        row("eStorageTerminal",j,None,[(v("vStorage",n[-1],j),1)],target,target)
    bundle["rows"].append((label,"eTotalCost","-","EUR","min",None,None,0))
    for var, coefficient in cost.items():
        if coefficient:
            bundle["terms"].append((label,"eTotalCost","-",*var,coefficient))


def solve(c, bundle):
    """Independent sparse MILP assembly; SciPy is used only to regenerate fixture."""
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import coo_matrix
    vars = [r for r in bundle["variables"] if r[0] == c.label]
    rows = [r for r in bundle["rows"] if r[0] == c.label and r[4] == "constraint"]
    vi = {r[1:3]: i for i,r in enumerate(vars)}
    ri = {r[1:3]: i for i,r in enumerate(rows)}
    obj = np.zeros(len(vars)); ii=[]; jj=[]; vv=[]
    for label, name, idx, var, vidx, coeff in bundle["terms"]:
        if label != c.label: continue
        j = vi[var,vidx]
        if name == "eTotalCost": obj[j] = coeff
        else: ii.append(ri[name,idx]); jj.append(j); vv.append(coeff)
    matrix = coo_matrix((vv,(ii,jj)),shape=(len(rows),len(vars))).tocsc()
    def bounds(recs, lo, hi):
        return ([float("-inf") if r[lo] is None else r[lo] for r in recs],
                [float("inf") if r[hi] is None else r[hi] for r in recs])
    result = milp(obj, integrality=np.array([int(r[4]=="binary") for r in vars]),
                  bounds=Bounds(*bounds(vars,5,6)), constraints=LinearConstraint(matrix,*bounds(rows,5,6)),
                  options={"mip_rel_gap":0})
    if not result.success:
        raise RuntimeError(result.message)
    print(f"{c.label}: {len(vars)} variables, {len(rows)} rows, EUR {result.fun:.8f}; gap {result.mip_gap}")
    return {k:float(result.x[j]) for k,j in vi.items()}


def result(c,bundle,x):
    label = c.label
    for (name,idx), value in x.items():
        bundle["values"].append((label,name,idx,VARIABLES[name][0],value))
    contributions = defaultdict(float)
    for lab, name,idx,var,vidx,coefficient in bundle["terms"]:
        if lab == label: contributions[name,idx] += coefficient*x[var,vidx]
    objective = contributions["eTotalCost","-"]
    bundle["results"].append((label,"optimal",objective))
    for lab,name,idx,unit,sense,lb,ub,constant in bundle["rows"]:
        if lab == label and sense=="constraint":
            z=contributions[name,idx]+constant
            bundle["residuals"].append((label,name,idx,unit,max(0, lb-z if lb is not None else 0,
                                                                z-ub if ub is not None else 0)))
    for name, value in cost_components(c,x).items():
        bundle["metrics"].append((label,"cost",name,"-","EUR",value))


def export(directory, regenerate=False):
    policy = load_policy(HERE/"uc_policy.json")
    bundle=empty_bundle()
    root=HERE.parent
    bundle["provenance"]=[(p,digest(root/p)) for p in policy["provenance_files"]]
    fixture=defaultdict(dict)
    if not regenerate:
        with FIXTURE.open(newline="") as f:
            for r in csv.DictReader(f): fixture[r["case_id"]][r["name"],r["index"]]=float(r["value"])
    for label in CASES:
        c=load_case(label)
        model(c,bundle)
        x=solve(c,bundle) if regenerate else {
            (r[1],r[2]):fixture[label].get((r[1],r[2]),0.0)
            for r in bundle["variables"] if r[0]==label}
        if not regenerate and not set(fixture[label]) <= set(x):
            raise ValueError(f"Unexpected fixture keys for {label}")
        result(c,bundle,x)
    costs={r[0]:r[2] for r in bundle["results"]}
    if abs(costs["hand"]-306)>1e-6 or costs["base"]<costs["no_reserve"]-1e-6:
        raise ValueError(f"Hand cost or reserve relaxation failed: {costs}")
    print(costs)
    write_bundle(bundle,directory)
    if regenerate:
        with FIXTURE.open("w",newline="") as f:
            writer=csv.writer(f,lineterminator="\n")
            writer.writerow(["case_id","name","index","value"])
            writer.writerows(sorted((r[0],r[1],r[2],r[4]) for r in bundle["values"] if r[4] != 0))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--regenerate",action="store_true")
    args=p.parse_args()
    export(args.output,args.regenerate)
