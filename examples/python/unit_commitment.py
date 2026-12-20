"""Deterministic single-bus unit commitment in Pyomo, using COMPASS-16G."""
from __future__ import annotations
import argparse
import sys
import time
from pathlib import Path
import pyomo.environ as pyo
from pyomo.repn.standard_repn import generate_standard_repn
from pyomo.contrib.appsi.base import TerminationCondition
from pyomo.contrib.appsi.solvers import Highs

from uc_data import CASES, VARIABLES, ROWS, cost_components, key, load_case

VALIDATION = Path(__file__).resolve().parents[1] / "validation"
sys.path.insert(0, str(VALIDATION))
from compare import digest, empty_bundle, load_policy, write_bundle


def build_model(c, *, terminal_interval="last"):
    """Build UC; None disables the inventory target, otherwise select its interval."""
    m = pyo.ConcreteModel()
    n, g, t, e, gu, pump = c.n, c.g, c.t, c.e, c.gu, c.pump
    a, h, q, start = c.a, c.h, c.q, c.hours
    prev = dict(zip(n[1:], n[:-1]))
    m.vOutput = pyo.Var(n, g, domain=pyo.NonNegativeReals)
    m.vOutputAboveMin = pyo.Var(n, t, domain=pyo.NonNegativeReals)
    m.vCommitment = pyo.Var(n, t, domain=pyo.Binary)
    m.vStartup = pyo.Var(n, t, domain=pyo.Binary)
    m.vShutdown = pyo.Var(n, t, domain=pyo.Binary)
    m.vReserveUp = pyo.Var(n, gu, domain=pyo.NonNegativeReals)
    m.vReserveDown = pyo.Var(n, gu, domain=pyo.NonNegativeReals)
    m.vUnservedPower = pyo.Var(n, bounds=lambda _, i: (0, h(i, "pDemand")))
    m.vCharge = pyo.Var(n, e, bounds=lambda _, i, j: (0, a(j, "pMaxCharge")))
    m.vStorage = pyo.Var(n, e, bounds=lambda _, i, j: (a(j, "pMinStorage"), a(j, "pMaxStorage")))
    m.vSpillage = pyo.Var(n, e, bounds=lambda _, i, j: (0, q(i, j, "pEnergyInflow")))
    m.vStorageMode = pyo.Var(n, pump, domain=pyo.Binary)

    m.eTotalCost = pyo.Objective(expr=sum(
        h(i, "pDuration") * (sum(a(j, "pVariableCost") * m.vOutput[i, j] for j in g)
                            + sum(a(j, "pFixedCost") * m.vCommitment[i, j] for j in t)
                            + h(i, "pUnservedEnergyCost") * m.vUnservedPower[i])
        + sum(a(j, "pStartupCost") * m.vStartup[i, j] + a(j, "pShutdownCost") * m.vShutdown[i, j]
              for j in t) for i in n))
    m.eBalance = pyo.Constraint(n, rule=lambda _, i:
        sum(m.vOutput[i, j] for j in g) - sum(m.vCharge[i, j] for j in e)
        + m.vUnservedPower[i] == h(i, "pDemand"))
    m.eMaxOutput = pyo.Constraint(n, [j for j in g if j not in t],
                                  rule=lambda _, i, j: m.vOutput[i, j] <= q(i, j, "pMaxOutput"))
    m.eTotalOutput = pyo.Constraint(n, t, rule=lambda _, i, j:
        m.vOutput[i, j] == a(j, "pMinOutput") * m.vCommitment[i, j] + m.vOutputAboveMin[i, j])
    m.eMaxOutput2ndBlock = pyo.Constraint(n, t, rule=lambda _, i, j:
        m.vOutputAboveMin[i, j] + (m.vReserveUp[i, j] if j in gu else 0)
        <= (q(i, j, "pMaxOutput") - a(j, "pMinOutput")) * m.vCommitment[i, j])
    m.eMinOutput2ndBlock = pyo.Constraint(n, gu, rule=lambda _, i, j:
        m.vReserveDown[i, j] <= m.vOutputAboveMin[i, j])
    def previous(var, i, j, initial):
        return var[prev[i], j] if i in prev else a(j, initial)
    m.eUCStrShut = pyo.Constraint(n, t, rule=lambda _, i, j:
        m.vCommitment[i, j] - previous(m.vCommitment, i, j, "pInitialCommitment")
        == m.vStartup[i, j] - m.vShutdown[i, j])
    m.eStartupShutdownExclusive = pyo.Constraint(n, t, rule=lambda _, i, j:
        m.vStartup[i, j] + m.vShutdown[i, j] <= 1)
    m.eRampUp = pyo.Constraint(n, [j for j in t if a(j, "pRampUp") is not None],
        rule=lambda _, i, j: m.vOutput[i, j] - previous(m.vOutput, i, j, "pInitialOutput")
        <= h(i, "pDuration") * a(j, "pRampUp") * previous(m.vCommitment, i, j, "pInitialCommitment")
        + a(j, "pExistingPowerCapacity") * m.vStartup[i, j])
    m.eRampDw = pyo.Constraint(n, [j for j in t if a(j, "pRampDown") is not None],
        rule=lambda _, i, j: previous(m.vOutput, i, j, "pInitialOutput") - m.vOutput[i, j]
        <= h(i, "pDuration") * a(j, "pRampDown") * m.vCommitment[i, j]
        + a(j, "pExistingPowerCapacity") * m.vShutdown[i, j])
    m.eMinUpTime = pyo.Constraint(n, [j for j in t if a(j, "pMinUpTime") > 0],
        rule=lambda _, i, j: sum(m.vStartup[k, j] for k in n
            if 0 <= start[i] - start[k] < a(j, "pMinUpTime")) <= m.vCommitment[i, j])
    m.eMinDownTime = pyo.Constraint(n, [j for j in t if a(j, "pMinDownTime") > 0],
        rule=lambda _, i, j: sum(m.vShutdown[k, j] for k in n
            if 0 <= start[i] - start[k] < a(j, "pMinDownTime")) <= 1 - m.vCommitment[i, j])
    def initial_rule(_, i, j):
        on = a(j, "pInitialCommitment")
        remaining = (a(j, "pMinUpTime") - a(j, "pInitialUpTime") if on else
                     a(j, "pMinDownTime") - a(j, "pInitialDownTime"))
        return m.vCommitment[i, j] == on if start[i] < remaining else pyo.Constraint.Skip
    m.eInitialCommitment = pyo.Constraint(n, t, rule=initial_rule)
    m.eOperReserveUp = pyo.Constraint(n, rule=lambda _, i: sum(m.vReserveUp[i, j] for j in gu)
                                     >= h(i, "pOperReserveUp"))
    m.eOperReserveDw = pyo.Constraint(n, rule=lambda _, i: sum(m.vReserveDown[i, j] for j in gu)
                                     >= h(i, "pOperReserveDw"))
    m.eReserveRampUp = pyo.Constraint(n, gu, rule=lambda _, i, j: m.vReserveUp[i, j]
        <= h(i, "pReserveActivationTime") * a(j, "pRampUp") * m.vCommitment[i, j])
    m.eReserveRampDown = pyo.Constraint(n, gu, rule=lambda _, i, j: m.vReserveDown[i, j]
        <= h(i, "pReserveActivationTime") * a(j, "pRampDown") * m.vCommitment[i, j])
    m.eESSInventory = pyo.Constraint(n, e, rule=lambda _, i, j:
        m.vStorage[i, j] == previous(m.vStorage, i, j, "pInitialStorage")
        + q(i, j, "pEnergyInflow") + h(i, "pDuration") *
        (a(j, "pChargeEfficiency") * m.vCharge[i, j] - m.vOutput[i, j] / a(j, "pDischargeEfficiency"))
        - m.vSpillage[i, j])
    if terminal_interval == "last":
        terminal_interval = n[-1]
    if terminal_interval is not None:
        if terminal_interval not in n:
            raise ValueError(f"Terminal interval {terminal_interval} is outside the model")
        m.eStorageTerminal = pyo.Constraint(e, rule=lambda _, j:
            m.vStorage[terminal_interval, j] == a(j, "pTerminalStorage"))
    m.eChargeMode = pyo.Constraint(n, pump, rule=lambda _, i, j:
        m.vCharge[i, j] <= a(j, "pMaxCharge") * m.vStorageMode[i, j])
    m.eDischargeMode = pyo.Constraint(n, pump, rule=lambda _, i, j:
        m.vOutput[i, j] <= q(i, j, "pMaxOutput") * (1 - m.vStorageMode[i, j]))
    return m


def snapshot(bundle, c, model):
    label = c.label
    bundle["inputs"].extend(c.input_rows())
    variables, constraints = {}, []
    for variable in model.component_data_objects(pyo.Var, active=True):
        name = variable.parent_component().local_name
        unit, axis = VARIABLES[name]
        idx = key(axis, variable.index())
        variables[id(variable)] = (name, idx)
        # JuMP binary bounds are implicit; normalize to explicit [0,1].
        domain = "binary" if variable.is_binary() else "continuous"
        bundle["variables"].append((label, name, idx, unit, domain, variable.lb, variable.ub))
    def terms(name, idx, expression):
        rep = generate_standard_repn(expression)
        if not rep.is_linear():
            raise ValueError(f"Nonlinear row {name}")
        for var, coef in zip(rep.linear_vars, rep.linear_coefs):
            if coef != 0:
                bundle["terms"].append((label, name, idx, *variables[id(var)], coef))
        return rep.constant
    for row in model.component_data_objects(pyo.Constraint, active=True):
        name = row.parent_component().local_name
        unit, axis = ROWS[name]
        idx = key(axis, row.index())
        offset = terms(name, idx, row.body)
        lower = None if row.lower is None else pyo.value(row.lower) - offset
        upper = None if row.upper is None else pyo.value(row.upper) - offset
        bundle["rows"].append((label, name, idx, unit, "constraint", lower, upper, 0))
        constraints.append((name, idx, unit, row))
    obj, = model.component_data_objects(pyo.Objective, active=True)
    bundle["rows"].append((label, "eTotalCost", "-", "EUR", "min", None, None,
                           terms("eTotalCost", "-", obj.expr)))
    return variables, constraints


def run(output, cases=CASES):
    policy = load_policy(VALIDATION / "uc_policy.json")
    root = VALIDATION.parent
    bundle = empty_bundle()
    bundle["provenance"] = [(path, digest(root / path)) for path in policy["provenance_files"]]
    for label in cases:
        c = load_case(label)
        start = time.perf_counter()
        model = build_model(c)
        variables, constraints = snapshot(bundle, c, model)
        solver = Highs()
        solver.config.load_solution = False
        solver.highs_options.update({"threads": 1, "random_seed": 0, "mip_rel_gap": 0.0,
                                     "mip_abs_gap": 1e-5, "time_limit": 60.0})
        result = solver.solve(model)
        if result.termination_condition != TerminationCondition.optimal:
            raise RuntimeError(f"{label}: {result.termination_condition}")
        solver.load_vars()
        objective = pyo.value(model.eTotalCost)
        bundle["results"].append((label, "optimal", objective))
        x = {}
        for variable in model.component_data_objects(pyo.Var, active=True):
            name, idx = variables[id(variable)]
            x[name, idx] = pyo.value(variable)
            bundle["values"].append((label, name, idx, VARIABLES[name][0], x[name, idx]))
        for name, idx, unit, row in constraints:
            activity = pyo.value(row.body)
            violation = max(0, pyo.value(row.lower) - activity if row.lower is not None else 0,
                            activity - pyo.value(row.upper) if row.upper is not None else 0)
            bundle["residuals"].append((label, name, idx, unit, violation))
        for name, value in cost_components(c, x).items():
            bundle["metrics"].append((label, "cost", name, "-", "EUR", value))
        print(f"Python UC {label}: optimal; EUR {objective:.6f}; {time.perf_counter()-start:.3f} s")
    write_bundle(bundle, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--base-only", action="store_true")
    args = parser.parse_args()
    run(args.output, ("base",) if args.base_only else CASES)
