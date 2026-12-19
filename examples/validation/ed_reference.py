"""Generate the independent 16G-ED comparison reference from the Decimal oracle."""
import argparse
import sys
from pathlib import Path

from compare import empty_bundle, index, load_policy, provenance, write_bundle

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "python"))
from dispatch_reference import cases, check_reference, reference, DATA  # no solver dependency


def build_reference(policy):
    """Create expected interpreted inputs, exact affine equations and merit-order solution."""
    bundle = empty_bundle()
    bundle["provenance"] = provenance(DATA.parents[1], policy)
    for label, case in cases().items():
        n = index(n=case.n)
        bundle["inputs"].extend([
            (label, "sc", "-", "1", "text", case.sc),
            (label, "n", "-", "1", "text", case.n),
            (label, "pDemand", n, "MW", "number", case.demand),
            (label, "pDuration", n, "h", "number", case.duration),
        ])
        bundle["rows"].extend([
            (label, "eTotalCost", "-", "EUR", "min", None, None, 0),
            (label, "eBalance", n, "MW", "constraint", case.demand, case.demand, 0),
        ])
        for asset in case.assets:
            g = index(g=asset.g)
            ng = index(n=case.n, g=asset.g)
            bundle["inputs"].extend([
                (label, "pMaxOutput", g, "MW", "number", asset.cap),
                (label, "pVariableCost", g, "EUR/MWh", "number", asset.cost),
                (label, "technology", g, "1", "text" if asset.technology else "missing", asset.technology),
            ])
            bundle["variables"].append((label, "vOutput", ng, "MW", "continuous", 0, None))
            bundle["rows"].append((label, "eMaxOutput", ng, "MW", "constraint", None, asset.cap, 0))
            bundle["terms"].extend([
                (label, "eMaxOutput", ng, "vOutput", ng, 1),
                (label, "eBalance", n, "vOutput", ng, 1),
            ])
            if asset.cost:
                bundle["terms"].append((label, "eTotalCost", "-", "vOutput", ng, asset.cost * case.duration))
        status, objective, output, _ = reference(case)
        bundle["results"].append((label, status, objective))
        if status == "optimal":
            for asset in case.assets:
                ng = index(n=case.n, g=asset.g)
                bundle["values"].append((label, "vOutput", ng, "MW", output[asset.g]))
                bundle["residuals"].append((label, "eMaxOutput", ng, "MW", 0))
            bundle["residuals"].append((label, "eBalance", n, "MW", 0))
            bundle["metrics"].extend([
                (label, "cost", "variable_cost", "-", "EUR", objective),
                (label, "invariant", "total_generation", n, "MW", sum(output.values())),
            ])
    return bundle


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    check_reference()
    write_bundle(build_reference(load_policy(HERE / "ed_policy.json")), args.output)
    print(f"Independent reference written to {args.output}")
