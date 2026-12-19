"""Single-interval economic dispatch with Pyomo and HiGHS."""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass, replace
from math import isfinite
from pathlib import Path
from typing import Iterable

import pyomo.environ as pyo
from pyomo.contrib.appsi.base import TerminationCondition
from pyomo.contrib.appsi.solvers import Highs

DATA = Path(__file__).resolve().parents[1] / "data/compass_16g/variants/16G-ED"
ACCEPTANCE = DATA.parents[1] / "acceptance"
HIGHS_OPTIONS = {"threads": 1, "random_seed": 0, "time_limit": 30.0,
                 "simplex_iteration_limit": 100_000}


@dataclass(frozen=True)
class Generator:
    name: str
    marginal_cost: float  # EUR/MWh
    capacity: float  # MW
    technology: str = ""

    def __post_init__(self) -> None:
        if not self.name or not isfinite(self.marginal_cost):
            raise ValueError("invalid generator name or marginal cost")
        if not isfinite(self.capacity) or self.capacity < 0:
            raise ValueError("capacity must be finite and non-negative")


@dataclass(frozen=True)
class DispatchCase:
    sc: str
    n: str
    demand: float
    duration: float
    generators: tuple[Generator, ...]

    def __post_init__(self) -> None:
        if not self.sc or not self.n:
            raise ValueError("scenario and interval IDs must be non-empty")
        if not isfinite(self.demand) or self.demand < 0:
            raise ValueError("demand must be finite and non-negative")
        if not isfinite(self.duration) or self.duration <= 0:
            raise ValueError("duration must be finite and positive")
        names = [g.name for g in self.generators]
        if not names or len(names) != len(set(names)):
            raise ValueError("generator IDs must be non-empty and unique")


@dataclass(frozen=True)
class DispatchResult:
    status: str
    objective_eur: float | None
    output_mw: dict[str, float]


def read_rows(path: Path, header: list[str]) -> list[dict[str, str]]:
    """Read the agreed CSV schema, rejecting missing or surplus columns."""
    with path.open(newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != header:
            raise ValueError(f"unexpected header in {path}")
        rows = list(reader)
    if any(None in row or any(value is None or value == "" for value in row.values())
           for row in rows):
        raise ValueError(f"missing or surplus fields in {path}")
    return rows


def load_case(directory: Path = DATA) -> DispatchCase:
    """Load the materialised 16G-ED inputs shared with Julia."""
    assets = read_rows(directory / "generators.csv",
                       ["g", "technology", "pMaxOutput", "pVariableCost"])
    demand = read_rows(directory / "demand.csv", ["sc", "n", "pDemand", "pDuration"])
    if len(demand) != 1:
        raise ValueError("economic dispatch requires exactly one demand row")
    row = demand[0]
    return DispatchCase(row["sc"], row["n"], float(row["pDemand"]),
                        float(row["pDuration"]), tuple(
        Generator(a["g"], float(a["pVariableCost"]), float(a["pMaxOutput"]), a["technology"])
        for a in assets))


def build_model(case: DispatchCase) -> pyo.ConcreteModel:
    """Construct the LP using the common COMPASS notation."""
    model = pyo.ConcreteModel()
    model.n = pyo.Set(initialize=[case.n], ordered=True)
    model.g = pyo.Set(initialize=[g.name for g in case.generators], ordered=True)
    model.pDemand = pyo.Param(model.n, initialize={case.n: case.demand})
    model.pDuration = pyo.Param(model.n, initialize={case.n: case.duration})
    model.pMaxOutput = pyo.Param(model.g, initialize={g.name: g.capacity for g in case.generators})
    model.pVariableCost = pyo.Param(model.g, initialize={g.name: g.marginal_cost for g in case.generators})
    model.vOutput = pyo.Var(model.n, model.g, domain=pyo.NonNegativeReals)
    model.eMaxOutput = pyo.Constraint(model.n, model.g,
                                      rule=lambda m, n, g: m.vOutput[n, g] <= m.pMaxOutput[g])
    model.eBalance = pyo.Constraint(model.n,
                                    rule=lambda m, n: sum(m.vOutput[n, g] for g in m.g) == m.pDemand[n])
    model.eTotalCost = pyo.Objective(
        expr=sum(model.pDuration[n] * model.pVariableCost[g] * model.vOutput[n, g]
                 for n in model.n for g in model.g), sense=pyo.minimize)
    return model


def solve_dispatch(case: DispatchCase, solver_factory=Highs) -> DispatchResult:
    """Solve a fresh model; never read variable values for an infeasible solve."""
    model = build_model(case)
    return solve_model(case, model, solver_factory)


def solve_model(case: DispatchCase, model: pyo.ConcreteModel, solver_factory=Highs) -> DispatchResult:
    """Solve the supplied built model; the validation adapter snapshots this same instance."""
    solver = solver_factory()
    solver.config.load_solution = False
    if isinstance(solver, Highs):
        solver.highs_options.update(HIGHS_OPTIONS)
    result = solver.solve(model)
    if result.termination_condition == TerminationCondition.infeasible:
        return DispatchResult("infeasible", None, {})
    if result.termination_condition != TerminationCondition.optimal:
        raise RuntimeError(f"unexpected termination: {result.termination_condition}")
    solver.load_vars()
    return DispatchResult("optimal", pyo.value(model.eTotalCost),
                          {g: pyo.value(model.vOutput[case.n, g]) for g in model.g})


def merit_order_dispatch(demand: float, generators: Iterable[Generator]) -> list[tuple[str, float]]:
    """Compatibility wrapper for the former one-hour, three-generator example."""
    items = tuple(generators)
    if not items and demand == 0:
        return []
    result = solve_dispatch(DispatchCase("legacy", "n001", demand, 1.0, items))
    if result.status == "infeasible":
        raise ValueError("demand exceeds available capacity")
    return [(g, output) for g, output in result.output_mw.items() if output > 1e-7]


def total_cost(dispatch: Iterable[tuple[str, float]], generators: Iterable[Generator]) -> float:
    """Compatibility helper for a one-hour interval only (EUR)."""
    costs = {g.name: g.marginal_cost for g in generators}
    return sum(costs[g] * output for g, output in dispatch)


def suite(case: DispatchCase) -> dict[str, DispatchCase]:
    """Read the shared acceptance cases, including explicitly labelled synthetic fixtures."""
    cases = read_rows(ACCEPTANCE / "ed_cases.csv",
                      ["case_id", "source", "demand_mode", "demand_value_mw", "duration_h"])
    fixtures = read_rows(ACCEPTANCE / "ed_regression_generators.csv",
                         ["case_id", "g", "pMaxOutput", "pVariableCost"])
    output = {}
    synthetic = set()
    for row in cases:
        label = row["case_id"]
        if label in output:
            raise ValueError(f"duplicate case ID {label}")
        value = float(row["demand_value_mw"])
        duration = case.duration if row["duration_h"] == "base" else float(row["duration_h"])
        if row["source"] == "16G-ED":
            mode = row["demand_mode"]
            if mode == "base_plus":
                demand = case.demand + value
            elif mode == "capacity_plus":
                demand = sum(g.capacity for g in case.generators) + value
            elif mode == "absolute":
                demand = value
            else:
                raise ValueError(f"{label}: invalid demand mode {mode}")
            output[label] = replace(case, demand=demand, duration=duration)
        elif row["source"] == "synthetic" and row["demand_mode"] == "absolute":
            synthetic.add(label)
            assets = tuple(Generator(a["g"], float(a["pVariableCost"]), float(a["pMaxOutput"]))
                           for a in fixtures if a["case_id"] == label)
            output[label] = DispatchCase("test", "n001", value, duration, assets)
        else:
            raise ValueError(f"{label}: invalid source or demand mode")
    if synthetic != {row["case_id"] for row in fixtures}:
        raise ValueError("synthetic case coverage mismatch")
    return output


def run_suite(output: Path) -> None:
    """Export all statuses and feasible dispatch values for cross-language checks."""
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["case_id", "sc", "n", "status", "objective_eur", "g", "vOutput"])
        for label, case in suite(load_case()).items():
            result = solve_dispatch(case)
            print(f"{label}: {result.status}, objective EUR = {result.objective_eur}")
            if result.status == "infeasible":
                writer.writerow([label, case.sc, case.n, result.status, "", "", ""])
            else:
                for g, output_mw in result.output_mw.items():
                    writer.writerow([label, case.sc, case.n, result.status, result.objective_eur, g, output_mw])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="write the acceptance suite to CSV")
    args = parser.parse_args()
    if args.output:
        run_suite(args.output)
    else:
        case = load_case()
        result = solve_dispatch(case)
        print(result)
