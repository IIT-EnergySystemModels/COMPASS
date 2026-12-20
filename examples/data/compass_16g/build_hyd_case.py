"""Generate compact 16G-HYD stage and case selections from canonical data."""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "variants/16G-HYD"
ROOT_SOURCE = "WS029"
CASES = ("cyclic", "free_hydro", "extra_initial", "tree", "perfect_info", "physical_cyclic")


def records(name):
    with (HERE/"canonical"/f"{name}.csv").open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def encode(fields, rows):
    f = io.StringIO()
    w = csv.writer(f, lineterminator="\n")
    w.writerow(fields.split())
    w.writerows(rows)
    return f.getvalue().encode()


def build():
    n = records("intervals")
    if len(n) != 168 or [r["n"] for r in n] != [f"n{i:03d}" for i in range(1,169)] or any(r["pDuration"] != "1" for r in n):
        raise ValueError("16G-HYD requires the reviewed 168-hour chronology")
    probabilities = [(r["sc"],r["pScenarioProbability"]) for r in records("scenarios") if r["role"]=="stochastic_path"]
    if probabilities != [("WS003","0.5"),("WS021","0.3"),("WS029","0.2")]:
        raise ValueError("Review the hydro tree after changing scenario weights")
    cases = [(c, int(c=="free_hydro"), int(c=="extra_initial"), int(c=="physical_cyclic")) for c in CASES]
    stages = [(c, ROOT_SOURCE, "n001", "n168", ROOT_SOURCE, "", "1") for c in CASES[:3]]
    stages.append(("physical_cyclic", ROOT_SOURCE, "n001", "n168", ROOT_SOURCE, "", "1"))
    stages.append(("tree","root","n001","n024",ROOT_SOURCE,"","1"))
    for sc,prob in probabilities:
        stages.append(("tree",sc,"n025","n168",sc,"root",prob))
        stages.extend([("perfect_info",sc,"n001","n024",ROOT_SOURCE,"",prob),
                       ("perfect_info",sc,"n025","n168",sc,sc,prob)])
    # Synthetic constant conversion: 250 MWh/hm3 is an illustrative coefficient,
    # not a measured head, flow, efficiency or physical reservoir specification.
    a, = [r for r in records("assets") if r["g"]=="StorageHydro"]
    conversion=Decimal("250")
    volume=lambda field: Decimal(a[field])/conversion
    reservoirs=[("StorageHydroReservoir","StorageHydro",str(conversion),
                 str(volume("pInitialStorage")),str(volume("pMinStorage")),
                 str(volume("pMaxStorage")),str(volume("pInitialStorage")))]
    result = {
        "cases.csv": encode("case_id free_hydro extra_initial_mwh physical_volume", cases),
        "reservoirs.csv": encode("r g pHydroConversion pInitialReservoirVolume pMinReservoirVolume pMaxReservoirVolume pTerminalReservoirVolume", reservoirs),
        "stages.csv": encode("case_id sc first_n last_n source_scenario parent_sc probability", stages),
    }
    manifest = {
        "case_id":"16G-HYD", "schema_version":"1.0", "predecessor":"COMPASS-16G;16G-UC;16G-STO",
        "interval_count":168, "root_source":ROOT_SOURCE, "root_intervals":24,
        "information":"Known WS029 Day 1; entire original scenario continuation known from n025. Probabilities retained as teaching assumptions, not estimated conditional probabilities.",
        "representation":"Electrical-equivalent MWh inventories in five cases. physical_cyclic replaces StorageHydro with a synthetic physical-volume reservoir; all other storage remains electrical-equivalent.",
        "physical_reservoir":"Synthetic 250 MWh/hm3 constant conversion, 2.68 hm3 initial/terminal, 0–5 hm3 volume; inflow volume is canonical electrical-equivalent inflow divided by the conversion. No claimed real geometry, head, flow or connectivity.",
        "terminal":"Cyclic equality for all storage except three hydro units in free_hydro. extra_initial adds 1 MWh to StorageHydro initial inventory only; targets unchanged.",
        "physical_scope":"Continuous economic dispatch including hydro and battery; no UC, reserves or ramp constraints. Charge/discharge can time-share the interval within a linear utilization limit. Spillage bounded by interval natural inflow.",
        "canonical_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((HERE/"canonical").glob("*.csv"))},
        "generated_sha256":{k:hashlib.sha256(v).hexdigest() for k,v in result.items()},
    }
    result["manifest.json"] = (json.dumps(manifest,indent=2)+"\n").encode()
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    args = ap.parse_args()
    for name, data in build().items():
        p=OUT/name
        if args.write:
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(data)
        elif not p.is_file() or p.read_bytes()!=data:
            raise ValueError(f"16G-HYD input drift: {p}; review and regenerate")
    print("16G-HYD: stage selections, boundary policies and canonical hashes verified")


if __name__ == "__main__":
    main()
