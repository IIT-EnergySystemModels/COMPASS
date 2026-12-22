"""Deterministic teaching comparison of time aggregation on the accepted ADV-R week.

No optimisation package is needed: the one-technology firm-capacity
planning problem has a closed-form solution. The period clustering is
small enough to enumerate exactly for this seven-day example, not a
recommended large-scale implementation of k-means or k-medoids.
Run with --check to compare the committed CSVs and manifest byte-for-byte.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import itertools
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "variants/16G-ADV-R"
DEST = HERE / "variants/16G-AGG-T"
N = 168
H = 24
PROFILES = ("demand_MW", "wind_MW", "solar_MW")
CAP_COST = 1000.0  # EUR/MW for this synthetic week (not an annual cost)
VAR_COST = 50.0  # EUR/MWh
ENS_COST = 3000.0  # EUR/MWh; only used for original-timeline replay


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_csv(name):
    with (SOURCE / name).open(newline="") as f:
        return list(csv.DictReader(f))


def mean(points):
    require(bool(points), "empty group")
    return tuple(math.fsum(v) / len(v) for v in zip(*points))


def load_profiles():
    manifest = json.loads((SOURCE / "manifest.json").read_text())
    require(manifest["scenario"] == "WS003", "unexpected source scenario")
    for name in ("intervals.csv", "assets.csv", "availability.csv"):
        require(sha(SOURCE / name) == manifest["generated_sha256"][name],
                f"source hash differs: {name}")
    intervals = read_csv("intervals.csv")
    require(len(intervals) == N and [r["n"] for r in intervals] ==
            [f"n{i+1:03d}" for i in range(N)], "expected ordered 168 hours")
    require(all(r["case_id"] == "week" and float(r["pDuration"]) == 1 for r in intervals),
            "expected 1 h intervals of the accepted week")
    assets = read_csv("assets.csv")
    tech = {r["g"]: r["technology"] for r in assets}
    require(len(tech) == len(assets), "duplicate asset")
    data = {}
    for r in read_csv("availability.csv"):
        key = (r["n"], r["g"])
        require(key not in data, "duplicate availability key")
        require(r["case_id"] == "week" and r["g"] in tech, "unexpected availability row")
        data[key] = float(r["pMaxOutput"])
    points = []
    for r in intervals:
        p = (float(r["pDemand"]), *[math.fsum(data[r["n"], g] for g in tech
                                              if tech[g] == k) for k in ("Wind", "Solar")])
        require(all(math.isfinite(x) and x >= 0 for x in p), "invalid profile")
        points.append(p)
    return points


def normalized(points):
    # Range scaling gives each profile the same nominal scale. Constant
    # profiles contribute zero distance. Use the entire week's ranges once.
    mins = tuple(map(min, zip(*points)))
    ranges = tuple(max(v)-min(v) for v in zip(*points))
    return [tuple((x-lo)/span if span else 0.0 for x, lo, span in zip(p, mins, ranges))
            for p in points]


def squared_dist(x, y):
    return math.fsum((a-b)**2 for a, b in zip(x, y))


def day_vectors(points):
    return [tuple(itertools.chain.from_iterable(points[i:i+H]))
            for i in range(0, len(points), H)]


def centroids(days, vectors):
    # Enumerate all nonempty, unordered bipartitions (first day in group 1).
    first, *rest = days
    best = None
    for mask in range(1 << len(rest)):
        a = (first, *(d for j, d in enumerate(rest) if mask & (1 << j)))
        b = tuple(d for d in days if d not in a)
        if not b:
            continue
        centers = [mean([vectors[d] for d in group]) for group in (a, b)]
        sse = math.fsum(squared_dist(vectors[d], center)
                        for group, center in zip((a, b), centers) for d in group)
        candidate = (sse, a, b)
        if best is None or candidate < best:
            best = candidate
    require(best is not None, "no partition")
    return [best[1], best[2]]


def medoids(days, vectors):
    candidates = []
    for a, b in itertools.combinations(days, 2):
        reps = (a, b)
        assignment = [min(reps, key=lambda r: (squared_dist(vectors[d], vectors[r]), r))
                      if d not in reps else d for d in days]
        score = math.fsum(squared_dist(vectors[d], vectors[r])
                          for d, r in zip(days, assignment))
        candidates.append((score, reps, tuple(assignment)))
    _, reps, assignments = min(candidates)
    return [(tuple(d for d, a in zip(days, assignments) if a == r), r) for r in reps]


def segments(points, target):
    # Merge adjacent segments with smallest increase in normalized SSE
    # (Ward criterion). Only merge consecutive time intervals.
    groups = [[i] for i in range(N)]
    while len(groups) > target:
        def delta(j):
            a, b = groups[j:j+2]
            return len(a)*len(b)/(len(a)+len(b))*squared_dist(
                mean([points[i] for i in a]), mean([points[i] for i in b]))
        j = min(range(len(groups)-1), key=lambda k: (delta(k), k))
        groups[j:j+2] = [groups[j]+groups[j+1]]
    return groups


def residual(p):
    return p[0]-p[1]-p[2]


def firm(p):
    return max(0.0, residual(p))


def construct(points):
    # Each tuple is (original hour indices, representative profile,
    # physical interval duration h, occurrence count).
    all_indices = list(range(N))
    days = list(range(N//H))
    norm = normalized(points)
    vectors = day_vectors(norm)
    fixed = [list(range(i, i+3)) for i in range(0, N, 3)]
    # Three equal-frequency load bands, in descending demand order;
    # use the coincident means of wind and solar, not separately sorted profiles.
    sorted_indices = sorted(all_indices, key=lambda i: (-points[i][0], i))
    loads = [sorted_indices[i:i+56] for i in range(0, N, 56)]
    seg = segments(norm, 56)
    cluster_groups = centroids(days, vectors)
    peak_day = max(all_indices, key=lambda i: residual(points[i])) // H
    extreme_groups = centroids([d for d in days if d != peak_day], vectors)
    extreme_groups.append((peak_day,))

    def block(groups, sample=False, chronological=True):
        return [(g, points[g[0]] if sample else mean([points[i] for i in g]),
                 len(g) if chronological else 1, 1 if chronological else len(g)) for g in groups]

    def periods(clusters):
        result = []
        for group, medoid in clusters:
            for h in range(H):
                g = [d*H+h for d in group]
                p = points[medoid*H+h] if medoid is not None else mean([points[i] for i in g])
                result.append((g, p, 1, len(group)))
        return result

    return {
        "hourly": block([[i] for i in all_indices]),
        "load_levels": block(loads, chronological=False),
        "sample_3h": block(fixed, sample=True),
        "average_3h": block(fixed),
        "adaptive_segments": block(seg),
        "centroid_days": periods([(g, None) for g in cluster_groups]),
        "medoid_days": periods(medoids(days, vectors)),
        "extreme_plus_centroids": periods([(g, None) for g in extreme_groups]),
    }


def csv_bytes(header, rows):
    f = io.StringIO(newline="")
    w = csv.writer(f, lineterminator="\n")
    w.writerow(header)
    for row in rows:
        w.writerow([f"{x:.9f}" if isinstance(x, float) else x for x in row])
    return f.getvalue().encode()


def generate():
    points = load_profiles()
    methods = construct(points)
    profile_rows, map_rows, summary = [], [], []
    original = list(map(firm, points))
    base_sums = tuple(math.fsum(v) for v in zip(*points))
    original_peak = max(original)
    for name, blocks in methods.items():
        mapping = {}
        sums = [0.0]*3
        size = len(blocks)
        capacity = max(firm(p) for _, p, _, _ in blocks)
        training_mwh = 0.0
        for j, (ids, p, dt, w) in enumerate(blocks, start=1):
            require(len(ids) == dt*w, f"{name}: weight != original count")
            for i in ids:
                require(i not in mapping, f"{name}: duplicate hour")
                mapping[i] = j
            for k in range(3):
                sums[k] += dt*w*p[k]
            training_mwh += dt*w*firm(p)
            profile_rows.append([name, j, dt, w, dt*w, *p])
        require(set(mapping) == set(range(N)), f"{name}: incomplete original chronology")
        recon = [blocks[mapping[i]-1][1] for i in range(N)]
        require(all(math.isclose(sums[k], math.fsum(p[k] for p in recon), abs_tol=1e-7)
                    for k in range(3)), f"{name}: weighted totals differ from reconstruction")
        if name not in ("sample_3h", "medoid_days"):
            require(all(math.isclose(sums[k], base_sums[k], abs_tol=1e-7)
                        for k in range(3)), f"{name}: averaging failed to preserve energy")
        if name in ("hourly", "extreme_plus_centroids"):
            require(math.isclose(capacity, original_peak, abs_tol=1e-7),
                    f"{name}: peak not retained")
        for i in range(N):
            map_rows.append([name, f"n{i+1:03d}", mapping[i]])
        ens = math.fsum(max(r-capacity, 0.0) for r in original)
        dispatch = math.fsum(min(r, capacity) for r in original)
        require(math.isclose(dispatch+ens, math.fsum(original), abs_tol=1e-7),
                f"{name}: replay energy not reconciled")
        reduced_cost = CAP_COST*capacity + VAR_COST*training_mwh
        replay_cost = CAP_COST*capacity + VAR_COST*dispatch + ENS_COST*ens
        ramp = max(abs(residual(b)-residual(a)) for a,b in zip(recon,recon[1:]))
        summary.append([name, size, sum(dt*w for _,_,dt,w in blocks), *sums,
                        capacity, ens, reduced_cost, replay_cost, ramp])
    outputs = {
        "profiles.csv": csv_bytes(["method", "step", "duration_h", "occurrences", "represented_hours",
                                    *PROFILES], profile_rows),
        "mapping.csv": csv_bytes(["method", "source_interval", "step"], map_rows),
        "summary.csv": csv_bytes(["method", "model_steps", "represented_hours", "demand_MWh",
                                   "wind_MWh", "solar_MWh", "firm_capacity_MW", "replay_ENS_MWh",
                                   "reduced_cost_EUR", "replay_cost_EUR", "reconstructed_max_ramp_MW_per_h"],
                                  summary),
    }
    source_files = ["assets.csv", "intervals.csv", "availability.csv", "manifest.json"]
    manifest = {
        "id": "16G-AGG-T",
        "predecessor": "16G-ADV-R",
        "scenario": "WS003",
        "scope": "Illustrative analytic firm-capacity sizing, not a full GEP/UC/storage solve",
        "source_sha256": {f"variants/16G-ADV-R/{name}": sha(SOURCE / name) for name in source_files},
        "builder_sha256": sha(Path(__file__)),
        "synthetic_costs": {"EUR_per_MW_week": CAP_COST, "EUR_per_MWh": VAR_COST,
                            "replay_shortfall_EUR_per_MWh": ENS_COST},
        "methods": {"load_levels": "three demand-ranked groups of 56 hours with coincident profile means",
                    "sample_3h": "first hour of each consecutive 3-hour block",
                    "average_3h": "mean of each consecutive 3-hour block",
                    "adaptive_segments": "adjacent Ward merges of normalized profiles until 56 segments remain",
                    "centroid_days": "minimum-SSE two-cluster partition by exhaustive enumeration",
                    "medoid_days": "minimum-SSE two real days by exhaustive enumeration",
                    "extreme_plus_centroids": "exact day of largest residual demand plus two centroids of remaining six"},
        "clustering": "range normalize demand, wind and solar separately over the source week; equal squared-distance weights",
        "generated_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in outputs.items()},
    }
    outputs["manifest.json"] = (json.dumps(manifest, indent=2)+"\n").encode()
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, data in generate().items():
        path = DEST / name
        if args.check:
            require(path.read_bytes() == data, f"stale artifact {path}")
        else:
            DEST.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    print("16G-AGG-T: 168 source hours, all mappings, weights, totals and replay checks passed")


if __name__ == "__main__":
    main()
