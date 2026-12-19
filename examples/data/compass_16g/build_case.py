"""Build and verify the shared COMPASS-16G data. Python standard library only.

Run --write to reproduce checked-in outputs, --check (default) to verify bytes.
Never rewrites the Chapter 3 raw files.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
import hashlib
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RAW = ROOT / "chapters/03-unit-commitment/data"
D = Decimal
ZERO = D(0)
ONE = D(1)
PROFILE_IDS = ("WindFarm_1", "WindFarm_2", "SolarPV_1", "SolarPV_2", "OtherNonRES", "OtherRES")
STORAGE_IDS = ("StorageHydro", "PumpedHydroOpen", "PumpedHydroClosed", "Battery")
KEY = ("Period", "Scenario", "LoadLevel")
RAW_NAMES = (
    "Demand", "Duration", "EnergyInflows", "Generation", "MaximumGeneration",
    "MaximumStorage", "MinimumGeneration", "MinimumStorage", "OperatingReserve",
    "Parameter", "Scenario",
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def dec(value: str, where: str) -> Decimal:
    try:
        d = D(value)
    except InvalidOperation as error:
        raise ValueError(f"{where}: invalid numeric value {value!r}") from error
    require(d.is_finite(), f"{where}: nonfinite numeric value")
    return d


def nn(value: str, where: str) -> Decimal:
    d = dec(value, where)
    require(d >= ZERO, f"{where}: negative value")
    return d


def optional(value: str, where: str) -> Decimal | str:
    return nn(value, where) if value != "" else ""


def zero_if_blank(value: str, where: str) -> Decimal:
    return nn(value, where) if value != "" else ZERO


def fmt(value: object) -> str:
    if isinstance(value, D):
        if value == ZERO:
            return "0"
        return format(value, "f").rstrip("0").rstrip(".") if "." in format(value, "f") else format(value, "f")
    return str(value)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_bytes(data: object) -> bytes:
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def csv_bytes(fields: list[str] | tuple[str, ...], rows: list[dict]) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        require(set(row) == set(fields), f"Unexpected output columns: {set(row) ^ set(fields)}")
        writer.writerow({key: fmt(value) for key, value in row.items()})
    return buffer.getvalue().encode("utf-8")


def load_json(name: str) -> dict:
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def read_raw() -> tuple[dict[str, list[dict[str, str]]], dict]:
    manifest = load_json("source_manifest.json")
    expected = {Path(f["path"]).name: f for f in manifest["source_files"]}
    require(len(expected) == len(RAW_NAMES), "Source manifest file count mismatch")
    tables = {}
    for name in RAW_NAMES:
        filename = f"oUC_Data_{name}_16g.csv"
        data = (RAW / filename).read_bytes()
        require(filename in expected and sha256(data) == expected[filename]["sha256"],
                f"{filename}: raw data changed; re-audit before updating source manifest")
        reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))
        rows = list(reader)
        require(bool(rows) and reader.fieldnames is not None, f"{filename}: missing rows/header")
        require(len(set(reader.fieldnames)) == len(reader.fieldnames), f"{filename}: duplicate headers")
        require(all(None not in r and all(v is not None for v in r.values()) for r in rows), f"{filename}: malformed row")
        tables[name] = rows
    return tables, manifest


def indexed(rows: list[dict], cols: tuple[str, ...], table: str) -> dict:
    out = {}
    for row in rows:
        key = tuple(row[c] for c in cols)
        require(all(key), f"{table}: blank key {key}")
        require(key not in out, f"{table}: duplicate key {key}")
        out[key] = row
    return out


def chronology(duration_rows: list[dict], time_step: D) -> tuple[list[dict], dict, int]:
    require(time_step == ONE, "Only original hour resolution supported; do not silently aggregate")
    clean = []
    padding = 0
    for row in duration_rows:
        if not row["LoadLevel"] and not row["Duration"]:
            require(bool(row["Period"]), "Duration padding has missing Period")
            padding += 1
            continue
        require(bool(row["LoadLevel"]) and bool(row["Duration"]), "Duration: partially blank row")
        clean.append(row)
    keyed = indexed(clean, ("Period", "LoadLevel"), "Duration")
    periods = {p for p, _ in keyed}
    require(len(periods) == 1, "Multiple source periods need explicit canonical key policy")
    require(all(row["Period"] in periods for row in duration_rows), "Duration padding has different Period")
    # Dummy leap-year only for chronological spacing; do not claim source year.
    parse = lambda label: datetime.strptime("2000-" + label, "%Y-%m-%d %H:%M:%S%z")
    ordered = sorted(keyed, key=lambda k: parse(k[1]))
    out, keys = [], {}
    prev = None
    prior_duration = None
    for i, (period, label) in enumerate(ordered, start=1):
        dt = parse(label)
        duration = nn(keyed[(period, label)]["Duration"], "Duration")
        require(duration > ZERO and duration == ONE, "Unexpected non-hour duration; re-audit")
        if prev is not None:
            require(dt - prev == timedelta(hours=float(prior_duration)), f"Chronological gap at {label}")
        n = f"n{i:03d}"
        keys[(period, label)] = n
        out.append({"n": n, "source_period": period, "source_load_level": label, "pDuration": duration})
        prev, prior_duration = dt, duration
    require(len(out) == 168, "Unexpected time support (expected 168 original load levels)")
    return out, keys, padding


def scenario_rows(rows: list[dict]) -> tuple[list[dict], dict[str, D]]:
    raw = indexed(rows, ("Scenario",), "Scenario")
    p = {s[0]: nn(r["Probability"], "Scenario probability") for s, r in raw.items()}
    positive = {s: v for s, v in p.items() if v > ZERO}
    require(positive == {"WS003": D("0.5"), "WS021": D("0.3"), "WS029": D("0.2")},
            "Scenario probabilities or identities changed; re-audit")
    require(sum(positive.values()) == ONE and p.get("mean") == ZERO and len(p) == 4,
            "Scenario roles/probabilities invalid")
    out = [{"sc": s, "pScenarioProbability": v,
            "role": "stochastic_path" if v else "supplied_mean_incomplete"} for s, v in p.items()]
    out.append({"sc": "expected_inputs", "pScenarioProbability": ZERO, "role": "derived_expected_inputs"})
    return out, positive


def asset_rows(raw: list[dict], co2_price: D) -> list[dict]:
    keyed = indexed(raw, ("Generator",), "Generation")
    out = []
    for (g,), row in keyed.items():
        tech = row["Technology"]
        require(bool(tech), f"{g}: missing technology")
        thermal = tech in {"Nuclear", "Gas"}
        storage = zero_if_blank(row["MaximumStorage"], g) > ZERO
        var_res = tech in {"Wind", "Solar"}
        require(not (thermal and storage), f"{g}: contradictory classifications")
        max_power = nn(row["MaximumPower"], g)
        require(max_power > ZERO, f"{g}: no positive rated power")
        fuel = zero_if_blank(row["FuelCost"], g)
        slope = zero_if_blank(row["LinearTerm"], g)
        intercept = zero_if_blank(row["ConstantTerm"], g)
        om = zero_if_blank(row["OMVariableCost"], g)
        emissions = zero_if_blank(row["CO2EmissionRate"], g)
        # A partially supplied fuel-cost pair needs review, not blind multiplication.
        require(bool(row["FuelCost"]) == bool(row["LinearTerm"]), f"{g}: incomplete fuel-cost pair")
        min_output = zero_if_blank(row["MinimumPower"], g) if thermal else ""
        if thermal:
            require(min_output <= max_power, f"{g}: minimum output > rated")
        elif row["MinimumPower"]:
            require(nn(row["MinimumPower"], g) == ZERO, f"{g}: nonthermal minimum needs explicit policy")
        initial = max_store = min_store = charge = efficiency = eta_c = eta_d = ""
        if storage:
            initial = nn(row["InitialStorage"], g) * 1000
            max_store = nn(row["MaximumStorage"], g) * 1000
            min_store = zero_if_blank(row["MinimumStorage"], g) * 1000
            charge = zero_if_blank(row["MaximumCharge"], g)
            require(min_store <= initial <= max_store, f"{g}: initial storage outside bounds")
            efficiency = optional(row["Efficiency"], g)
            if charge > ZERO:
                require(efficiency != "" and ZERO < efficiency <= ONE, f"{g}: invalid charging efficiency")
                eta_c = efficiency
            else:
                require(efficiency == "", f"{g}: unexpected efficiency for noncharging asset")
            # Electric-equivalent state; all round-trip loss allocated once to charging.
            eta_d = ONE
        out.append({
            "g": g, "technology": tech, "is_thermal": int(thermal), "is_storage": int(storage),
            "is_variable_renewable": int(var_res), "pExistingPowerCapacity": max_power,
            "pVariableCost": fuel * slope + om + co2_price * emissions,
            "pMinOutput": min_output, "pFixedCost": fuel * intercept if thermal else "",
            "pStartupCost": zero_if_blank(row["StartUpCost"], g) * 1000000 if thermal else "",
            "pShutdownCost": zero_if_blank(row["ShutDownCost"], g) * 1000000 if thermal else "",
            "pRampUp": optional(row["RampUp"], g) if thermal else "",
            "pRampDown": optional(row["RampDown"], g) if thermal else "",
            "pMinUpTime": zero_if_blank(row["UpTime"], g) if thermal else "",
            "pMinDownTime": zero_if_blank(row["DownTime"], g) if thermal else "",
            "pMaxCharge": charge, "pInitialStorage": initial, "pMinStorage": min_store,
            "pMaxStorage": max_store, "pRoundTripEfficiency": efficiency,
            "pChargeEfficiency": eta_c, "pDischargeEfficiency": eta_d,
            "fuel_cost_eur_per_mcal": optional(row["FuelCost"], g),
            "heat_rate_slope_mcal_per_mwh": optional(row["LinearTerm"], g),
            "heat_rate_intercept_mcal_per_h": optional(row["ConstantTerm"], g),
            "om_variable_cost_eur_per_mwh": optional(row["OMVariableCost"], g),
            "co2_emission_rate_t_per_mwh": optional(row["CO2EmissionRate"], g),
        })
    require(len(out) == 22 and sum(r["is_thermal"] for r in out) == 11 and
            {r["g"] for r in out if r["is_storage"]} == set(STORAGE_IDS),
            "Asset count/classifications changed; re-audit")
    return out


def profile_rows(tables, interval_rows, interval_keys, scenarios, positive, assets):
    expected_keys = {(period, s["sc"], label) for (period, label) in interval_keys
                     for s in scenarios if s["role"] != "derived_expected_inputs"}
    keys = {}
    for table in ("Demand", "EnergyInflows", "MaximumGeneration", "MaximumStorage",
                  "MinimumGeneration", "MinimumStorage", "OperatingReserve"):
        values = indexed(tables[table], KEY, table)
        require(set(values) == expected_keys, f"{table}: key support disagrees with demand/scenarios/duration")
        keys[table] = values
    for table in ("MaximumStorage", "MinimumGeneration", "MinimumStorage"):
        require(set(tables[table][0]) == set(KEY), f"{table}: optional overrides appeared; re-audit")
    require(set(tables["MaximumGeneration"][0]) == set(KEY) | set(PROFILE_IDS), "Max profile columns changed")
    require(set(tables["EnergyInflows"][0]) == set(KEY) | {"StorageHydro", "PumpedHydroOpen", "RunOfRiver"},
            "Inflow profile columns changed")
    rated = {a["g"]: a["pExistingPowerCapacity"] for a in assets}
    max_demand = max(nn(r["Demand"], "Demand") for k, r in keys["Demand"].items() if k[1] in positive)
    epsilon = max_demand * D("0.00001")
    data = {f: [] for f in ("demand", "reserves", "maximum_output", "storage_inflows", "run_of_river")}
    changed_sentinels = 0
    for scenario in scenarios:
        sc = scenario["sc"]
        if sc == "expected_inputs":
            continue
        for row in interval_rows:
            n, d = row["n"], row["pDuration"]
            k = (row["source_period"], sc, row["source_load_level"])
            pre = {"sc": sc, "n": n}
            data["demand"].append({**pre, "pDemand": nn(keys["Demand"][k]["Demand"], str(k))})
            reserve = keys["OperatingReserve"][k]
            data["reserves"].append({**pre, "pOperReserveUp": nn(reserve["Up"], str(k)),
                                      "pOperReserveDw": zero_if_blank(reserve["Down"], str(k))})
            output = dict(pre)
            for g in PROFILE_IDS:
                cell = keys["MaximumGeneration"][k][g]
                if not cell:
                    require(sc == "mean", f"{k}: missing required profile {g}")
                    output[g] = ""
                    continue
                value = nn(cell, f"{k}:{g}")
                require(value > ZERO, f"{k}:{g}: zero profile is upstream sentinel; review")
                require(value <= rated[g], f"{k}:{g}: available power > rated")
                if value < epsilon:
                    changed_sentinels += 1
                    value = ZERO
                output[g] = value
            data["maximum_output"].append(output)
            inf = keys["EnergyInflows"][k]
            data["storage_inflows"].append({
                **pre, "StorageHydro": nn(inf["StorageHydro"], str(k)) * d,
                "PumpedHydroOpen": nn(inf["PumpedHydroOpen"], str(k)) * d,
                "PumpedHydroClosed": ZERO, "Battery": ZERO,
            })
            rate = optional(inf["RunOfRiver"], str(k))
            require(rate != "" or sc == "mean", f"{k}: missing run-of-river inflow")
            data["run_of_river"].append({**pre, "inflow_power_mw": rate})
    # Compute derived expected inputs from positive path values ONLY; do not
    # overwrite, complete or probability-weight the supplied 'mean'.
    comparisons = {}
    for table, rows in data.items():
        by = indexed(rows, ("sc", "n"), table)
        columns = [c for c in rows[0] if c not in ("sc", "n")]
        diff = {c: {"supplied_blank": 0, "compared": 0, "nonmatching": 0, "max_abs_difference": ZERO} for c in columns}
        for interval in interval_rows:
            n = interval["n"]
            averaged = {"sc": "expected_inputs", "n": n}
            for col in columns:
                averaged[col] = sum(positive[s] * by[(s, n)][col] for s in positive)
                supplied = by[("mean", n)][col]
                if supplied == "":
                    diff[col]["supplied_blank"] += 1
                else:
                    distance = abs(supplied - averaged[col])
                    diff[col]["compared"] += 1
                    diff[col]["nonmatching"] += int(distance != ZERO)
                    diff[col]["max_abs_difference"] = max(diff[col]["max_abs_difference"], distance)
            rows.append(averaged)
        comparisons[table] = {k: {**v, "max_abs_difference": fmt(v["max_abs_difference"]) if v["compared"] else None}
                              for k, v in diff.items()}
    return data, comparisons, epsilon, changed_sentinels


def build_ed(assets, interval_rows, data, variants):
    spec = next(v for v in variants["variants"] if v["id"] == "16G-ED")
    selection = spec["selection"]
    require(selection["asset_rule"] == "non_storage" and selection["run_of_river_rule"] == "cap_by_inflow",
            "ED selection changed; update materializer explicitly")
    candidates = [r for r in interval_rows if r["source_load_level"] == selection["source_load_level"]]
    require(len(candidates) == 1, "ED interval must be a single original load level")
    interval = candidates[0]
    sc, n = selection["scenario"], interval["n"]
    require(sc in {"WS003", "WS021", "WS029"}, "ED selection must use a complete original scenario")
    profile = indexed(data["maximum_output"], ("sc", "n"), "canonical maximum_output")[(sc, n)]
    inflow = indexed(data["run_of_river"], ("sc", "n"), "canonical run-of-river")[(sc, n)]
    demand = indexed(data["demand"], ("sc", "n"), "canonical demand")[(sc, n)]
    generators = []
    for a in assets:
        if a["is_storage"]:
            continue
        g = a["g"]
        cap = a["pExistingPowerCapacity"]
        if g in PROFILE_IDS:
            require(profile[g] != "", f"ED missing required profile {g}")
            cap = min(cap, profile[g])
        if g == "RunOfRiver":
            require(inflow["inflow_power_mw"] != "", "ED incomplete run-of-river rate")
            cap = min(cap, inflow["inflow_power_mw"])
        generators.append({"g": g, "technology": a["technology"],
                           "pMaxOutput": cap, "pVariableCost": a["pVariableCost"]})
    total_available = sum(r["pMaxOutput"] for r in generators)
    require(len(generators) == 18 and total_available >= demand["pDemand"], "ED infeasible or asset set changed")
    # Independent, exact-arithmetic merit-order check; not a solver result.
    remaining, cost, marginal = demand["pDemand"], ZERO, None
    for g in sorted(generators, key=lambda r: (r["pVariableCost"], r["g"])):
        take = min(remaining, g["pMaxOutput"])
        if take > ZERO:
            cost += take * g["pVariableCost"] * interval["pDuration"]
            marginal = g["pVariableCost"]
            remaining -= take
    require(remaining == ZERO, "ED capacity calculation failed")
    require(marginal is not None and marginal > D(50), "ED selection no longer demonstrates gas marginal cost")
    metadata = {
        "id": "16G-ED", "base": "COMPASS-16G", "scenario": sc, "n": n,
        "source_period": interval["source_period"], "source_load_level": interval["source_load_level"],
        "pDuration_h": fmt(interval["pDuration"]), "asset_count": len(generators),
        "excluded_storage": list(STORAGE_IDS), "demand_MW": fmt(demand["pDemand"]),
        "available_capacity_MW": fmt(total_available),
        "hand_merit_order_cost_EUR": fmt(cost), "hand_marginal_cost_EUR_per_MWh": fmt(marginal),
        "reference_note": "An independent merit-order calculation for this strict one-interval LP only; not solver verification. Step 7 tests both implementations.",
    }
    return generators, [{**demand, "pDuration": interval["pDuration"]}], metadata


def build() -> dict[str, bytes]:
    tables, source = read_raw()
    schema = load_json("schema.json")
    variants = load_json("variants.json")
    require(schema["schema_version"] == variants["schema_version"], "Schema versions differ")
    raw_parameters = tables["Parameter"]
    require(len(raw_parameters) == 1, "Expected one system parameter row")
    params = raw_parameters[0]
    co2_price = nn(params["CO2Cost"], "CO2 cost")
    ens_cost = nn(params["ENSCost"], "Unserved energy cost")
    time_step = nn(params["TimeStep"], "TimeStep")
    intervals, interval_keys, padding = chronology(tables["Duration"], time_step)
    scenarios, positive = scenario_rows(tables["Scenario"])
    assets = asset_rows(tables["Generation"], co2_price)
    data, comparisons, epsilon, sentinels = profile_rows(tables, intervals, interval_keys, scenarios, positive, assets)
    gen, demand, ed_meta = build_ed(assets, intervals, data, variants)
    outputs = {}
    def put(path, rows):
        contract = schema["tables"][path]
        fields = list(rows[0])
        if "columns" in contract:
            require(fields == list(contract["columns"]), f"{path}: schema column order mismatch")
        else:
            require(fields[:2] == contract["key"], f"{path}: wide table key mismatch")
        if contract["key"]:
            indexed(rows, tuple(contract["key"]), path)
        outputs[path] = csv_bytes(fields, rows)
    put("canonical/assets.csv", assets)
    put("canonical/intervals.csv", intervals)
    put("canonical/scenarios.csv", scenarios)
    put("canonical/system.csv", [{"pUnservedEnergyCost": ens_cost,
                                  "co2_price_eur_per_tonne": co2_price, "source_time_step_h": time_step}])
    for name, rows in data.items():
        put(f"canonical/{name}.csv", rows)
    put("variants/16G-ED/generators.csv", gen)
    put("variants/16G-ED/demand.csv", demand)
    outputs["variants/16G-ED/manifest.json"] = json_bytes(ed_meta)
    audit = {
        "raw_rows": {name: len(tables[name]) for name in RAW_NAMES},
        "raw_blank_counts": {
            name: {col: sum(r[col] == "" for r in tables[name]) for col in tables[name][0]
                   if any(r[col] == "" for r in tables[name])} for name in RAW_NAMES
        },
        "source_period": intervals[0]["source_period"], "original_intervals": len(intervals),
        "represented_physical_hours_per_path": fmt(sum(r["pDuration"] for r in intervals)),
        "first_load_level": intervals[0]["source_load_level"], "last_load_level": intervals[-1]["source_load_level"],
        "duration_padding_rows_removed": padding,
        "positive_scenarios": {k: fmt(v) for k, v in positive.items()},
        "asset_count": len(assets), "thermal_units": sum(a["is_thermal"] for a in assets),
        "storage_assets": sum(a["is_storage"] for a in assets),
        "rated_capacity_MW": fmt(sum(a["pExistingPowerCapacity"] for a in assets)),
        "storage_capacity_MWh": fmt(sum(a["pMaxStorage"] for a in assets if a["is_storage"])),
        "initial_storage_MWh": fmt(sum(a["pInitialStorage"] for a in assets if a["is_storage"])),
        "positive_scenario_demand_MW": {s: {"min": fmt(min(r["pDemand"] for r in data["demand"] if r["sc"] == s)), "max": fmt(max(r["pDemand"] for r in data["demand"] if r["sc"] == s))} for s in positive},
        "optional_profile_tables_without_asset_columns": ["MaximumStorage", "MinimumStorage", "MinimumGeneration"],
        "profile_sentinel_threshold_MW": fmt(epsilon), "positive_sentinel_cells_set_to_zero": sentinels,
        "supplied_mean_comparison_against_expected_inputs": comparisons,
        "unresolved": ["author-specific original dataset provenance and rights", "initial thermal commitment/output and elapsed state",
                       "reserve eligibility", "missing ramp values on nuclear units", "storage terminal policy",
                       "physical water-volume conversion (if chosen)", "network topology", "investment costs and annual weights"],
    }
    outputs["audit_summary.json"] = json_bytes(audit)
    outputs["data_manifest.json"] = json_bytes({
        "case_id": "COMPASS-16G", "schema_version": schema["schema_version"],
        "source_commit": source["source_baseline_commit"],
        "policy_sha256": {name: sha256((HERE / name).read_bytes()) for name in
                          ("source_manifest.json", "schema.json", "variants.json", "build_case.py")},
        "generated_sha256": {name: sha256(data) for name, data in sorted(outputs.items())},
    })
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="write reproducible generated tables")
    mode.add_argument("--check", action="store_true", help="verify generated tables match (default)")
    args = parser.parse_args()
    files = build()
    for name, data in files.items():
        path = HERE / name
        if args.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        else:
            require(path.is_file() and path.read_bytes() == data, f"Missing or stale generated file: {name}; run --write")
    print(f"{'Wrote' if args.write else 'Verified'} {len(files)} generated files; 22 assets, 168 intervals, 3 positive-probability paths, 1 supplied mean and 1 derived expected-input case; ED materialized.")
    print("No raw source files were modified. UC and STO tables are built separately by build_uc_case.py and build_sto_case.py; later variants remain planned or deferred.")


if __name__ == "__main__":
    main()
