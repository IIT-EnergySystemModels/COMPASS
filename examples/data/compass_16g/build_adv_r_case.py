"""Extend the accepted 16G-UC inputs to the complete original week."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from decimal import Decimal
from pathlib import Path

from build_uc_case import ASSET_FIELDS, INTERVAL_FIELDS, PROFILE_FIELDS, digest, encode, records

HERE = Path(__file__).resolve().parent
UC = HERE / "variants/16G-UC"
OUT = HERE / "variants/16G-ADV-R"
SCENARIO = "WS003"


def build():
    """Reuse the accepted asset assumptions and derive all 168 original hourly profiles."""
    with (UC / "assets.csv").open(newline="", encoding="utf-8") as f:
        assets = [r for r in csv.DictReader(f) if r["case_id"] == "base"]
    for a in assets:
        a["case_id"] = "week"
        # Gas minimum times are explicit pedagogical assumptions, not source claims.
        if a["technology"] == "Gas":
            up, down = (4, 3) if a["g"].startswith("CCGT") else (2, 2)
            a.update(pMinUpTime=str(up), pMinDownTime=str(down), pInitialDownTime=str(down))
    intervals = records("intervals")
    if [r["n"] for r in intervals] != [f"n{i:03}" for i in range(1,169)] or any(r["pDuration"] != "1" for r in intervals):
        raise ValueError("Expected the original ordered 168 hourly interval IDs")
    selected = {name: {r["n"]: r for r in records(name) if r["sc"] == SCENARIO}
                for name in ("demand", "reserves", "maximum_output", "run_of_river", "storage_inflows")}
    if any(set(rows) != {r["n"] for r in intervals} for rows in selected.values()):
        raise ValueError("Inconsistent WS003 profile coverage")
    ens = records("system")[0]["pUnservedEnergyCost"]
    time, profiles = [], []
    for r in intervals:
        n = r["n"]
        reserve = selected["reserves"][n]
        time.append(dict(case_id="week", n=n, pDuration=r["pDuration"],
                         pDemand=selected["demand"][n]["pDemand"], pOperReserveUp=reserve["pOperReserveUp"],
                         pOperReserveDw=reserve["pOperReserveDw"], pUnservedEnergyCost=ens,
                         pReserveActivationTime="1"))
        for a in assets:
            g = a["g"]
            cap = a["pExistingPowerCapacity"]
            available = selected["maximum_output"][n].get(g, cap)
            if g == "RunOfRiver":
                available = selected["run_of_river"][n]["inflow_power_mw"]
            profiles.append(dict(case_id="week", n=n, g=g,
                                 pMaxOutput=str(min(Decimal(cap), Decimal(available))),
                                 pEnergyInflow=selected["storage_inflows"][n][g] if a["is_storage"] == "1" else ""))
    # Check the original day is identical except explicit minimum-time changes above.
    for name, rows, fields in (("intervals", time, INTERVAL_FIELDS), ("availability", profiles, PROFILE_FIELDS)):
        with (UC / f"{name}.csv").open(newline="", encoding="utf-8") as f:
            original = [r for r in csv.DictReader(f) if r["case_id"] == "base"]
        subset = [r for r in rows if int(r["n"][1:]) <= 24]
        for a, b in zip(original, subset, strict=True):
            if any(a[k] != b[k] for k in fields if k != "case_id"):
                raise ValueError(f"Original Chapter 3 day changed: {name} {a}")
    out = {"assets.csv": encode(ASSET_FIELDS, assets), "intervals.csv": encode(INTERVAL_FIELDS, time),
           "availability.csv": encode(PROFILE_FIELDS, profiles)}
    manifest = {"id": "16G-ADV-R", "base": "16G-UC", "scenario": SCENARIO,
                "source_intervals": [r["source_load_level"] for r in intervals],
                "assumptions": {"CCGT_min_up_down_h": [4,3], "OCGT_min_up_down_h": [2,2],
                                "initial_off_age": "minimum down time", "window_h": 48, "advance_h": 24,
                                "cyclic_lookahead": "repeat original first-day inputs; never implement hours >168",
                                "terminal_storage": "original initial inventory at hour 168 (not end of look-ahead)"},
                "predecessor_sha256": {p.name:digest(p) for p in sorted(UC.glob("*")) if p.is_file()},
                "source_sha256": {str(p.relative_to(HERE)):digest(p) for p in sorted((HERE/"canonical").glob("*.csv"))},
                "builder_sha256": digest(Path(__file__)),
                "generated_sha256": {k: hashlib.sha256(v).hexdigest() for k,v in out.items()}}
    out["manifest.json"] = (json.dumps(manifest,indent=2)+"\n").encode()
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write",action="store_true")
    mode.add_argument("--check",action="store_true")
    args = parser.parse_args()
    for name, content in build().items():
        path = OUT / name
        if args.write:
            OUT.mkdir(parents=True,exist_ok=True)
            path.write_bytes(content)
        elif path.read_bytes() != content:
            raise ValueError(f"Stale {path}: run --write")
    print("16G-ADV-R week and predecessor data verified")
