"""Materialize the Chapter 4 scenario paths and expected-input comparator."""
from __future__ import annotations

import argparse
import csv
import json
from decimal import Decimal
from pathlib import Path

from build_uc_case import HERE, ASSET_FIELDS, INTERVAL_FIELDS, PROFILE_FIELDS, records, encode, digest

OUT = HERE / "variants/16G-STO"
SCENARIOS = ("WS003", "WS021", "WS029")
EXPECTED = "expected_inputs"


def build():
    """Use the Chapter 3 boundary conditions and the original scenario data."""
    uc = HERE / "variants/16G-UC"
    with (uc / "assets.csv").open(newline="", encoding="utf-8") as file:
        assets = [r for r in csv.DictReader(file) if r["case_id"] == "base"]
    with (uc / "intervals.csv").open(newline="", encoding="utf-8") as file:
        window = [r for r in csv.DictReader(file) if r["case_id"] == "base"]
    if len(window) != 24 or any(r["pDuration"] != "1" for r in window):
        raise ValueError("Expected the Chapter 3 contiguous hourly window.")
    scenarios = records("scenarios")
    selected = [r for r in scenarios if r["role"] == "stochastic_path"]
    if tuple(r["sc"] for r in selected) != SCENARIOS or sum(
        Decimal(r["pScenarioProbability"]) for r in selected
    ) != 1 or any(Decimal(r["pScenarioProbability"]) <= 0 for r in selected):
        raise ValueError("Expected three original positive scenario probabilities summing to one.")
    distributions = [
        {"distribution": "original", "sc": r["sc"], "pScenarioProbability": r["pScenarioProbability"]}
        for r in selected
    ]
    # A teaching sensitivity only; it is not a new estimate of probabilities.
    distributions += [
        {"distribution": "reweighted", "sc": sc, "pScenarioProbability": p}
        for sc, p in zip(SCENARIOS, ("0.2", "0.3", "0.5"))
    ]
    tables = {name: {(r["sc"], r["n"]): r for r in records(name)}
              for name in ("demand", "reserves", "maximum_output", "run_of_river", "storage_inflows")}
    out_assets, out_time, out_profile = [], [], []
    for sc in (*SCENARIOS, EXPECTED):
        out_assets += [dict(r, case_id=sc) for r in assets]
        for r in window:
            n = r["n"]
            k = sc, n
            out_time.append(dict(r, case_id=sc, pDemand=tables["demand"][k]["pDemand"],
                pOperReserveUp=tables["reserves"][k]["pOperReserveUp"],
                pOperReserveDw=tables["reserves"][k]["pOperReserveDw"]))
            for a in assets:
                g = a["g"]
                cap = a["pExistingPowerCapacity"]
                available = tables["maximum_output"][k].get(g, cap)
                if g == "RunOfRiver":
                    available = tables["run_of_river"][k]["inflow_power_mw"]
                if not available:
                    raise ValueError(f"Missing availability {sc}/{n}/{g}")
                out_profile.append(dict(case_id=sc, n=n, g=g,
                    pMaxOutput=str(min(Decimal(cap), Decimal(available))),
                    pEnergyInflow=tables["storage_inflows"][k][g] if a["is_storage"] == "1" else ""))

    out = {
        "assets.csv": encode(ASSET_FIELDS, out_assets),
        "intervals.csv": encode(INTERVAL_FIELDS, out_time),
        "availability.csv": encode(PROFILE_FIELDS, out_profile),
        "probabilities.csv": encode(["distribution", "sc", "pScenarioProbability"], distributions),
    }
    # Verify that the selected expected inputs are the actual weighted model inputs,
    # not the incomplete supplied mean, even if a physical clipping would change them.
    for rows, key_fields, value_fields in (
        (out_time, ("n",), ("pDemand", "pOperReserveUp", "pOperReserveDw")),
        (out_profile, ("n", "g"), ("pMaxOutput", "pEnergyInflow")),
    ):
        lookup = {(r["case_id"], *(r[k] for k in key_fields)): r for r in rows}
        for r in rows:
            if r["case_id"] != EXPECTED:
                continue
            k = tuple(r[f] for f in key_fields)
            for f in value_fields:
                if r[f] == "":
                    continue
                expected = sum(Decimal(p["pScenarioProbability"]) * Decimal(lookup[(p["sc"], *k)][f])
                               for p in distributions if p["distribution"] == "original")
                if abs(Decimal(r[f]) - expected) > Decimal("0.000001"):
                    raise ValueError(f"Expected input differs from weighted scenario inputs: {k}/{f}")

    import hashlib
    manifest = {
        "id": "16G-STO", "base": "COMPASS-16G", "predecessor": "16G-UC",
        "scenario_paths": list(SCENARIOS), "expected_input_case": EXPECTED,
        "supplied_mean_excluded": True, "intervals": [r["n"] for r in window],
        "information_timing": "Thermal commitment/startup/shutdown for all hours before disclosure; full-path dispatch, reserves and storage decisions after disclosure.",
        "boundary_conditions": "Unchanged Chapter 3 asset-level initial/terminal and reserve assumptions.",
        "probability_sensitivity": "Reweight only the three original paths, from (0.5,0.3,0.2) to (0.2,0.3,0.5).",
        "source_sha256": {str(f.relative_to(HERE)): digest(f) for f in
                          sorted((*((HERE / "canonical").glob("*.csv")), *((uc).glob("*.csv")), uc / "manifest.json"))},
        "builder_sha256": digest(Path(__file__)),
        "generated_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in out.items()},
    }
    out["manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        OUT.mkdir(parents=True, exist_ok=True)
    for name, contents in build().items():
        path = OUT / name
        if args.write:
            path.write_bytes(contents)
        elif not path.is_file() or path.read_bytes() != contents:
            raise ValueError(f"Stale {path}: run --write")
    print("16G-STO: three weighted paths, expected-input comparator and reweighting verified")
