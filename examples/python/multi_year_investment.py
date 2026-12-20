"""Two-year generation expansion with distinct pathway and weather information."""
from __future__ import annotations
import argparse
import csv
from pathlib import Path
from time import perf_counter
import pyomo.environ as pyo
from pyomo.contrib.appsi.base import TerminationCondition
from pyomo.contrib.appsi.solvers import Highs
from multi_year_data import CASES, load_study


def build_model(s):
    """Build a node-indexed MILP; one investment per candidate per year/node."""
    m = pyo.ConcreteModel()
    m.H = pyo.Set(initialize=list(s.nodes), ordered=True)
    m.G = pyo.Set(initialize=list(s.assets), ordered=True)
    m.GN = pyo.Set(initialize=s.candidates, ordered=True)
    m.N = pyo.Set(dimen=3, initialize=s.states, ordered=True)
    m.vBuildGeneration = pyo.Var(m.H, m.GN, domain=pyo.Binary)
    m.vNewCapacity = pyo.Var(m.H, m.GN, domain=pyo.NonNegativeReals)
    m.vInstalledCapacity = pyo.Var(m.H, m.G, domain=pyo.NonNegativeReals)
    m.vOutput = pyo.Var(m.N, m.G, domain=pyo.NonNegativeReals)
    m.vUnservedPower = pyo.Var(m.N, domain=pyo.NonNegativeReals,
        bounds=lambda _, h, sc, n: (0, s.demand[h,sc,n]))
    m.eCandidateBuild = pyo.Constraint(m.H,m.GN,rule=lambda m,h,g:
        m.vNewCapacity[h,g] == s.assets[g]["pMaxNewCapacity"]*m.vBuildGeneration[h,g])
    m.eCapacityCarryOver = pyo.Constraint(m.H,m.G,rule=lambda m,h,g:
        m.vInstalledCapacity[h,g] == (s.assets[g]["pExistingPowerCapacity"] if s.nodes[h].parent == "-"
            else m.vInstalledCapacity[s.nodes[h].parent,g]) + (m.vNewCapacity[h,g] if g in m.GN else 0))
    m.eMaxOutput = pyo.Constraint(m.N,m.G,rule=lambda m,h,sc,n,g:
        m.vOutput[h,sc,n,g] <= s.availability[h,sc,n][g]*m.vInstalledCapacity[h,g])
    m.eBalance = pyo.Constraint(m.N,rule=lambda m,h,sc,n:
        sum(m.vOutput[h,sc,n,g] for g in m.G)+m.vUnservedPower[h,sc,n] == s.demand[h,sc,n])
    m.eTotalCost = pyo.Objective(expr=
        sum(s.nodes[h].probability*s.nodes[h].discount*sum(
            s.assets[g]["pAnnualInvestmentCost"]*m.vInstalledCapacity[h,g] for g in m.GN) for h in m.H)
        +sum(s.nodes[h].probability*s.nodes[h].discount*s.hours[h,sc,n]*(
            sum(s.assets[g]["pVariableCost"]*m.vOutput[h,sc,n,g] for g in m.G)
            +s.penalty*m.vUnservedPower[h,sc,n]) for h,sc,n in m.N))
    return m


def solve(m):
    """Require proven optimality before returning any decision values."""
    solver = Highs()
    solver.config.time_limit = 120
    solver.config.load_solution = False
    solver.highs_options.update({"threads":1,"random_seed":0,"mip_rel_gap":0.0})
    r = solver.solve(m)
    if r.termination_condition != TerminationCondition.optimal:
        raise RuntimeError(f"Multi-year solve terminated: {r.termination_condition}")
    solver.load_vars()


def run(directory):
    """Warm up once, then export full keyed primal results and separate timings."""
    directory.mkdir(parents=True,exist_ok=True)
    solve(build_model(load_study("det")))
    results, builds, dispatch = [], [], []
    for case in CASES:
        s = load_study(case)
        t = perf_counter(); m = build_model(s); built = perf_counter()
        solve(m); solved = perf_counter()
        val = pyo.value
        results.append((case,"optimal",val(m.eTotalCost),sum(1 for _ in m.component_data_objects(pyo.Var,active=True)),
            sum(1 for _ in m.component_data_objects(pyo.Constraint,active=True)),
            len(m.H)*len(m.GN),built-t,solved-built))
        builds.extend((case,h,g,val(m.vBuildGeneration[h,g]),val(m.vNewCapacity[h,g]),
            val(m.vInstalledCapacity[h,g])) for h in m.H for g in m.GN)
        dispatch.extend((case,h,sc,n,val(m.vUnservedPower[h,sc,n]),
            *(val(m.vOutput[h,sc,n,g]) for g in m.G)) for h,sc,n in m.N)
        print(f"{case}: EUR {val(m.eTotalCost):,.6f}")
    for name,header,rows in (
        ("results",["case_id","status","objective","variables","constraints","binaries","build_s","solve_s"],results),
        ("builds",["case_id","node","g","fraction","new_mw","installed_mw"],builds),
        ("dispatch",["case_id","node","sc","n","unserved_mw",*s.assets],dispatch),
    ):
        with (directory/(name+".csv")).open("w",newline="",encoding="utf-8") as f:
            w=csv.writer(f,lineterminator="\n"); w.writerow(header); w.writerows(rows)


if __name__ == "__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output",type=Path)
    run(ap.parse_args().output)
