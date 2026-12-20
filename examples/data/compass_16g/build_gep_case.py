"""Materialize the annual accounting teaching extension of COMPASS-16G."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "variants/16G-GEP"
HOURS = 8736  # openTEPES convention: 52 weeks, not a calendar year.
CASES = ("no_build", "base", "relaxed", "peak")

# Maximum candidate sizes and profile mapping are teaching assumptions.
# Cost numerators and fixed-charge rates are selected openTEPES source rows.
CANDIDATES = [
    ("NewWind", "Wind", 1200, "WindFarm_1", 148.3, 148.3, .075, 1.0, "RTS-GMLC_6y", "309_WIND_1_NEW", "ab2b2e0337fad9024b31ed2dd61e8124edc064fe"),
    ("NewSolar", "Solar", 600, "SolarPV_1", 2000, 3000, .08, 1.0, "9n7y", "SolarPV_2", "15b0cb1f30f4b6bcdebfbea448af78868fdc636e"),
    ("NewOCGT", "Gas", 1000, "OCGT_1", 55, 30, .075, .966, "RTS-GMLC_6y", "101_CT_1_NEW", "ab2b2e0337fad9024b31ed2dd61e8124edc064fe"),
]


def records(name):
    with (HERE / "canonical" / (name + ".csv")).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def encode(fields, rows):
    f = io.StringIO()
    w = csv.writer(f, lineterminator="\n")
    w.writerow(fields.split())
    w.writerows(rows)
    return f.getvalue().encode()


def build():
    source = {r["g"]: r for r in records("assets") if r["is_storage"] == "0"}
    capacities = {g: float(r["pExistingPowerCapacity"]) for g, r in source.items()}
    costs = {g: float(r["pVariableCost"]) for g, r in source.items()}
    cand = []
    for g, tech, size, proxy, source_mw, source_meur, fcr, av, case, row, blob in CANDIDATES:
        aic = source_meur * 1e6 * fcr / source_mw
        cand.append((g, tech, size, proxy, source_mw, source_meur, fcr, av,
                     case, row, blob, aic))
    assets = [(g, r["technology"], capacities[g], 0, costs[g], 0) for g, r in source.items()]
    assets += [(g, tech, 0, size, costs[proxy], aic) for g, tech, size, proxy, *_, aic in cand]
    intervals = records("intervals")
    assert len(intervals) == 168 and all(float(r["pDuration"]) == 1 for r in intervals)
    scenarios = {r["sc"]: float(r["pScenarioProbability"]) for r in records("scenarios")
                 if r["role"] == "stochastic_path"}
    assert abs(sum(scenarios.values()) - 1) < 1e-12
    demand = {(r["sc"], r["n"]): float(r["pDemand"]) for r in records("demand") if r["sc"] in scenarios}
    maximum = {(r["sc"], r["n"]): r for r in records("maximum_output") if r["sc"] in scenarios}
    river = {(r["sc"], r["n"]): float(r["inflow_power_mw"]) for r in records("run_of_river") if r["sc"] in scenarios}
    states, availability = [], []
    for sc, prob in scenarios.items():
        peak = max((r["n"] for r in intervals), key=lambda n: demand[sc, n])
        for r in intervals:
            n = r["n"]
            base = HOURS / len(intervals)
            # Tenfold peak weight, offset evenly across all remaining hours.
            peak_weight = 10 * base if n == peak else (HOURS - 10 * base) / (len(intervals) - 1)
            states.append((sc, n, 1, prob, demand[sc, n], base, peak_weight))
            a = {}
            for g, cap in capacities.items():
                available = (river[sc, n] if g == "RunOfRiver" else
                             float(maximum[sc, n][g]) if g in maximum[sc, n] else cap)
                if not 0 <= available <= cap + 1e-6:
                    raise ValueError(f"Invalid available capacity: {sc}/{n}/{g}")
                a[g] = min(1., available / cap)
            for g, _, _, proxy, _, _, _, av, *_ in cand:
                a[g] = a[proxy] if g != "NewOCGT" else av
            availability.append((sc, n, *(a[g] for g, *_ in assets)))
    result = {
        "assets.csv": encode("g technology pExistingPowerCapacity pMaxNewCapacity pVariableCost pAnnualInvestmentCost", assets),
        "states.csv": encode("sc n pDuration pScenarioProbability pDemand base_weight peak_weight", states),
        "availability.csv": encode("sc n " + " ".join(g for g, *_ in assets), availability),
        "candidates.csv": encode("g technology max_new_mw profile_proxy source_mw source_cost_meur fixed_charge_rate thermal_availability source_case source_generator source_blob pAnnualInvestmentCost", cand),
        "system.csv": encode("pUnservedEnergyCost", [(records("system")[0]["pUnservedEnergyCost"],)]),
    }
    manifest = {
        "case_id": "16G-GEP", "schema_version": "1.0", "predecessor": "16G-ED;COMPASS-16G",
        "accounting_hours": HOURS, "scenarios": scenarios, "states_per_scenario": 168,
        "selection": "All three positive-probability paths; all 18 non-storage assets; no storage operation or investment; existing capacities unchanged.",
        "weights": "52 repeats of each one-hour state per conditional path. Peak case: peak demand hour per path gets 520 repeats, remaining 167 states share 8216 repeats. Both sum to 8736 h per path. Probabilities multiply operating costs only.",
        "candidates": "Source overnight cost for entire nameplate project (M EUR) times fixed-charge rate divided by source MW; transferred per MW to synthetic blocks. Proxy renewable profiles and variable costs from canonical 16G; constant gas availability from source CT. No cost year harmonization or representation of a real project.",
        "source_repository": "https://github.com/IIT-EnergySystemModels/openTEPES",
        "source_commit": "7bc695ef0db117594638d0d9b4c0916c0f18a0d3",
        "source_paths": {c: f"openTEPES/cases/{c}/oT_Data_Generation_{c}.csv" for c in {x[8] for x in CANDIDATES}},
        "source_documentation": "https://opentepes.readthedocs.io/en/latest/InputData.html",
        "openSDUC_comparator": "https://github.com/IIT-EnergySystemModels/openSDUC/blob/c4cad6af2080956cd1e25a816ee4c5cfa03c8582/openSDUC/16g/oUC_Data_Generation_16g.csv (blob cd01cdf02d1d01e79f2fafcb901aead773ab6b13); upstream differs; do not replace canonical COMPASS dataset.",
        "canonical_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((HERE/"canonical").glob("*.csv"))},
        "generated_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in result.items()},
    }
    manifest["source_paths"] = dict(sorted(manifest["source_paths"].items()))
    result["manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    args = ap.parse_args()
    for name, data in build().items():
        p = OUT / name
        if args.write:
            OUT.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        elif not p.is_file() or p.read_bytes() != data:
            raise ValueError(f"16G-GEP input drift: {p}")
    print("16G-GEP: annual accounting inputs and canonical hashes verified")


if __name__ == "__main__":
    main()
