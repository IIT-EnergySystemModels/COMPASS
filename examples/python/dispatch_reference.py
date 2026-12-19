"""Independent decimal merit order, generated inputs table and acceptance checks.

No Pyomo, JuMP or solver dependency. Run with either or both solver output CSVs.
"""
import argparse
import csv
import json
from dataclasses import dataclass, replace
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "examples/data/compass_16g/variants/16G-ED"
DESCRIPTION = ROOT / "chapters/02-economic-dispatch/01-description.qmd"
START = "<!-- BEGIN GENERATED ED INPUT TABLE -->"
END = "<!-- END GENERATED ED INPUT TABLE -->"
MW_TOL = D("0.000001")
EUR_TOL = D("0.0001")


@dataclass(frozen=True)
class Asset:
    g: str
    technology: str
    cap: D
    cost: D


@dataclass(frozen=True)
class Case:
    sc: str
    n: str
    demand: D
    duration: D
    assets: tuple[Asset, ...]


def read_case():
    with (DATA / "generators.csv").open(newline="") as stream:
        assets = tuple(Asset(r["g"], r["technology"], D(r["pMaxOutput"]), D(r["pVariableCost"]))
                       for r in csv.DictReader(stream))
    with (DATA / "demand.csv").open(newline="") as stream:
        row, = csv.DictReader(stream)
    return Case(row["sc"], row["n"], D(row["pDemand"]), D(row["pDuration"]), assets)


def reference(case):
    """Fill available capacity in ascending cost order, breaking ties for reproducibility."""
    if case.demand > sum(a.cap for a in case.assets):
        return "infeasible", None, {}, None
    remaining = case.demand
    output = {}
    objective = D(0)
    marginal = None
    for a in sorted(case.assets, key=lambda a: (a.cost, a.g)):
        power = min(a.cap, remaining)
        output[a.g] = power
        remaining -= power
        objective += power * a.cost * case.duration
        if 0 < power < a.cap:
            marginal = a.g
    assert remaining == 0
    return "optimal", objective, output, marginal


def cases():
    """Independently interpret the shared case selections using Decimal arithmetic."""
    base = read_case()
    acceptance = DATA.parents[1] / "acceptance"
    with (acceptance / "ed_cases.csv").open(newline="") as stream:
        selections = list(csv.DictReader(stream))
    with (acceptance / "ed_regression_generators.csv").open(newline="") as stream:
        fixtures = list(csv.DictReader(stream))
    result = {}
    for row in selections:
        label = row["case_id"]
        assert label not in result
        value = D(row["demand_value_mw"])
        duration = base.duration if row["duration_h"] == "base" else D(row["duration_h"])
        if row["source"] == "synthetic":
            assert row["demand_mode"] == "absolute"
            assets = tuple(Asset(a["g"], "", D(a["pMaxOutput"]), D(a["pVariableCost"]))
                           for a in fixtures if a["case_id"] == label)
            assert assets
            result[label] = Case("test", "n001", value, duration, assets)
        else:
            assert row["source"] == "16G-ED"
            offset = {"base_plus": base.demand, "capacity_plus": sum(a.cap for a in base.assets),
                      "absolute": D(0)}[row["demand_mode"]]
            result[label] = replace(base, demand=offset + value, duration=duration)
    return result


def check_reference():
    suite = cases()
    base = suite["base"]
    manifest = json.loads((DATA / "manifest.json").read_text())
    status, cost, outputs, marginal = reference(base)
    assert status == "optimal" and marginal == "CCGT_5"
    assert len(base.assets) == manifest["asset_count"]
    assert base.demand == D(manifest["demand_MW"])
    assert sum(a.cap for a in base.assets) == D(manifest["available_capacity_MW"])
    assert cost == D(manifest["hand_merit_order_cost_EUR"])
    assert reference(suite["half_hour"])[1] == cost / 2
    assert reference(suite["half_hour"])[2] == outputs
    assert reference(suite["plus_1_MW"])[1] - cost == D(manifest["hand_marginal_cost_EUR_per_MWh"])
    assert reference(suite["above_capacity"]) == ("infeasible", None, {}, None)
    assert reference(suite["zero_demand"])[1] == 0
    assert reference(suite["full_capacity"])[2] == {a.g: a.cap for a in base.assets}
    assert reference(suite["tied_cost"])[1] == 60
    assert reference(suite["legacy_regression"])[1] == 1575
    print("Independent Decimal reference and manifest checks passed.")
    for label, case in suite.items():
        status, cost, _, marginal = reference(case)
        print(f"{label}: {status}, objective EUR = {cost}, partial unit = {marginal}")


def generated_table():
    case = read_case()
    _, _, output, _ = reference(case)
    return "\n".join([
        START,
        "| Asset ID | Technology | Available output (MW) | Variable cost (€/MWh) | Reference dispatch (MW) |",
        "|:--|:--|--:|--:|--:|",
        *(f"| {a.g} | {a.technology} | {a.cap:.6f} | {a.cost:.3f} | {output[a.g]:.6f} |"
          for a in sorted(case.assets, key=lambda a: (a.cost, a.g))),
        END,
    ])


def check_table(write=False):
    doc = DESCRIPTION.read_text()
    before, rest = doc.split(START, 1)
    _, after = rest.split(END, 1)
    expected = before + generated_table() + after
    if write:
        DESCRIPTION.write_text(expected)
    else:
        assert doc == expected, "input table is stale; run --write-table"


def near(actual, expected, tolerance, context):
    assert actual.is_finite() and abs(actual - expected) <= tolerance, (
        f"{context}: {actual} != {expected} within {tolerance}")


def validate_file(file):
    """Independently verify objective, feasibility and (where unique) output."""
    groups = {}
    with Path(file).open(newline="") as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == ["case_id", "sc", "n", "status", "objective_eur", "g", "vOutput"]
        for row in reader:
            groups.setdefault(row["case_id"], []).append(row)
    suite = cases()
    assert set(groups) == set(suite), f"unexpected suite coverage: {groups.keys()}"
    validated = {}
    for label, case in suite.items():
        rows = groups[label]
        status, cost, output, _ = reference(case)
        assert all(r["sc"] == case.sc and r["n"] == case.n and r["status"] == status for r in rows)
        if status == "infeasible":
            assert len(rows) == 1 and all(rows[0][field] == "" for field in ("objective_eur", "g", "vOutput"))
            validated[label] = (status, None, {})
            continue
        actual = {r["g"]: D(r["vOutput"]) for r in rows}
        assert len(rows) == len(actual) and set(actual) == {a.g for a in case.assets}
        for row in rows:
            near(D(row["objective_eur"]), cost, EUR_TOL, f"{label}: reported objective")
        near(sum(actual.values()), case.demand, MW_TOL, f"{label}: balance")
        for a in case.assets:
            assert -MW_TOL <= actual[a.g] <= a.cap + MW_TOL, f"{label}: {a.g} violates bounds"
            if label != "tied_cost":
                near(actual[a.g], output[a.g], MW_TOL, f"{label}: {a.g}")
        recomputed = sum(a.cost * actual[a.g] * case.duration for a in case.assets)
        near(recomputed, cost, EUR_TOL, f"{label}: recomputed objective")
        validated[label] = (status, D(rows[0]["objective_eur"]), actual)
    actual_cost = validated["base"][1]
    near(validated["half_hour"][1], actual_cost / 2, EUR_TOL, "half-hour cost")
    near(validated["plus_1_MW"][1] - actual_cost, D("84.9"), 2 * EUR_TOL, "marginal cost")
    print(f"{file}: all eight solver cases validated against independent reference.")
    return validated


def compare(left, right):
    for label, (status, cost, output) in left.items():
        other_status, other_cost, other_output = right[label]
        assert status == other_status
        if cost is not None:
            near(cost, other_cost, 2 * EUR_TOL, f"{label}: solver cost comparison")
            if label != "tied_cost":
                for g in output:
                    near(output[g], other_output[g], 2 * MW_TOL, f"{label}: solver output {g}")
    print("1:1 comparison passed; tied-cost dispatch compared by feasibility and objective, not allocation.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", nargs="*", type=Path)
    parser.add_argument("--write-table", action="store_true")
    args = parser.parse_args()
    check_reference()
    check_table(args.write_table)
    assert len(args.results) <= 2
    validated = [validate_file(path) for path in args.results]
    if len(validated) == 2:
        compare(*validated)
