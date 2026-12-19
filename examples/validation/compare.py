"""Solver-independent small linear-model comparison contract.

The chapter adapter must export the actual model and its decisions. An
independent chapter reference supplies expected inputs/model/results and
declares nonunique variable families in a versioned policy.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from decimal import Decimal as D, InvalidOperation
from pathlib import Path

# Each table has a stable key consisting of the first k fields.
SCHEMAS = {
    "provenance": ("path sha256", 1),
    "inputs": ("case_id name index unit type value", 3),
    "variables": ("case_id name index unit domain lower upper", 3),
    "rows": ("case_id name index unit sense lower upper constant", 3),
    "terms": ("case_id row row_index variable variable_index coefficient", 5),
    "results": ("case_id status objective", 1),
    "values": ("case_id name index unit value", 3),
    "metrics": ("case_id kind name index unit value", 4),
    "residuals": ("case_id name index unit violation", 3),
}
MODEL_TABLES = ("provenance", "inputs", "variables", "rows", "terms")
NUMERIC = {
    "inputs": {"value"}, "variables": {"lower", "upper"}, "rows": {"lower", "upper", "constant"},
    "terms": {"coefficient"}, "results": {"objective"}, "values": {"value"},
    "metrics": {"value"}, "residuals": {"violation"},
}
DEFAULTS = {
    "model_abs": "1e-9", "model_rel": "1e-12", "physical_abs": "1e-6",
    "integrality_abs": "1e-6", "cost_abs": "1e-6", "cost_rel": "1e-6",
}


def require(condition, message):
    """Raise an actionable error; checks remain active under python -O."""
    if not condition:
        raise ValueError(message)


def number(value, context="value"):
    """Convert a finite serialized number to Decimal without binary rounding."""
    try:
        digit = D(str(value))
    except (ValueError, InvalidOperation) as exc:
        raise ValueError(f"{context}: invalid numeric value {value!r}") from exc
    require(digit.is_finite(), f"{context}: non-finite numeric value {value!r}")
    return digit


def index(**axes):
    """Encode an ordered set of named business identifiers; '-' is scalar."""
    for key, value in axes.items():
        require(bool(key) and bool(value) and not any(c in str(value) for c in "|=\n\r")
                and not any(c in key for c in "|=\n\r"), f"invalid index {key}={value}")
    return "|".join(f"{key}={value}" for key, value in axes.items()) or "-"


def empty_bundle():
    """Return a writable collection of CSV row lists."""
    return {table: [] for table in SCHEMAS}


def stringify(value):
    return "" if value is None else str(value)


def write_bundle(bundle, path):
    """Write UTF-8, deterministic, unrounded CSV tables."""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    for table, (columns, _) in SCHEMAS.items():
        with (path / f"{table}.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(columns.split())
            writer.writerows(sorted(tuple(map(stringify, row)) for row in bundle[table]))


def read_bundle(path):
    """Read a bundle and reject unexpected headers, malformed rows and duplicate keys."""
    path = Path(path)
    bundle = {}
    for table, (columns, key_size) in SCHEMAS.items():
        records = {}
        headers = columns.split()
        with (path / f"{table}.csv").open(newline="", encoding="utf-8") as stream:
            reader = csv.DictReader(stream)
            require(reader.fieldnames == headers, f"{path}/{table}: invalid header")
            for row in reader:
                require(None not in row and all(v is not None for v in row.values()),
                        f"{path}/{table}: malformed row {row}")
                key = tuple(row[k] for k in headers[:key_size])
                require(all(key) and key not in records, f"{path}/{table}: empty or duplicate key {key}")
                records[key] = row
        bundle[table] = records
    return bundle


def load_policy(path):
    """Read a versioned comparison policy and validate its declarations."""
    policy = json.loads(Path(path).read_text(encoding="utf-8"))
    require(policy["schema_version"] == "1.0", "unsupported policy version")
    require(policy["cases"], "policy has no cases")
    for case, rule in policy["cases"].items():
        require(rule["expected_status"] in ("optimal", "infeasible", "unbounded"),
                f"{case}: unsupported expected status")
        families = rule["nonunique_families"]
        require(isinstance(families, list) and all(isinstance(f, str) and f for f in families)
                and len(set(families)) == len(families), f"{case}: invalid nonunique families")
    overrides = policy.get("tolerances", {})
    require(set(overrides) <= set(DEFAULTS), "unknown tolerance")
    policy["provenance_files"] = (Path(path).parent / policy["provenance_file_list"]).read_text(encoding="utf-8").splitlines()
    policy["tolerances"] = {key: number(overrides.get(key, default), key)
                            for key, default in DEFAULTS.items()}
    require(all(v >= 0 for v in policy["tolerances"].values()), "negative tolerance")
    return policy


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def provenance(data_root, policy):
    """Verify the canonical build manifest, then hash the selected input and lineage files."""
    root = Path(data_root)
    manifest = json.loads((root / "data_manifest.json").read_text(encoding="utf-8"))
    require(manifest["case_id"] == policy["base_dataset"], "incorrect base dataset")
    for group in ("policy_sha256", "generated_sha256"):
        for path, expected in manifest[group].items():
            require(digest(root / path) == expected, f"manifest hash mismatch: {path}")
    variants = json.loads((root / "variants.json").read_text(encoding="utf-8"))["variants"]
    variant, = (v for v in variants if v["id"] == policy["variant_id"])
    require(variant["status"] == "materialized", "variant is not materialized")
    files = policy["provenance_files"]
    require(len(set(files)) == len(files) and "data_manifest.json" in files,
            "invalid provenance file list")
    return [(path, digest(root / path)) for path in files]


def close(actual, expected, absolute, relative, context):
    a, b = number(actual, context), number(expected, context)
    require(abs(a - b) <= max(absolute, relative * max(abs(a), abs(b))),
            f"{context}: {a} != {b} (abs={absolute}, rel={relative})")


def bounds(row):
    lower = number(row["lower"]) if row["lower"] else None
    upper = number(row["upper"]) if row["upper"] else None
    require(lower is None or upper is None or lower <= upper, f"reversed bounds: {row}")
    return lower, upper


def violation(value, lower, upper):
    """Nonnegative maximum violation, zero for a feasible scalar value."""
    return max(D(0), lower - value if lower is not None else D(0),
               value - upper if upper is not None else D(0))


def validate_bundle(bundle, policy):
    """Validate schema, keyed domains, statuses, affine model, and solution independently."""
    tol = policy["tolerances"]
    z = D(0)
    cases = policy["cases"]
    require(set(bundle["results"]) == {(case,) for case in cases}, "result case coverage mismatch")
    require(set(bundle["provenance"]) == {(p,) for p in policy["provenance_files"]},
            "provenance coverage mismatch")
    for row in bundle["provenance"].values():
        require(len(row["sha256"]) == 64 and all(c in "0123456789abcdef" for c in row["sha256"]),
                f"invalid digest: {row}")
    for table in set(SCHEMAS) - {"provenance"}:
        require(all(key[0] in cases for key in bundle[table]), f"{table}: unexpected case")
        for row in bundle[table].values():
            if "unit" in row:
                require(bool(row["unit"]), f"{table}: missing unit")
            if "index" in row and row["index"] != "-":
                axes = [p.split("=") for p in row["index"].split("|")]
                require(all(len(p) == 2 and all(p) for p in axes)
                        and len({p[0] for p in axes}) == len(axes), f"{table}: invalid index {row}")
    for row in bundle["inputs"].values():
        require(row["type"] in ("number", "text", "missing"), f"invalid input type: {row}")
        if row["type"] == "number":
            number(row["value"])
        elif row["type"] == "missing":
            require(not row["value"], f"missing input contains a value: {row}")
        else:
            require(bool(row["value"]), f"empty text input: {row}")
    for case, rule in cases.items():
        rows = {k: v for k, v in bundle["rows"].items() if k[0] == case}
        variables = {k: v for k, v in bundle["variables"].items() if k[0] == case}
        terms = {k: v for k, v in bundle["terms"].items() if k[0] == case}
        values = {k: v for k, v in bundle["values"].items() if k[0] == case}
        metrics = {k: v for k, v in bundle["metrics"].items() if k[0] == case}
        residuals = {k: v for k, v in bundle["residuals"].items() if k[0] == case}
        require(variables and rows and any(k[0] == case for k in bundle["inputs"]),
                f"{case}: missing model or input records")
        objective_keys = [k for k, v in rows.items() if v["sense"] in ("min", "max")]
        require(len(objective_keys) == 1, f"{case}: expected one objective")
        objective_key = objective_keys[0]
        constraints = set(rows) - {objective_key}
        require(set(rule["nonunique_families"]) <= {k[1] for k in variables},
                f"{case}: exemption names no variable family")
        for key, row in variables.items():
            require(row["domain"] in ("continuous", "integer", "binary"), f"{key}: unsupported domain")
            bounds(row)
        for key, row in rows.items():
            require(row["sense"] in ("constraint", "min", "max"), f"{key}: invalid row sense")
            lower, upper = bounds(row)
            number(row["constant"])
            if key == objective_key:
                require(lower is None and upper is None, f"{key}: objective has bounds")
            else:
                require(lower is not None or upper is not None, f"{key}: unconstrained row")
        support = {k: [] for k in rows}
        for key, term in terms.items():
            row_key = key[:3]
            var_key = (case, *key[3:])
            require(row_key in rows and var_key in variables, f"{key}: orphan coefficient")
            coefficient = number(term["coefficient"])
            require(coefficient != 0, f"{key}: explicit zero coefficient; omit sparse zeros")
            support[row_key].append((var_key, coefficient))
        outcome = bundle["results"][(case,)]
        require(outcome["status"] == rule["expected_status"], f"{case}: unexpected status")
        if outcome["status"] != "optimal":
            require(not outcome["objective"] and not values and not metrics and not residuals,
                    f"{case}: nonoptimal result contains solution values")
            continue
        require(set(values) == set(variables), f"{case}: missing or extra variable values (including zeros)")
        require(set(residuals) == constraints, f"{case}: residual coverage mismatch")
        solution = {}
        for key, row in values.items():
            var = variables[key]
            require(row["unit"] == var["unit"], f"{key}: variable unit mismatch")
            x = number(row["value"])
            solution[key] = x
            require(violation(x, *bounds(var)) <= tol["physical_abs"], f"{key}: variable bound violation")
            if var["domain"] != "continuous":
                require(abs(x - x.to_integral_value()) <= tol["integrality_abs"], f"{key}: integrality violation")
                if var["domain"] == "binary":
                    require(violation(x, z, D(1)) <= tol["integrality_abs"], f"{key}: invalid binary value")
        for key, row in rows.items():
            activity = number(row["constant"]) + sum((a * solution[k] for k, a in support[key]), z)
            if key == objective_key:
                cost_abs = tol["cost_abs"] if row["unit"] == "EUR" else tol["physical_abs"]
                cost_rel = tol["cost_rel"] if row["unit"] == "EUR" else z
                close(activity, outcome["objective"], cost_abs, cost_rel, f"{case}: reconstructed objective")
            else:
                reported = residuals[key]
                require(reported["unit"] == row["unit"], f"{key}: residual unit mismatch")
                actual = violation(activity, *bounds(row))
                r = number(reported["violation"])
                require(z <= r <= tol["physical_abs"] and actual <= tol["physical_abs"],
                        f"{key}: infeasible constraint or reported residual")
                close(actual, r, tol["physical_abs"], z, f"{key}: residual")
        cost_components = []
        for key, row in metrics.items():
            val = number(row["value"])
            require(row["kind"] in ("cost", "invariant"), f"{key}: invalid metric kind")
            if row["kind"] == "cost":
                require(row["unit"] == rows[objective_key]["unit"], f"{key}: cost component unit mismatch")
                cost_components.append(val)
        require(bool(cost_components), f"{case}: missing objective components")
        close(sum(cost_components, z), outcome["objective"], cost_abs, cost_rel, f"{case}: sum of cost components")


def compare_tables(expected, actual, policy, label="comparison"):
    """Compare two valid bundles by full business key, not row order."""
    tol = policy["tolerances"]
    zero = D(0)
    for table in SCHEMAS:
        left, right = expected[table], actual[table]
        require(set(left) == set(right), f"{label}/{table}: key coverage differs; missing={set(left)-set(right)}, extra={set(right)-set(left)}")
        for key, a in left.items():
            b = right[key]
            for field, value in a.items():
                context = f"{label}/{table}/{key}/{field}"
                if field not in NUMERIC.get(table, set()) or (table == "inputs" and a["type"] != "number"):
                    require(value == b[field], f"{context}: {value!r} != {b[field]!r}")
                elif not value or not b[field]:
                    require(value == b[field], f"{context}: missing-value mismatch")
                elif table == "values" and key[1] in policy["cases"][key[0]]["nonunique_families"]:
                    # Both allocations have already been checked independently for feasibility and optimal objective.
                    continue
                elif table in MODEL_TABLES:
                    close(value, b[field], tol["model_abs"], tol["model_rel"], context)
                elif table == "results" or (table == "metrics" and a["unit"] == "EUR"):
                    close(value, b[field], tol["cost_abs"], tol["cost_rel"], context)
                else:
                    close(value, b[field], tol["physical_abs"], zero, context)


def check(path, reference_path, policy):
    """Validate one actual bundle, its independent reference and their comparison."""
    reference = read_bundle(reference_path)
    actual = read_bundle(path)
    validate_bundle(reference, policy)
    validate_bundle(actual, policy)
    compare_tables(reference, actual, policy, f"{path} vs reference")
    return actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("bundles", type=Path, nargs="+")
    args = parser.parse_args()
    policy = load_policy(args.policy)
    bundles = [check(path, args.reference, policy) for path in args.bundles]
    for path in args.bundles:
        print(f"{path}: input, model, status, objective, values and feasibility verified")
    for other in bundles[1:]:
        compare_tables(bundles[0], other, policy, "direct cross-language comparison")
    print(f"{len(policy['cases'])} cases checked; {len(bundles)} solver bundle(s); comparison passed")


if __name__ == "__main__":
    main()
