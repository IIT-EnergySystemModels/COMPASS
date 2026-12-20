"""Shared 16G-ADV-I inputs and information-node construction."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import math
from gep_data import load_study as load_gep, records, number

DATA = Path(__file__).resolve().parents[1] / "data/compass_16g/variants/16G-ADV-I"
CASES = ("det", "weather", "pathway", "both")


@dataclass(frozen=True)
class Node:
    parent: str
    year: int
    probability: float
    scale: float
    discount: float
    weather_mode: str


@dataclass
class Study:
    case: str
    assets: dict
    candidates: list
    nodes: dict[str, Node]
    states: list[tuple[str, str, str]]
    demand: dict
    availability: dict
    hours: dict
    penalty: float


def load_study(case, directory=DATA):
    """Read shared node/asset tables and derive matched mean or weather profiles."""
    if case not in CASES:
        raise ValueError(f"Unknown multi-year case {case}")
    base = load_gep("base", directory.parent / "16G-GEP")
    nodes = {}
    for r in records("nodes", directory):
        if r["case_id"] != case:
            continue
        k = r["node"]
        if k in nodes:
            raise ValueError(f"Duplicate node {case}/{k}")
        nodes[k] = Node(r["parent"], int(r["year"]), number(r["probability"]),
                        number(r["demand_scale"]), number(r["discount"]), r["weather_mode"])
    expected = ["Y1", "Low", "High"] if case in ("pathway", "both") else ["Y1", "Y2"]
    if list(nodes) != expected or nodes["Y1"] != Node("-", 1, 1, 1, 1, nodes["Y1"].weather_mode):
        raise ValueError(f"Invalid planning nodes/root: {case}")
    mode = "stochastic" if case in ("weather", "both") else "mean"
    for k, r in nodes.items():
        if r.weather_mode != mode or r.probability <= 0 or r.scale <= 0:
            raise ValueError(f"Invalid weather/probability/demand at {case}/{k}")
        if k != "Y1" and (r.parent != "Y1" or r.year != 2 or not math.isclose(r.discount, 1/1.04)):
            raise ValueError(f"Invalid year-two node: {case}/{k}")
    if not math.isclose(sum(r.probability for k, r in nodes.items() if k != "Y1"), 1):
        raise ValueError("Year-two node probabilities must sum to one")
    weather_assets = [r["g"] for r in records("weather_assets", directory)]
    if len(set(weather_assets)) != len(weather_assets) or not set(weather_assets) <= base.assets.keys():
        raise ValueError("Invalid weather-sensitive asset IDs")
    scenarios = list(dict.fromkeys(sc for sc, _ in base.states))
    intervals = list(dict.fromkeys(n for _, n in base.states))
    if set(base.states) != {(sc, n) for sc in scenarios for n in intervals}:
        raise ValueError("Incomplete GEP scenario/interval product")
    probs = {sc: base.states[sc, intervals[0]]["pScenarioProbability"] for sc in scenarios}
    physical = {n: base.states[scenarios[0], n]["pDuration"] * base.states[scenarios[0], n]["base_weight"] for n in intervals}
    if any(not math.isclose(base.states[sc,n]["pDuration"] * base.states[sc,n]["base_weight"], physical[n])
           for sc in scenarios for n in intervals):
        raise ValueError("Weather scenarios must have matched conditional hours")
    mean_demand = {n: sum(probs[sc]*base.states[sc,n]["pDemand"] for sc in scenarios) for n in intervals}
    mean_av = {(n,g):sum(probs[sc]*base.availability[sc,n][g] for sc in scenarios)
               for n in intervals for g in base.assets}
    states, demand, availability, hours = [], {}, {}, {}
    for node, r in nodes.items():
        weather = probs if r.weather_mode == "stochastic" else {"mean": 1.0}
        for sc, p in weather.items():
            for n in intervals:
                k = node, sc, n
                states.append(k)
                demand[k] = r.scale*mean_demand[n]
                hours[k] = p*physical[n]
                availability[k] = {g: (base.availability[sc,n][g] if sc != "mean" and g in weather_assets
                                       else mean_av[n,g]) for g in base.assets}
    for node in nodes:
        if not math.isclose(sum(hours[k] for k in states if k[0] == node), 8736, abs_tol=1e-6):
            raise ValueError(f"Invalid conditional hours at {node}")
    return Study(case, base.assets, base.candidates, nodes, states, demand, availability, hours, base.penalty)
