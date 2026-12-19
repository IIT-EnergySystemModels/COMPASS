"""Materialize Chapter 3 inputs without changing the raw or ED data."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from decimal import Decimal

HERE = Path(__file__).resolve().parent
OUT = HERE / "variants/16G-UC"

ASSET_FIELDS = ("case_id g technology is_thermal is_storage reserve_eligible "
                "pExistingPowerCapacity pVariableCost pMinOutput pFixedCost pStartupCost "
                "pShutdownCost pRampUp pRampDown pMinUpTime pMinDownTime "
                "pInitialCommitment pInitialOutput pInitialUpTime pInitialDownTime "
                "pMaxCharge pInitialStorage pMinStorage pMaxStorage pChargeEfficiency "
                "pDischargeEfficiency pTerminalStorage").split()
INTERVAL_FIELDS = ("case_id n pDuration pDemand pOperReserveUp pOperReserveDw "
                   "pUnservedEnergyCost pReserveActivationTime").split()
PROFILE_FIELDS = "case_id n g pMaxOutput pEnergyInflow".split()


def records(name):
    with (HERE / "canonical" / f"{name}.csv").open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def encode(fields, rows):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    policy = json.loads((HERE / "uc_assumptions.json").read_text())
    raw_assets = records("assets")
    intervals = records("intervals")
    start = next(i for i, r in enumerate(intervals) if r["n"] == policy["first_interval"])
    window = intervals[start:start + policy["interval_count"]]
    assert len(window) == 24 and all(r["pDuration"] == "1" for r in window)
    sc = policy["scenario"]
    selected = {name: {r["n"]: r for r in records(name) if r["sc"] == sc}
                for name in ("demand", "reserves", "maximum_output", "run_of_river", "storage_inflows")}
    ens = records("system")[0]["pUnservedEnergyCost"]
    assets, time, profiles = [], [], []
    for case in ("base", "no_reserve"):
        for a in raw_assets:
            thermal, storage = a["is_thermal"] == "1", a["is_storage"] == "1"
            online = a["technology"] == "Nuclear"
            row = {k: a.get(k, "") for k in ASSET_FIELDS}
            row.update(case_id=case, reserve_eligible=int(a["technology"] == "Gas"))
            if thermal:
                row.update(pInitialCommitment=int(online), pInitialOutput=a["pMinOutput"] if online else "0",
                           pInitialUpTime=a["pMinUpTime"] if online else "0",
                           pInitialDownTime="0" if online else a["pMinDownTime"])
            if storage:
                row.update(pTerminalStorage=a["pInitialStorage"],
                           pChargeEfficiency=a["pChargeEfficiency"] or "1")
            assets.append(row)
        for r in window:
            n = r["n"]
            reserve = selected["reserves"][n]
            time.append(dict(case_id=case, n=n, pDuration=r["pDuration"],
                             pDemand=selected["demand"][n]["pDemand"],
                             pOperReserveUp=reserve["pOperReserveUp"] if case == "base" else "0",
                             pOperReserveDw=reserve["pOperReserveDw"] if case == "base" else "0",
                             pUnservedEnergyCost=ens,
                             pReserveActivationTime=policy["reserve_activation_hours"]))
            for a in raw_assets:
                g = a["g"]
                cap = a["pExistingPowerCapacity"]
                available = selected["maximum_output"][n].get(g, cap)
                if g == "RunOfRiver":
                    available = selected["run_of_river"][n]["inflow_power_mw"]
                assert available != ""
                profiles.append(dict(case_id=case, n=n, g=g,
                                     pMaxOutput=str(min(Decimal(cap), Decimal(available))),
                                     pEnergyInflow=selected["storage_inflows"][n][g] if a["is_storage"] == "1" else ""))
    # Hand-calculable synthetic test, never presented as source data.
    toy = {k: "" for k in ASSET_FIELDS}
    toy.update(case_id="hand", g="TestThermal", technology="Gas", is_thermal=1, is_storage=0,
               reserve_eligible=1, pExistingPowerCapacity=100, pVariableCost=2,
               pMinOutput=20, pFixedCost=3, pStartupCost=50, pShutdownCost=10,
               pRampUp=20, pRampDown=20, pMinUpTime=2, pMinDownTime=2,
               pInitialCommitment=0, pInitialOutput=0, pInitialUpTime=0, pInitialDownTime=1)
    assets.append(toy)
    for i, demand in enumerate((0, 50, 70, 0), 1):
        n = f"n{i:03d}"
        time.append(dict(case_id="hand", n=n, pDuration=1, pDemand=demand,
                         pOperReserveUp=10 if demand else 0, pOperReserveDw=0,
                         pUnservedEnergyCost=3000, pReserveActivationTime=1))
        profiles.append(dict(case_id="hand", n=n, g="TestThermal", pMaxOutput=100, pEnergyInflow=""))
    out = {"assets.csv": encode(ASSET_FIELDS, assets),
           "intervals.csv": encode(INTERVAL_FIELDS, time),
           "availability.csv": encode(PROFILE_FIELDS, profiles)}
    manifest = {"id": "16G-UC", "base": "COMPASS-16G",
                "scenario": sc, "source_intervals": [r["source_load_level"] for r in window],
                "cases": {"base": "reference", "no_reserve": "zero requirements, no other changes",
                          "hand": "synthetic four-hour thermal regression, not canonical data"},
                "source_sha256": {str(f.relative_to(HERE)): digest(f) for f in
                                  sorted((HERE / "canonical").glob("*.csv"))},
                "assumptions_sha256": digest(HERE / "uc_assumptions.json"),
                "builder_sha256": digest(Path(__file__)),
                "generated_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in out.items()}}
    out["manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    for name, content in build().items():
        path = OUT / name
        if args.write:
            path.write_bytes(content)
        elif path.read_bytes() != content:
            raise ValueError(f"Stale {path}: run --write")
    print("16G-UC variant: base, no_reserve and hand verified/materialized")
