"""Independent affine extensive-form reference and reproducible solution fixture."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys
from collections import defaultdict
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "python"))
from uc_reference import model as uc_model, solve
from sto_data import FIRST_STAGE, EXPECTED, studies, path_case, scoped, policy_key, summarize
from compare import empty_bundle, write_bundle, load_policy, digest

FIXTURE = HERE / "sto_reference_solutions"


def model(study, bundle, fixed=None):
    """Form the independent block matrix directly from the UC reference equations."""
    label = study.label
    for sc in study.paths:
        case = path_case(sc)
        block = empty_bundle()
        uc_model(case, block)
        for _, name, index, unit, kind, value in block["inputs"]:
            bundle["inputs"].append((label, name, scoped(sc, index), unit, kind, value))
        bundle["inputs"].append((label, "pObjectiveWeight", f"sc={sc}", "1", "number", study.weights[sc]))
        for _, name, index, unit, domain, lower, upper in block["variables"]:
            bundle["variables"].append((label, name, scoped(sc,index), unit, domain, lower, upper))
        for _, name, index, unit, sense, lower, upper, constant in block["rows"]:
            if sense != "min":
                bundle["rows"].append((label, name, scoped(sc,index), unit, sense, lower, upper, constant))
        for _, name, index, family, variable, coefficient in block["terms"]:
            if name == "eTotalCost":
                bundle["terms"].append((label, name, "-", family, scoped(sc,variable), study.weights[sc]*coefficient))
            else:
                bundle["terms"].append((label, name, scoped(sc,index), family, scoped(sc,variable), coefficient))
    bundle["rows"].append((label,"eTotalCost","-","EUR","min",None,None,0))
    anchor = study.paths[0]
    first_stage = [(name,index.removeprefix(f"sc={anchor}|")) for lab,name,index,*_ in bundle["variables"]
                   if lab==label and name in FIRST_STAGE and index.startswith(f"sc={anchor}|")]
    for sc in study.paths[1:] if study.shared else ():
        for name,index in first_stage:
            k = f"{scoped(sc,index)}|decision={name}"
            bundle["rows"].append((label,"eNonanticipativity",k,"1","constraint",0,0,0))
            bundle["terms"] += [(label,"eNonanticipativity",k,name,scoped(sc,index),1),
                                (label,"eNonanticipativity",k,name,scoped(anchor,index),-1)]
    if study.fixed:
        if fixed is None or set(fixed) != set(first_stage):
            raise ValueError("Incomplete expected-input reference policy")
        for name,index in first_stage:
            k = f"{scoped(anchor,index)}|decision={name}"
            value = fixed[name,index]
            bundle["rows"].append((label,"eFixedPolicy",k,"1","constraint",value,value,0))
            bundle["terms"].append((label,"eFixedPolicy",k,name,scoped(anchor,index),1))


def result(study,bundle,x):
    label = study.label
    units = {(name,index):unit for lab,name,index,unit,*_ in bundle["variables"] if lab==label}
    for (name,index),value in x.items():
        bundle["values"].append((label,name,index,units[name,index],value))
    activity = defaultdict(float)
    for lab,name,index,var,idx,coeff in bundle["terms"]:
        if lab==label:
            activity[name,index] += coeff*x[var,idx]
    objective = activity["eTotalCost","-"]
    bundle["results"].append((label,"optimal",objective))
    bundle["metrics"].append((label,"cost","expected_cost","-","EUR",objective))
    for lab,name,index,unit,sense,lb,ub,constant in bundle["rows"]:
        if lab==label and sense=="constraint":
            v=activity[name,index]+constant
            bundle["residuals"].append((label,name,index,unit,max(0,lb-v if lb is not None else 0,v-ub if ub is not None else 0)))


def export(directory, regenerate=False):
    policy = load_policy(HERE/"sto_policy.json")
    bundle=empty_bundle()
    bundle["provenance"]=[(p,digest(HERE.parent/p)) for p in policy["provenance_files"]]
    fixture=defaultdict(dict)
    if not regenerate:
        for study in studies():
            with (FIXTURE / f"{study.label}.csv").open(newline="",encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    if r["case_id"] != study.label:
                        raise ValueError(f"Unexpected fixture case {r['case_id']}")
                    fixture[r["case_id"]][r["name"],r["index"]]=float(r["value"])
    fixed=None
    for study in studies():
        model(study,bundle,fixed)
        if regenerate:
            x=solve(SimpleNamespace(label=study.label),bundle)
        else:
            x={(r[1],r[2]):fixture[study.label].get((r[1],r[2]),0.0)
               for r in bundle["variables"] if r[0]==study.label}
            if not set(fixture[study.label])<=set(x):
                raise ValueError(f"Unexpected fixture keys for {study.label}")
        result(study,bundle,x)
        if study.label=="EV":
            fixed=policy_key(x,EXPECTED)
    write_bundle(bundle,directory)
    print(summarize(directory))
    if regenerate:
        FIXTURE.mkdir(exist_ok=True)
        for study in studies():
            with (FIXTURE / f"{study.label}.csv").open("w",newline="",encoding="utf-8") as f:
                writer=csv.writer(f,lineterminator="\n")
                writer.writerow(["case_id","name","index","value"])
                writer.writerows(sorted((r[0],r[1],r[2],r[4]) for r in bundle["values"] if r[0]==study.label and r[4]!=0))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--regenerate",action="store_true")
    args=p.parse_args()
    export(args.output,args.regenerate)
