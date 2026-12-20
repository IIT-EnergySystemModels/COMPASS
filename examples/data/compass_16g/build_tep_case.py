"""Materialize the transmission investment overlay without copying predecessor data."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
NET = HERE / "variants/16G-NET"
GEP = HERE / "variants/16G-GEP"
OUT = HERE / "variants/16G-TEP"
ASSUMPTIONS = HERE / "transmission_assumptions.json"


def rows(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def encode(fields, records):
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return buffer.getvalue().encode("utf-8")


def build():
    """Return overlay files and a manifest with hashes of every consumed input."""
    a = json.loads(ASSUMPTIONS.read_text(encoding="utf-8"))
    existing = rows(NET / "lines.csv")
    buses = {r["b"] for r in rows(NET / "buses.csv")}
    assets = rows(GEP / "assets.csv")
    expected = {r["g"] for r in assets if float(r["pMaxNewCapacity"]) > 0}
    selected = a["generation_portfolio"]
    mapped = {r["g"] for r in rows(NET / "asset_bus.csv")}
    if ({r["g"] for r in selected} != expected or len(selected) != len(expected)
        or any(r["b"] not in buses or r["fraction"] not in (0, 1) for r in selected)
        or mapped | expected != {r["g"] for r in assets} or mapped & expected):
        raise ValueError("Generation mapping or fixed portfolio does not match predecessor assets")
    lines=[]
    for row in a["candidates"]:
        candidate={k:row[k] for k in ("l","pFromBus","pToBus","pLineCapacity","pReactance")}
        candidate["pLineInvestmentCost"]=row["source_overnight_meur"]*1e6*row["source_charge_rate"]
        lines.append(candidate)
    ids = [r["l"] for r in lines]
    if len(ids) != len(set(ids)) or set(ids) & {r["l"] for r in existing}:
        raise ValueError("Candidate line identifiers must be unique and disjoint from existing circuits")
    if any(r["pFromBus"] not in buses or r["pToBus"] not in buses or r["pFromBus"] == r["pToBus"]
           or min(r["pLineCapacity"], r["pReactance"], r["pLineInvestmentCost"]) <= 0 for r in lines):
        raise ValueError("Invalid candidate line endpoints, rating, reactance or annualized cost")
    if a["high_cost_multiplier"] <= 1:
        raise ValueError("Cost sensitivity multiplier must exceed one")
    result = {
        "candidates.csv": encode(["l","pFromBus","pToBus","pLineCapacity","pReactance","pLineInvestmentCost"], lines),
        "fixed_generation.csv": encode(["g","b","fraction"],selected),
        "system.csv": encode(["high_cost_multiplier"],[{"high_cost_multiplier":a["high_cost_multiplier"]}]),
    }
    paths = [*(NET / f for f in ("buses.csv","lines.csv","asset_bus.csv","system.csv")),
             *(GEP / f for f in ("assets.csv","availability.csv","states.csv","system.csv"))]
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    manifest = {k:a[k] for k in ("case_id","predecessors","scope","cost_basis","cost_source")}
    manifest.update({"assumptions_sha256":digest(ASSUMPTIONS),
                     "predecessor_sha256":{str(p.relative_to(HERE)):digest(p) for p in paths},
                     "generated_sha256":{k:hashlib.sha256(v).hexdigest() for k,v in result.items()}})
    result["manifest.json"] = (json.dumps(manifest,indent=2)+"\n").encode()
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write",action="store_true")
    mode.add_argument("--check",action="store_true")
    args=p.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    for name,value in build().items():
        path=OUT/name
        if args.write:
            path.write_bytes(value)
        elif not path.is_file() or path.read_bytes()!=value:
            raise ValueError(f"Stale transmission overlay: {path}; run --write")
    print("16G-TEP: overlay and predecessor hashes verified")


if __name__=="__main__":
    main()
