"""Solve full-week and rolling unit commitment using the Chapter 3 model."""
from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path

import pyomo.environ as pyo
from pyomo.contrib.appsi.base import TerminationCondition
from pyomo.contrib.appsi.solvers import Highs

from rolling_horizon_data import (REL_GAP,TIME_LIMIT, boundary_rows, carry,
                                  domains, load_week, solution_key, subcase, windows)
from unit_commitment import build_model

WINDOW_FIELDS=("case","window","start","end","implemented_end","target","status","objective","bound",
               "gap","variables","rows","binaries","build_s","solve_s")
VALUE_FIELDS=("case","window","name","n","g","value")
BOUNDARY_FIELDS=("case","window","g","field","value")


def solve_window(c, target):
    """Build a fresh window (same UC formulation), solve and retain bound and primal."""
    start=time.perf_counter()
    m=build_model(c,terminal_interval=target)
    built=time.perf_counter()
    s=Highs()
    s.config.load_solution=False
    s.highs_options.update(threads=1,random_seed=0,mip_rel_gap=REL_GAP,mip_abs_gap=1e-5,
                           time_limit=TIME_LIMIT)
    result=s.solve(m)
    if result.termination_condition not in (TerminationCondition.optimal,TerminationCondition.maxTimeLimit):
        raise RuntimeError(f"Window {c.n[0]}: {result.termination_condition}")
    if result.best_feasible_objective is None or result.best_objective_bound is None:
        raise RuntimeError(f"No feasible incumbent or bound for {c.n[0]}")
    s.load_vars()
    solved=time.perf_counter()
    objective=pyo.value(m.eTotalCost)
    bound=float(result.best_objective_bound)
    gap=max(0.0,(objective-bound)/max(abs(objective),1e-12))
    vars_=list(m.component_data_objects(pyo.Var,active=True))
    stats=("optimal_within_tolerance" if result.termination_condition==TerminationCondition.optimal else "time_limit",
           objective,bound,gap,len(vars_),sum(1 for _ in m.component_data_objects(pyo.Constraint,active=True)),
           sum(v.is_binary() for v in vars_),built-start,solved-built)
    x={solution_key(f,i,g): pyo.value(getattr(m,f)[i,g] if g else getattr(m,f)[i])
       for f,i,g in domains(c)}
    return x,stats


def run(output):
    """Export every planned value plus initial conditions, not only implemented results."""
    week=load_week()
    output.mkdir(parents=True,exist_ok=True)
    with ((output/"windows.csv").open("w",newline="") as fw,
          (output/"values.csv").open("w",newline="") as fv,
          (output/"boundaries.csv").open("w",newline="") as fb):
        w,v,b=(csv.writer(f,lineterminator="\n") for f in (fw,fv,fb))
        w.writerow(WINDOW_FIELDS);v.writerow(VALUE_FIELDS);b.writerow(BOUNDARY_FIELDS)
        for case in ("full","rolling"):
            assets=week.assets
            for k,window in enumerate(windows(case),1):
                c=subcase(week,window,assets)
                b.writerows((case,k,*r) for r in boundary_rows(c))
                x,stats=solve_window(c,window.target)
                w.writerow((case,k,window.start,window.end,window.implemented_end,window.target or "",*stats))
                v.writerows((case,k,f,i,g,x[solution_key(f,i,g)]) for f,i,g in domains(c))
                assets=carry(c,x,window.kept)
                print(f"Python RH {case}/{k}: EUR {stats[1]:,.2f}; gap {stats[3]:.4%}",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
