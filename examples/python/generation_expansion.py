"""Solve the same direct annual GEP cases as the JuMP implementation."""
from __future__ import annotations
import argparse
import csv
from pathlib import Path
import pyomo.environ as pyo
from pyomo.contrib.appsi.base import TerminationCondition
from pyomo.contrib.appsi.solvers import Highs
from gep_data import CASES, load_study


def build_model(s):
    """Return a direct MILP (or its continuous relaxation) with LP operations."""
    m = pyo.ConcreteModel()
    m.G = pyo.Set(initialize=list(s.assets), ordered=True)
    m.GN = pyo.Set(initialize=s.candidates, ordered=True)
    m.N = pyo.Set(dimen=2, initialize=list(s.states), ordered=True)
    m.vBuildGeneration = pyo.Var(m.GN, domain=pyo.Binary if s.binary else pyo.UnitInterval)
    if s.case == "no_build":
        for g in m.GN:
            m.vBuildGeneration[g].fix(0)
    m.vNewCapacity = pyo.Var(m.GN, domain=pyo.NonNegativeReals,
                             bounds=lambda _, g: (0, s.assets[g]["pMaxNewCapacity"]))
    m.vInstalledCapacity = pyo.Var(m.G, domain=pyo.NonNegativeReals)
    m.vOutput = pyo.Var(m.N, m.G, domain=pyo.NonNegativeReals)
    m.vUnservedPower = pyo.Var(m.N, domain=pyo.NonNegativeReals,
                               bounds=lambda _, sc, n: (0, s.states[sc, n]["pDemand"]))
    m.eCandidateBuild = pyo.Constraint(m.GN, rule=lambda m, g:
        m.vNewCapacity[g] == s.assets[g]["pMaxNewCapacity"] * m.vBuildGeneration[g])
    m.eCapacityCarryOver = pyo.Constraint(m.G, rule=lambda m, g:
        m.vInstalledCapacity[g] == s.assets[g]["pExistingPowerCapacity"] +
        (m.vNewCapacity[g] if g in m.GN else 0))
    m.eMaxOutput = pyo.Constraint(m.N, m.G, rule=lambda m, sc, n, g:
        m.vOutput[sc, n, g] <= s.availability[sc, n][g] * m.vInstalledCapacity[g])
    m.eBalance = pyo.Constraint(m.N, rule=lambda m, sc, n:
        sum(m.vOutput[sc, n, g] for g in m.G) + m.vUnservedPower[sc, n] == s.states[sc, n]["pDemand"])
    m.eTotalCost = pyo.Objective(expr=
        sum(s.assets[g]["pAnnualInvestmentCost"] * m.vNewCapacity[g] for g in m.GN) +
        sum(s.hours((sc, n)) * (sum(s.assets[g]["pVariableCost"] * m.vOutput[sc, n, g] for g in m.G)
                               + s.penalty * m.vUnservedPower[sc, n]) for sc, n in m.N))
    return m


def solve(m):
    solver = Highs()
    solver.config.time_limit = 120
    solver.config.load_solution = False
    solver.highs_options.update({"threads": 1, "mip_rel_gap": 0.0})
    result = solver.solve(m)
    if result.termination_condition != TerminationCondition.optimal:
        raise RuntimeError(f"GEP solve terminated: {result.termination_condition}")
    solver.load_vars()


def run(directory):
    directory.mkdir(parents=True, exist_ok=True)
    results, builds, dispatch = [], [], []
    for case in CASES:
        s = load_study(case)
        m = build_model(s)
        solve(m)
        val = pyo.value
        results.append((case, "optimal", val(m.eTotalCost)))
        builds.extend((case, g, val(m.vBuildGeneration[g]), val(m.vNewCapacity[g])) for g in m.GN)
        dispatch.extend((case, sc, n, val(m.vUnservedPower[sc, n]), *(val(m.vOutput[sc, n, g]) for g in m.G))
                        for sc, n in m.N)
        print(f"{case}: EUR {val(m.eTotalCost):,.6f}")
    for name, header, rows in (
        ("results", ["case_id", "status", "objective"], results),
        ("builds", ["case_id", "g", "fraction", "new_mw"], builds),
        ("dispatch", ["case_id", "sc", "n", "unserved_mw", *s.assets], dispatch),
    ):
        with (directory / (name + ".csv")).open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(header)
            w.writerows(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", type=Path)
    run(ap.parse_args().output)
