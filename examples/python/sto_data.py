"""Scenario data, common study cases and reporting for Chapter 4."""
from __future__ import annotations

from dataclasses import dataclass
import csv
from pathlib import Path
from math import isclose

from uc_data import DATA as UC_DATA, VARIABLES, cost_components, load_case

DATA = UC_DATA.parent / "16G-STO"
SCENARIOS = ("WS003", "WS021", "WS029")
EXPECTED = "expected_inputs"
FIRST_STAGE = ("vCommitment", "vStartup", "vShutdown")
CASES = (*SCENARIOS, "EV", "RP", "EEV")


@dataclass(frozen=True)
class Study:
    """One deterministic or extensive-form solve, with model-specific weights."""
    label: str
    paths: tuple[str, ...]
    weights: dict[str, float]
    shared: bool = False
    fixed: bool = False


def probabilities(distribution="original"):
    """Read a positive, normalized probability distribution over the actual paths."""
    with (DATA / "probabilities.csv").open(newline="", encoding="utf-8") as file:
        rows = [r for r in csv.DictReader(file) if r["distribution"] == distribution]
    values = {r["sc"]: float(r["pScenarioProbability"]) for r in rows}
    if tuple(values) != SCENARIOS or len(rows) != len(SCENARIOS) or min(values.values()) <= 0 or not isclose(sum(values.values()), 1, abs_tol=1e-12):
        raise ValueError(f"Invalid distribution {distribution}")
    return values


def studies():
    """Solve the deterministic comparator before evaluating its fixed policy."""
    p = probabilities()
    return [*(Study(sc, (sc,), {sc: 1.0}) for sc in SCENARIOS),
            Study("EV", (EXPECTED,), {EXPECTED: 1.0}),
            Study("RP", SCENARIOS, p, True),
            Study("EEV", SCENARIOS, p, True, True)]


def path_case(sc):
    """Read and validate the identical per-path Chapter 3 data schema."""
    return load_case(sc, DATA)


def scoped(sc, idx):
    return f"sc={sc}|{idx}" if idx != "-" else f"sc={sc}"


def policy_key(x, sc):
    """Obtain exact binary decisions by rounding integrality-checked solver values."""
    prefix = f"sc={sc}|"
    policy = {}
    for (family, index), value in x.items():
        if family in FIRST_STAGE and index.startswith(prefix):
            binary = round(value)
            if binary not in (0, 1) or abs(binary - value) > 1e-6:
                raise ValueError(f"Nonbinary policy value {family}/{index}: {value}")
            policy[family, index.removeprefix(prefix)] = binary
    if not policy:
        raise ValueError(f"No first-stage decisions found for {sc}")
    return policy


def path_cost(sc, x):
    """Reconstruct unweighted operating cost using the Chapter 3 cost equation."""
    prefix = f"sc={sc}|"
    path_values = {(family, index.removeprefix(prefix)): value
                   for (family, index), value in x.items() if index.startswith(prefix)}
    return cost_components(path_case(sc), path_values)


def read_solution(directory):
    """Read normalized solution tables exported by either language."""
    directory = Path(directory)
    with (directory / "results.csv").open(newline="", encoding="utf-8") as file:
        objectives = {r["case_id"]: float(r["objective"]) for r in csv.DictReader(file)
                      if r["status"] == "optimal"}
    with (directory / "values.csv").open(newline="", encoding="utf-8") as file:
        values = {case: {} for case in objectives}
        for r in csv.DictReader(file):
            values[r["case_id"]][r["name"], r["index"]] = float(r["value"])
    return objectives, values


def summarize(directory):
    """Reconstruct scenario costs, EEV policy consistency and stochastic metrics.

    Do not compare alternative optimal recourse allocations. All paths have
    positive probability, so for a fixed commitment each path's recourse
    achieves its own minimum; reweighting those conditional costs evaluates
    that same policy under the changed probabilities.
    """
    objectives, values = read_solution(directory)
    p = probabilities()
    expected_policy = policy_key(values["EV"], EXPECTED)
    rows = {}
    shortage = {}
    for study in studies():
        x = values[study.label]
        if study.shared:
            policies = [policy_key(x, sc) for sc in study.paths]
            if any(policy != policies[0] for policy in policies[1:]):
                raise ValueError(f"{study.label}: anticipative commitment")
            if study.fixed and policies[0] != expected_policy:
                raise ValueError("EEV did not use the EV solution's first-stage policy")
        costs = {sc: sum(path_cost(sc, x).values()) for sc in study.paths}
        calculated = sum(study.weights[sc] * cost for sc, cost in costs.items())
        if not isclose(calculated, objectives[study.label], abs_tol=0.001, rel_tol=1e-8):
            raise ValueError(f"{study.label}: weighted path costs {calculated} != solver {objectives[study.label]}")
        rows[study.label] = costs
        path_data = {sc: path_case(sc) for sc in study.paths}
        shortage[study.label] = {
            sc: sum(path_data[sc].h(n, "pDuration") * x["vUnservedPower", scoped(sc, f"n={n}")]
                    for n in path_data[sc].n) for sc in study.paths
        }
    ws = sum(p[sc] * objectives[sc] for sc in SCENARIOS)
    rp, eev = objectives["RP"], objectives["EEV"]
    if ws > rp + 0.001 or rp > eev + 0.001:
        raise ValueError(f"Cost-minimization bounds violated: WS={ws}, RP={rp}, EEV={eev}")
    reweighted = sum(probabilities("reweighted")[sc] * rows["RP"][sc] for sc in SCENARIOS)
    return {"WS": ws, "EV": objectives["EV"], "RP": rp, "EEV": eev,
            "EVPI": rp - ws, "VSS": eev - rp, "RP_policy_reweighted": reweighted,
            "path_costs": rows, "unserved_mwh": shortage,
            "RP_expected_unserved_mwh": sum(p[sc]*shortage["RP"][sc] for sc in SCENARIOS),
            "EEV_expected_unserved_mwh": sum(p[sc]*shortage["EEV"][sc] for sc in SCENARIOS)}
