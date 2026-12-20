"""Optional independent sparse MILP cross-check (requires SciPy, not used by book CI)."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import time
import warnings

from adv_r_reference import independent_bundle, verify
from rolling_horizon_data import (REL_GAP,TIME_LIMIT,boundary_rows,carry,domains,load_week,solution_key,subcase,windows)


def solve(c,target):
    import numpy as np
    from scipy.optimize import Bounds,LinearConstraint,milp
    from scipy.sparse import coo_matrix

    start=time.perf_counter()
    b=independent_bundle(c,target)
    variables=b["variables"]
    rows=[r for r in b["rows"] if r[4]=="constraint"]
    vi={r[1:3]:i for i,r in enumerate(variables)}
    ri={r[1:3]:i for i,r in enumerate(rows)}
    obj=np.zeros(len(variables)); ii=[];jj=[];vv=[]
    for _,family,idx,var,k,coef in b["terms"]:
        j=vi[var,k]
        if family=="eTotalCost":
            obj[j]=coef
        else:
            ii.append(ri[family,idx]);jj.append(j);vv.append(coef)
    mat=coo_matrix((vv,(ii,jj)),shape=(len(rows),len(variables))).tocsc()
    def bounds(records,lo,hi):
        return ([float("-inf") if r[lo] is None else r[lo] for r in records],
                [float("inf") if r[hi] is None else r[hi] for r in records])
    built=time.perf_counter()
    with warnings.catch_warnings():
        # SciPy forwards the HiGHS-specific one-thread and seed options.
        warnings.filterwarnings("ignore",message="Unrecognized options detected")
        r=milp(obj,integrality=np.array([int(v[4]=="binary") for v in variables]),
               bounds=Bounds(*bounds(variables,5,6)),constraints=LinearConstraint(mat,*bounds(rows,5,6)),
               options={"mip_rel_gap":REL_GAP,"time_limit":TIME_LIMIT,"threads":1,"random_seed":0})
    if r.x is None or r.status not in (0,1):
        raise RuntimeError(r.message)
    stats=("optimal_within_tolerance" if r.status==0 else "time_limit",r.fun,r.mip_dual_bound,r.mip_gap,
           len(variables),len(rows),sum(v[4]=="binary" for v in variables),built-start,time.perf_counter()-built)
    return {k:float(r.x[j]) for k,j in vi.items()},stats


def run(output):
    output.mkdir(parents=True,exist_ok=True)
    week=load_week()
    with ((output/"windows.csv").open("w",newline="") as fw,
          (output/"values.csv").open("w",newline="") as fv,
          (output/"boundaries.csv").open("w",newline="") as fb):
        w,v,b=(csv.writer(f,lineterminator="\n") for f in (fw,fv,fb))
        w.writerow("case,window,start,end,implemented_end,target,status,objective,bound,gap,variables,rows,binaries,build_s,solve_s".split(","))
        v.writerow("case,window,name,n,g,value".split(","))
        b.writerow("case,window,g,field,value".split(","))
        for case in ("full","rolling"):
            assets=week.assets
            for k,window in enumerate(windows(case),1):
                c=subcase(week,window,assets)
                b.writerows((case,k,*r) for r in boundary_rows(c))
                x,stats=solve(c,window.target)
                w.writerow((case,k,window.start,window.end,window.implemented_end,window.target or "",*stats))
                v.writerows((case,k,f,i,g,x[solution_key(f,i,g)]) for f,i,g in domains(c))
                assets=carry(c,x,window.kept)
                print(f"SciPy {case}/{k}: EUR {stats[1]:,.2f}; gap {stats[3]:.4%}",flush=True)
    verify(output)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
