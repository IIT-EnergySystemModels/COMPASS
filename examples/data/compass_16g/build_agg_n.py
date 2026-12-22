"""Reproduce the 16G-AGG-N fixed-topology dispatch and original-grid replay.

Exact rational merit-order enumeration for the accepted three-bus triangle.
No external optimizer is needed. This is not a general network reducer.
"""
import argparse
import csv
import hashlib
import io
import itertools
import json
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "variants"
BUS = ("A", "B", "C")
Q = {"A": (F(1), F(0)), "B": (F(0), F(1)), "C": (F(-1), F(-1))}
FLOW = {"AB": (F(1, 3), F(-1, 3)), "AC": (F(2, 3), F(1, 3)),
        "BC": (F(1, 3), F(2, 3))}
KRON = (F(1), F(1, 2))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def fmt(x):
    return f"{float(x):.6f}"


def csv_bytes(fields, rows):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(fields)
    writer.writerows(rows)
    return stream.getvalue().encode()


def inputs():
    net = ROOT / "16G-NET"
    ed = ROOT / "16G-ED"
    manifest = json.loads((net / "manifest.json").read_text())
    source_hashes = {}
    for directory, key in ((net, "generated_sha256"), (ed, "ed_sha256")):
        for name, expected in manifest[key].items():
            path = directory / name
            assert sha(path) == expected, f"Source mismatch: {path}"
            source_hashes[str(path.relative_to(ROOT))] = expected
    buses, lines, system = read(net/"buses.csv"), read(net/"lines.csv"), read(net/"system.csv")
    assert [r["b"] for r in buses] == list(BUS)
    assert [(r["l"], r["pFromBus"], r["pToBus"], F(r["pReactance"])) for r in lines] == [
        (l, l[0], l[1], F(1, 10)) for l in FLOW]
    assert F(system[0]["pBasePower"]) == 1000
    [hour] = read(ed/"demand.csv")
    assert (hour["sc"], hour["n"], F(hour["pDuration"])) == ("WS003", "n019", 1)
    demand = {r["b"]: F(hour["pDemand"])*F(r["pDemandShare"]) for r in buses}
    assert sum(demand.values()) == F(hour["pDemand"])
    loc = {r["g"]: r["b"] for r in read(net/"asset_bus.csv")}
    assets = {b: [] for b in BUS}
    for r in read(ed/"generators.csv"):
        assets[loc[r["g"]]].append((r["g"], F(r["pMaxOutput"]), F(r["pVariableCost"])))
    for b in BUS:
        assets[b].sort(key=lambda r: (r[2], r[0]))
    ratings = {r["l"]: F(r["pLineCapacity"]) for r in lines}
    assert len(loc) == sum(len(a) for a in assets.values()) == 18
    return demand, assets, ratings, source_hashes


def merit(assets, power):
    dispatch = {}
    cost = F(0)
    for g, cap, mc in assets:
        p = min(cap, power)
        dispatch[g] = p
        cost += p*mc
        power -= p
    assert power == 0
    return cost, dispatch


def solve(demand, assets, limits):
    # In the (q_A,q_B) plane, dispatch costs are piecewise linear. A minimum
    # is attained at a vertex of one of the merit-order cells intersected
    # with the feasible polygon. Enumerate all boundary intersections.
    boundaries = []
    inequalities = []
    for b in BUS:
        cum = F(0)
        a = Q[b]
        boundaries.append((a, -demand[b]))
        for _, cap, _ in assets[b]:
            cum += cap
            boundaries.append((a, cum-demand[b]))
        inequalities.extend([(a, cum-demand[b]), (tuple(-x for x in a), demand[b])])
    for a, limit in limits:
        assert limit > 0
        inequalities.extend([(a, limit), (tuple(-x for x in a), limit)])
        boundaries.extend(inequalities[-2:])
    best = None
    for (a, c), (b, d) in itertools.combinations(boundaries, 2):
        det = a[0]*b[1]-a[1]*b[0]
        if not det:
            continue
        q = ((c*b[1]-a[1]*d)/det, (a[0]*d-c*b[0])/det)
        if any(dot(v, q) > rhs for v, rhs in inequalities):
            continue
        p = {}
        cost = F(0)
        for bus in BUS:
            val, dispatch = merit(assets[bus], demand[bus]+dot(Q[bus], q))
            cost += val
            p.update(dispatch)
        key = (cost, *q)
        if best is None or key < best[0]:
            best = (key, p)
    assert best is not None
    (cost, x, y), p = best
    return cost, (x, y), p


def generate():
    demand, assets, rating, source_hashes = inputs()
    beta = demand["B"] / (demand["B"] + demand["C"])
    unit = (F(1), -beta)
    zonal_ttc = min(rating[l]/abs(dot(a, unit)) for l, a in FLOW.items() if dot(a, unit))
    kron_ttc = min(rating[l]/abs(a[0]) for l, a in FLOW.items())
    full = [(a, rating[l]) for l, a in FLOW.items()]
    # Reconstruct physical constraints from the Kron branch flow F and q_B.
    reconstructed = {
        "AB": (KRON[0]/3, KRON[1]/3-F(1, 2)),
        "AC": tuple(2*a/3 for a in KRON),
        "BC": (KRON[0]/3, KRON[1]/3+F(1, 2)),
    }
    assert reconstructed == FLOW
    kron_limits = [(a, rating[l]) for l, a in reconstructed.items()]
    methods = [
        ("Full DC reference", 3, 3, 3, full),
        ("Copperplate", 1, 0, 0, []),
        ("Two zones: summed ratings", 2, 1, 0, [(Q["A"], rating["AB"]+rating["AC"])]),
        ("Two zones: calibrated limit", 2, 1, 0, [(Q["A"], zonal_ttc)]),
        ("Kron: equivalent limit only", 2, 1, 0, [(KRON, kron_ttc)]),
        ("Kron: original limits", 2, 1, 3, kron_limits),
    ]
    summary, flows, dispatch, mappings = [], [], [], []
    for method, buses, branches, monitored, limits in methods:
        cost, q, p = solve(demand, assets, limits)
        f = {l: dot(a, q) for l, a in FLOW.items()}
        overload = max(F(0), *(abs(f[l])-rating[l] for l in FLOW))
        # Independent angle reconstruction with A as reference and equal X.
        b = F(10000)
        theta = {"A": F(0), "B": -f["AB"]/b, "C": -f["AC"]/b}
        assert all(f[l] == b*(theta[l[0]]-theta[l[1]]) for l in FLOW)
        assert (f["AB"]+f["AC"], -f["AB"]+f["BC"]) == q
        assert sum(p.values()) == sum(demand.values())
        assert sum(p[g]*mc for a in assets.values() for g, _, mc in a) == cost
        summary.append([method, buses, branches, monitored, fmt(cost), fmt(overload),
                        str(overload == 0).lower(), fmt(q[0]), fmt(q[1]), fmt(-sum(q))])
        for l in FLOW:
            flows.append([method, l, fmt(f[l]), fmt(rating[l]), fmt(max(F(0), abs(f[l])-rating[l]))])
        for bus in BUS:
            for g, cap, mc in assets[bus]:
                assert 0 <= p[g] <= cap
                dispatch.append([method, g, bus, fmt(p[g]), fmt(cap), fmt(mc)])
            if method == "Copperplate":
                pairs = [("System", F(1))]
            elif method.startswith("Two zones"):
                pairs = [("A" if bus == "A" else "BC", F(1))]
            elif method.startswith("Kron") and bus == "B":
                pairs = [("A", F(1, 2)), ("C", F(1, 2))]
            else:
                pairs = [(bus, F(1))]
            for dest, weight in pairs:
                mappings.append([method, bus, dest, fmt(weight)])
    assert summary[0][4:] == summary[-1][4:], "Exact Kron replay must equal full DC"
    assert summary[0][6] == "true" and summary[1][6] == "false"
    files = {
        "summary.csv": csv_bytes(["method", "electrical_buses", "represented_branches",
                                 "monitored_original_lines", "model_cost_EUR", "max_replay_overload_MW",
                                 "replay_feasible", "q_A_MW", "q_B_MW", "q_C_MW"], summary),
        "flows.csv": csv_bytes(["method", "line", "replay_flow_MW", "rating_MW", "overload_MW"], flows),
        "dispatch.csv": csv_bytes(["method", "generator", "original_bus", "output_MW",
                                   "max_output_MW", "variable_cost_EUR_per_MWh"], dispatch),
        "mapping.csv": csv_bytes(["method", "original_bus", "represented_bus", "injection_weight"], mappings),
        "equivalents.csv": csv_bytes(["method", "line_or_corridor", "q_A_coefficient", "q_B_coefficient",
                                      "symmetric_limit_MW", "reactance_pu"], [
            ["Two zones: summed ratings", "A-BC", "1", "0", fmt(rating["AB"]+rating["AC"]), ""],
            ["Two zones: calibrated limit", "A-BC", "1", "0", fmt(zonal_ttc), ""],
            ["Kron: equivalent limit only", "A-C", "1", "0.5", fmt(kron_ttc), fmt(F(1,15))],
            ["Kron: original limits", "A-C", "1", "0.5", "", fmt(F(1,15))],
            *[["Kron: original limits", l, fmt(a[0]), fmt(a[1]), fmt(rating[l]), ""] for l,a in FLOW.items()]
        ])
    }
    manifest = {"case_id": "16G-AGG-N", "predecessor": "16G-NET",
                "scope": "One-hour fixed lossless DC topology, continuous dispatch. No UC, losses, storage, expansion or N-1.",
                "scenario": "WS003", "load_level": "n019", "duration_h": 1,
                "zonal_calibration_B_share": str(beta), "zonal_canonical_TTC_MW": fmt(zonal_ttc),
                "kron_canonical_TTC_MW": fmt(kron_ttc),
                "tie_break": "Minimum hourly cost, then lexicographically smallest q_A and q_B; equal-cost generators by name.",
                "source_sha256": source_hashes,
                "generated_sha256": {k: hashlib.sha256(v).hexdigest() for k,v in files.items()}}
    files["manifest.json"] = (json.dumps(manifest, indent=2)+"\n").encode()
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    dest = ROOT / "16G-AGG-N"
    for name, content in generate().items():
        if args.check:
            assert (dest/name).read_bytes() == content, f"Stale artifact: {name}"
        else:
            dest.mkdir(parents=True, exist_ok=True)
            (dest/name).write_bytes(content)
    print("16G-AGG-N: six exact dispatch/replay records and source hashes verified")


if __name__ == "__main__":
    main()
