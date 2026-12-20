"""Input contract for the shared 16G-GEP annual accounting study."""
from __future__ import annotations
import csv
from dataclasses import dataclass
from pathlib import Path
import math

DATA = Path(__file__).resolve().parents[1] / "data/compass_16g/variants/16G-GEP"
CASES = ("no_build", "base", "relaxed", "peak")


def records(name, directory=DATA):
    with (directory / (name + ".csv")).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def number(value):
    x = float(value)
    if not math.isfinite(x) or x < 0:
        raise ValueError(f"Expected finite nonnegative coefficient: {value}")
    return x


@dataclass
class Study:
    case: str
    assets: dict
    candidates: list
    states: dict
    availability: dict
    penalty: float

    @property
    def binary(self):
        return self.case != "relaxed"

    def hours(self, state):
        r = self.states[state]
        return r["pScenarioProbability"] * r["pDuration"] * r["peak_weight" if self.case == "peak" else "base_weight"]


def load_study(case, directory=DATA):
    if case not in CASES:
        raise ValueError(f"Unknown GEP case {case}")
    assets = {}
    for r in records("assets", directory):
        g = r["g"]
        if g in assets:
            raise ValueError(f"Duplicate asset {g}")
        assets[g] = {k: number(v) for k, v in r.items() if k.startswith("p")}
    candidates = [g for g, a in assets.items() if a["pMaxNewCapacity"] > 0]
    if not candidates or any((assets[g]["pExistingPowerCapacity"] > 0) == (g in candidates) for g in assets):
        raise ValueError("Existing and candidate capacities must be disjoint and positive")
    states = {}
    for r in records("states", directory):
        key = r["sc"], r["n"]
        if key in states:
            raise ValueError(f"Duplicate state {key}")
        states[key] = {k: number(v) for k, v in r.items() if k not in ("sc", "n")}
    probs = {}
    for (sc, _), r in states.items():
        p = r["pScenarioProbability"]
        if not 0 < p <= 1 or r["pDuration"] <= 0 or probs.setdefault(sc, p) != p:
            raise ValueError("Invalid scenario probabilities/duration")
    if not math.isclose(sum(probs.values()), 1):
        raise ValueError("Scenario probabilities do not sum to one")
    for sc in probs:
        for field in ("base_weight", "peak_weight"):
            total = sum(r[field]*r["pDuration"] for k, r in states.items() if k[0] == sc)
            if not math.isclose(total, 8736, abs_tol=1e-6):
                raise ValueError(f"{sc}: {field} does not represent 8736 hours")
    availability = {}
    for r in records("availability", directory):
        key = r["sc"], r["n"]
        if key in availability or set(r) != {"sc", "n", *assets}:
            raise ValueError(f"Invalid availability key/columns {key}")
        availability[key] = {g: number(r[g]) for g in assets}
        if any(v > 1 for v in availability[key].values()):
            raise ValueError(f"Availability above one at {key}")
    if availability.keys() != states.keys():
        raise ValueError("Availability/state key mismatch")
    penalty, = records("system", directory)
    return Study(case, assets, candidates, states, availability, number(penalty["pUnservedEnergyCost"]))
