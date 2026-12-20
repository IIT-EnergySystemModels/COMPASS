"""Validate the 16G-ADV-I overlay and write/check its predecessor hashes."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "python"))
from multi_year_data import CASES, DATA, load_study


def hashes(directory, names):
    return {name:hashlib.sha256((directory/name).read_bytes()).hexdigest() for name in names}


def manifest():
    studies = {case:load_study(case) for case in CASES}
    # Verify the four designs against one another, not just each file in isolation.
    d,w,p,b = (studies[c] for c in CASES)
    assert d.nodes["Y2"].scale == w.nodes["Y2"].scale
    assert p.nodes["Low"].scale == b.nodes["Low"].scale
    assert p.nodes["High"].scale == b.nodes["High"].scale
    for h in ("Low","High"):
        assert p.nodes[h].probability == b.nodes[h].probability
    assert abs(sum(p.nodes[h].probability*p.nodes[h].scale for h in ("Low","High"))-d.nodes["Y2"].scale)<1e-12
    assert [len(studies[c].states) for c in CASES] == [336,1008,504,1512]
    return {
        "case_id":"16G-ADV-I", "predecessor":"16G-GEP", "schema_version":"1.0",
        "assumptions":"Two one-year periods; annual charges on all installed new MW; 4% discount from year two to year one. One original GEP-sized candidate block of each type may be added at each investment node/year, so at most two blocks on a path. No retirement or lead time. Root investment before first-year weather, second-year investment after demand growth but before second-year weather; weather independent across years and demand and no operational state transfer.",
        "profile_policy":"Demand and non-weather availability are probability-weighted GEP inputs matched by interval ID. Weather-sensitive availability uses actual inherited GEP scenario values in stochastic cases, including inflow-capped RunOfRiver; otherwise use matching weighted averages. No reservoir or chronological storage.",
        "source_sha256":hashes(DATA.parent/"16G-GEP",("assets.csv","states.csv","availability.csv","system.csv","candidates.csv","manifest.json")),
        "overlay_sha256":hashes(DATA,("nodes.csv","weather_assets.csv")),
        "source_note":"See metadata/chapter_11_multi_year_review.md for inspected openTEPES period and scenario examples. Growth, probabilities and repeated blocks are original teaching assumptions.",
    }


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    expected=json.dumps(manifest(),indent=2)+"\n"
    path=DATA/"manifest.json"
    if args.write:
        path.write_text(expected,encoding="utf-8")
    elif path.read_text(encoding="utf-8") != expected:
        raise SystemExit("16G-ADV-I manifest differs; review assumptions or predecessor before updating")
    print("16G-ADV-I overlay and predecessor checks passed")
