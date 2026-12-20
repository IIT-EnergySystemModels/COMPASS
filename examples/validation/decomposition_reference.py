"""Audit decomposed bounds and policies against Chapter 6's independent reference.

No optimization or third-party dependencies needed. Iteration counts and dual
choices are deliberately not correctness requirements.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
import sys

from gep_reference import binary_reference, merit, load_study

HERE = Path(__file__).resolve().parent
TOL = 1.10  # algorithm's EUR 1 gap plus numerical allowance
LP = {"benders_mono_lp", "benders_multi_lp", "cg_lp", "sddp_lp"}
INTEGER = {"benders_mono_mip", "benders_multi_mip", "branch_price", "lr_branch"}
HEURISTIC = {"cg_repair", "lr_basic"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(directory, name):
    with (Path(directory)/f"{name}.csv").open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def audit(directory):
    study = load_study("base")
    exact, _ = binary_reference(study)
    mip = exact["objective"]
    relaxed = json.loads((HERE/"gep_reference_objectives.json").read_text())["relaxed"]["objective"]
    summary = read(directory, "summary")
    require(sorted(r["method"] for r in summary) == sorted(LP | INTEGER | HEURISTIC), "Missing or duplicate method")
    for r in summary:
        method = r["method"]
        lower, upper = float(r["lower_eur"]), float(r["upper_eur"])
        z = {g: float(r[g]) for g in study.candidates}
        require(all(math.isfinite(v) and -1e-7 <= v <= 1+1e-7 for v in z.values()), f"{method}: invalid build")
        if method not in LP:
            require(all(abs(v-round(v)) <= 1e-7 for v in z.values()), f"{method}: nonbinary build")
        cost = merit(study, {g: z[g]*study.assets[g]["pMaxNewCapacity"] for g in z})["objective"]
        require(abs(cost-upper) <= TOL, f"{method}: returned policy cost {cost} != {upper}")
        target = relaxed if method in LP else mip
        require(math.isfinite(lower) and lower <= target+TOL and upper >= target-TOL and upper >= lower-TOL,
                f"{method}: invalid bound ({lower}, {upper}) vs {target}")
        if method in LP | INTEGER:
            require(abs(lower-target) <= TOL and abs(upper-target) <= TOL and upper-lower <= TOL,
                    f"{method}: certificate does not recover direct optimum")
        if method in HEURISTIC:
            require(lower <= relaxed+TOL, f"{method}: bound exceeds continuous-copy LP")
        if method == "cg_repair":
            require(abs(lower-relaxed) <= TOL, "CG repair must retain the certified LP bound")
        require(int(r["iterations"]) > 0 and int(r["subproblem_calls"]) > 0, f"{method}: absent work")
    # Every binary leaf consistent with a pruned node can be enumerated independently.
    nodes = read(directory, "nodes")
    for method in ("branch_price", "lr_branch"):
        subset = [r for r in nodes if r["method"] == method]
        report = next(r for r in summary if r["method"] == method)
        require(len(subset) == int(report["nodes"]) and len(subset) > 1, f"{method}: no exact search")
        terminal = []
        covered = []
        for r in subset:
            fixed = dict((g,int(v)) for g,v in (item.split("=") for item in r["fixed"].split(";") if item))
            require(set(fixed) <= set(study.candidates) and all(v in (0,1) for v in fixed.values()), "Invalid branch")
            _, portfolios = binary_reference(study)
            valid = [p for p in portfolios if all(abs(p["capacity"][g]/study.assets[g]["pMaxNewCapacity"]-v) < 1e-7
                                                  for g,v in fixed.items())]
            lower, incumbent = float(r["lower_eur"]), float(r["incumbent_eur"])
            require(valid and lower <= min(p["objective"] for p in valid)+TOL, f"{method}: invalid node bound")
            if r["action"].startswith("branch_"):
                continue
            require(r["action"] in ("bound","integral","leaf") and lower >= incumbent-TOL,
                    f"{method}: invalid terminal certificate")
            terminal.append(lower)
            covered.extend(tuple(p["capacity"][g] for g in study.candidates) for p in valid)
        require(len(covered) == len(set(covered)) == 2**len(study.candidates), f"{method}: leaves do not partition portfolios")
        require(abs(min(float(report["upper_eur"]),min(terminal))-float(report["lower_eur"])) <= TOL,
                f"{method}: incorrect global bound")
    trace = read(directory, "trace")
    groups = {}
    for r in trace:
        groups.setdefault((r["method"],r["node"]),[]).append(r)
    for (method,node), rows in groups.items():
        lower = [float(r["lower_eur"]) for r in rows]
        upper = [float(r["upper_eur"]) for r in rows]
        require(all(math.isfinite(v) for v in lower+upper), f"{method}: nonfinite trace")
        require(all(a <= b+TOL for a,b in zip(lower,lower[1:])), f"{method}: decreasing best LB")
        require(all(a >= b-TOL for a,b in zip(upper,upper[1:])), f"{method}: increasing best UB")
        require(all(a <= b+TOL for a,b in zip(lower,upper)), f"{method}: crossed bounds")
    require(all((m,"0") in groups for m in LP | {"benders_mono_mip","benders_multi_mip","lr_basic"}),
            "Missing root iteration trace")
    samples = groups[("sddp_lp","0")]
    require(all(r["sample_index"] in ("0","1","2") and float(r["sample_operating_meur"]) >= 0 for r in samples),
            "Missing/invalid forward-path evidence")
    print(f"Validated {directory}: LP EUR {relaxed:,.6f}; MILP EUR {mip:,.6f}; 10 policies, all node certificates and bound traces.")
    return {r["method"]: r for r in summary}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Usage: decomposition_reference.py OUTPUT [OUTPUT ...]")
    results = [audit(d) for d in sys.argv[1:]]
    for r in results[1:]:
        for method in LP | INTEGER:
            require(abs(float(r[method]["upper_eur"])-float(results[0][method]["upper_eur"])) <= TOL,
                    f"Paired optimum mismatch: {method}")
