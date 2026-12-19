"""Export the 16G-ED Pyomo model before solve and its result after solve.

The contract uses explicit indexed names, not solver row numbers. The
exporter rejects unexpected model components instead of silently omitting them.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pyomo.environ as pyo
from pyomo.repn.standard_repn import generate_standard_repn

from dispatch_model import DATA, build_model, load_case, solve_model, suite

VALIDATION = Path(__file__).resolve().parents[1] / "validation"
sys.path.insert(0, str(VALIDATION))
from compare import digest, empty_bundle, index, load_policy, require, write_bundle


def snapshot(bundle, label, case, model):
    """Extract actual Pyomo sets, parameters, variable domains, rows and coefficients."""
    n = index(n=case.n)
    bundle["inputs"].extend([
        (label, "sc", "-", "1", "text", case.sc),
        (label, "n", "-", "1", "text", case.n),
        (label, "pDemand", n, "MW", "number", pyo.value(model.pDemand[case.n])),
        (label, "pDuration", n, "h", "number", pyo.value(model.pDuration[case.n])),
    ])
    tech = {g.name: g.technology for g in case.generators}
    for asset in model.g:
        g = index(g=asset)
        bundle["inputs"].extend([
            (label, "pMaxOutput", g, "MW", "number", pyo.value(model.pMaxOutput[asset])),
            (label, "pVariableCost", g, "EUR/MWh", "number", pyo.value(model.pVariableCost[asset])),
            (label, "technology", g, "1", "text" if tech[asset] else "missing", tech[asset]),
        ])
    require(list(model.n) == [case.n], "unexpected interval domain")
    variables = {}
    for var in model.component_data_objects(pyo.Var, active=True):
        require(var.parent_component() is model.vOutput and not var.fixed, "unexpected or fixed variable")
        i, g = var.index()
        key = index(n=i, g=g)
        domain = "binary" if var.is_binary() else "integer" if var.is_integer() else "continuous"
        require(var.is_binary() or var.is_integer() or var.is_continuous(), "unsupported variable domain")
        variables[id(var)] = key
        bundle["variables"].append((label, "vOutput", key, "MW", domain, var.lb, var.ub))
    rows = []
    for row in model.component_data_objects(pyo.Constraint, active=True):
        if row.parent_component() is model.eBalance:
            name, key = "eBalance", index(n=row.index())
        elif row.parent_component() is model.eMaxOutput:
            i, g = row.index()
            name, key = "eMaxOutput", index(n=i, g=g)
        else:
            raise ValueError(f"unexpected constraint {row.name}")
        rep = generate_standard_repn(row.body)
        require(rep.is_linear(), f"{row.name}: nonlinear row unsupported")
        lower = pyo.value(row.lower) if row.lower is not None else None
        upper = pyo.value(row.upper) if row.upper is not None else None
        # Normalize constants into bounds, as JuMP does.
        lower = lower - rep.constant if lower is not None else None
        upper = upper - rep.constant if upper is not None else None
        bundle["rows"].append((label, name, key, "MW", "constraint", lower, upper, 0))
        rows.append((name, key, row))
        for var, a in zip(rep.linear_vars, rep.linear_coefs):
            if a != 0:
                bundle["terms"].append((label, name, key, "vOutput", variables[id(var)], a))
    objective, = model.component_data_objects(pyo.Objective, active=True)
    require(objective is model.eTotalCost, "unexpected objective")
    rep = generate_standard_repn(objective.expr)
    require(rep.is_linear(), "nonlinear objective unsupported")
    sense = "min" if objective.sense == pyo.minimize else "max"
    bundle["rows"].append((label, "eTotalCost", "-", "EUR", sense, None, None, rep.constant))
    for var, a in zip(rep.linear_vars, rep.linear_coefs):
        if a != 0:
            bundle["terms"].append((label, "eTotalCost", "-", "vOutput", variables[id(var)], a))
    return rows


def export(output):
    """Solve and export all eight cases using the recorded model instances."""
    policy = load_policy(VALIDATION / "ed_policy.json")
    bundle = empty_bundle()
    root = DATA.parents[1]
    bundle["provenance"] = [(path, digest(root / path)) for path in policy["provenance_files"]]
    for label, case in suite(load_case()).items():
        model = build_model(case)
        rows = snapshot(bundle, label, case, model)
        result = solve_model(case, model)
        bundle["results"].append((label, result.status, result.objective_eur))
        if result.status == "optimal":
            n = index(n=case.n)
            for g, value in result.output_mw.items():
                bundle["values"].append((label, "vOutput", index(n=case.n, g=g), "MW", value))
            for name, key, row in rows:
                activity = pyo.value(row.body)
                residual = max(0, pyo.value(row.lower) - activity if row.lower is not None else 0,
                               activity - pyo.value(row.upper) if row.upper is not None else 0)
                bundle["residuals"].append((label, name, key, "MW", residual))
            variable_cost = sum(a.marginal_cost * case.duration * result.output_mw[a.name]
                                for a in case.generators)
            bundle["metrics"].extend([
                (label, "cost", "variable_cost", "-", "EUR", variable_cost),
                (label, "invariant", "total_generation", n, "MW", sum(result.output_mw.values())),
            ])
    write_bundle(bundle, output)
    print(f"Pyomo comparison bundle written to {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    export(parser.parse_args().output)
