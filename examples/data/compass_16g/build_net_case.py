"""Materialize only the network overlay of the existing one-hour ED case."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ED = HERE / "variants/16G-ED"
OUT = HERE / "variants/16G-NET"
ASSUMPTIONS = HERE / "network_assumptions.json"


def encode(fields, rows):
    buffer = io.StringIO()
    w = csv.writer(buffer, lineterminator="\n")
    w.writerow(fields)
    w.writerows(rows)
    return buffer.getvalue().encode()


def build():
    a = json.loads(ASSUMPTIONS.read_text(encoding="utf-8"))
    with (ED/"generators.csv").open(newline="", encoding="utf-8") as f:
        assets = [r["g"] for r in csv.DictReader(f)]
    buses = [r["b"] for r in a["buses"]]
    if len(assets) != len(set(assets)) or set(assets) != set(a["asset_bus"]):
        raise ValueError("16G-NET mapping does not match the ED fleet")
    if set(a["asset_bus"].values()) != set(buses) or len(set(buses)) != len(buses):
        raise ValueError("16G-NET bus coverage")
    bus_fields = ["b","pDemandShare","description"]
    line_fields = ["l","pFromBus","pToBus","pLineCapacity","pReactance"]
    result = {
        "buses.csv": encode(bus_fields, ([r[k] for k in bus_fields] for r in a["buses"])),
        "asset_bus.csv": encode(["g","b"], ((g,a["asset_bus"][g]) for g in assets)),
        "lines.csv": encode(line_fields, ([r[k] for k in line_fields] for r in a["lines"])),
        "system.csv": encode(["pBasePower","reference_bus","tightened_line","tightened_capacity_MW"],
                             [(a["base_power_MVA"],a["reference_bus"],a["tightened_line"],a["tightened_capacity_MW"])]),
    }
    manifest = {
        "case_id": a["case_id"], "predecessor": a["predecessor"], "scope": a["scope"],
        "source": "The ED generators and aggregate demand/duration are read directly at run time. Only shares, locations and line data are added.",
        "security": a["security"],
        "assumptions_sha256": hashlib.sha256(ASSUMPTIONS.read_bytes()).hexdigest(),
        "ed_sha256": {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (ED/"generators.csv",ED/"demand.csv")},
        "generated_sha256": {k:hashlib.sha256(v).hexdigest() for k,v in result.items()},
    }
    result["manifest.json"] = (json.dumps(manifest,indent=2)+"\n").encode()
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--write",action="store_true")
    mode.add_argument("--check",action="store_true")
    args = p.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    for name, data in build().items():
        path = OUT/name
        if args.write:
            path.write_bytes(data)
        elif not path.is_file() or path.read_bytes()!=data:
            raise ValueError(f"Stale network data: {path}; regenerate with --write")
    print("16G-NET: five overlay files verified against assumptions and unchanged ED inputs")


if __name__ == "__main__":
    main()
