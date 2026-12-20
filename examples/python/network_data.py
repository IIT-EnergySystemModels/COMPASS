"""Shared input contract for the 16G-NET one-hour network example."""
from __future__ import annotations
import csv
from dataclasses import dataclass
from math import isfinite, isclose
from pathlib import Path

VARIANTS = Path(__file__).resolve().parents[1]/"data/compass_16g/variants"
ED = VARIANTS/"16G-ED"
NET = VARIANTS/"16G-NET"
CASES = ("copperplate","transport","dc","ptdf","transport_tight","dc_tight","security")
DC_CASES = ("dc","ptdf","dc_tight","security")
ANGLE_CASES = ("dc","dc_tight","security")


@dataclass(frozen=True)
class Asset:
    name: str
    bus: str
    maximum: float
    cost: float


@dataclass(frozen=True)
class Line:
    name: str
    origin: str
    destination: str
    limit: float
    reactance: float


@dataclass(frozen=True)
class Study:
    buses: tuple[str,...]
    assets: tuple[Asset,...]
    lines: tuple[Line,...]
    demand: dict[str,float]
    duration: float
    scenario: str
    interval: str
    base_power: float
    reference: str
    tightened_line: str
    tightened_limit: float

    def limits(self, case):
        if case not in CASES:
            raise ValueError(f"Unknown network case {case}")
        return {l.name:(self.tightened_limit if case.endswith("_tight") and l.name==self.tightened_line else l.limit)
                for l in self.lines}


def rows(path, fields):
    with path.open(newline="",encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != fields.split():
            raise ValueError(f"Unexpected columns: {path}")
        result = list(reader)
    if not result or any(None in r or any(v is None or not v for v in r.values()) for r in result):
        raise ValueError(f"Empty/missing fields: {path}")
    return result


def number(value, *, positive=False):
    v=float(value)
    if not isfinite(v) or (v<=0 if positive else v<0):
        raise ValueError(f"Invalid {'positive' if positive else 'nonnegative'} number {value}")
    return v


def unique(records,key):
    values=[r[key] for r in records]
    if len(values)!=len(set(values)):
        raise ValueError(f"Duplicate identifiers: {key}")
    return values


def connected(buses, lines):
    seen={buses[0]}
    while True:
        expanded=seen|{l.destination for l in lines if l.origin in seen}|{l.origin for l in lines if l.destination in seen}
        if expanded==seen:
            return seen==set(buses)
        seen=expanded


def load_study(net=NET, ed=ED):
    """Read overlay and original ED rows; reject missing IDs, invalid units and islands."""
    b_rows=rows(net/"buses.csv","b pDemandShare description")
    buses=tuple(unique(b_rows,"b"))
    shares={r["b"]:number(r["pDemandShare"]) for r in b_rows}
    if not isclose(sum(shares.values()),1.,abs_tol=1e-12,rel_tol=0):
        raise ValueError("Demand shares must sum to one")
    m_rows=rows(net/"asset_bus.csv","g b")
    unique(m_rows,"g")
    mapping={r["g"]:r["b"] for r in m_rows}
    g_rows=rows(ed/"generators.csv","g technology pMaxOutput pVariableCost")
    ids=unique(g_rows,"g")
    if set(mapping)!=set(ids) or any(b not in buses for b in mapping.values()):
        raise ValueError("Generator mapping must cover the ED fleet and valid buses")
    assets=tuple(Asset(r["g"],mapping[r["g"]],number(r["pMaxOutput"]),number(r["pVariableCost"])) for r in g_rows)
    l_rows=rows(net/"lines.csv","l pFromBus pToBus pLineCapacity pReactance")
    unique(l_rows,"l")
    lines=tuple(Line(r["l"],r["pFromBus"],r["pToBus"],number(r["pLineCapacity"],positive=True),
                     number(r["pReactance"],positive=True)) for r in l_rows)
    if any(l.origin not in buses or l.destination not in buses or l.origin==l.destination for l in lines):
        raise ValueError("Invalid line endpoints")
    if not connected(buses,lines):
        raise ValueError("This teaching solver expects a connected base network")
    sys,=rows(net/"system.csv","pBasePower reference_bus tightened_line tightened_capacity_MW")
    base=number(sys["pBasePower"],positive=True)
    tight=number(sys["tightened_capacity_MW"],positive=True)
    if sys["reference_bus"] not in buses or not any(l.name==sys["tightened_line"] and tight<l.limit for l in lines):
        raise ValueError("Invalid reference bus or tightened line")
    d,=rows(ed/"demand.csv","sc n pDemand pDuration")
    total=number(d["pDemand"])
    demand={b:total*shares[b] for b in buses}
    return Study(buses,assets,lines,demand,number(d["pDuration"],positive=True),d["sc"],d["n"],
                 base,sys["reference_bus"],sys["tightened_line"],tight)
