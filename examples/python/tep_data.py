"""Validate the 16G-TEP overlay and prepare fixed-generation annual states."""
from __future__ import annotations
from dataclasses import dataclass
import math
from pathlib import Path
from gep_data import load_study as load_gep, records, number

DATA = Path(__file__).resolve().parents[1] / "data/compass_16g/variants"
CASES = ("no_build","transport","dc","relaxed","high_cost","transport_evaluated")
DC_CASES = tuple(c for c in CASES if c!="transport")


@dataclass(frozen=True)
class Line:
    name: str
    origin: str
    destination: str
    limit: float
    reactance: float
    annual_cost: float

    @property
    def candidate(self):
        return self.annual_cost > 0


@dataclass(frozen=True)
class Study:
    buses: tuple[str,...]
    assets: tuple[str,...]
    states: tuple[tuple[str,str],...]
    mapping: dict[str,str]
    lines: tuple[Line,...]
    maximum: dict
    cost: dict
    demand: dict
    hours: dict
    penalty: float
    base: float
    reference: str
    big_m: dict
    fixed_generation_cost: float
    high_cost_multiplier: float

    @property
    def candidates(self):
        return tuple(l.name for l in self.lines if l.candidate)

    @property
    def existing(self):
        return tuple(l.name for l in self.lines if not l.candidate)

    def multiplier(self,case):
        return self.high_cost_multiplier if case=="high_cost" else 1.


def path_bounds(buses, lines, base):
    """Shortest existing-path sum of valid angle-difference bounds, in radians."""
    d = {(i,j):0. if i==j else math.inf for i in buses for j in buses}
    for l in lines:
        if not l.candidate:
            bound=l.limit*l.reactance/base
            d[l.origin,l.destination]=d[l.destination,l.origin]=min(d[l.origin,l.destination],bound)
    for k in buses:
        for i in buses:
            for j in buses:
                d[i,j]=min(d[i,j],d[i,k]+d[k,j])
    if not all(math.isfinite(v) for v in d.values()):
        raise ValueError("Existing network must be connected to derive candidate angle bounds")
    return d


def load_study(directory=DATA):
    """Read immutable GEP and NET inputs plus the transmission overlay."""
    d=Path(directory)
    gep=load_gep("base",d/"16G-GEP")
    b_rows=records("buses",d/"16G-NET")
    buses=tuple(r["b"] for r in b_rows)
    shares={r["b"]:number(r["pDemandShare"]) for r in b_rows}
    if len(shares)!=len(buses) or not math.isclose(sum(shares.values()),1.):
        raise ValueError("Invalid bus demand shares")
    m_rows=records("asset_bus",d/"16G-NET")
    mapping={r["g"]:r["b"] for r in m_rows}
    fixed=records("fixed_generation",d/"16G-TEP")
    fractions={r["g"]:number(r["fraction"]) for r in fixed}
    if (len(mapping)!=len(m_rows) or len(fractions)!=len(fixed) or set(fractions)!=set(gep.candidates)
        or set(mapping)&set(fractions) or any(v not in (0,1) for v in fractions.values())):
        raise ValueError("Invalid fixed generation portfolio or mapping")
    mapping.update({r["g"]:r["b"] for r in fixed})
    if set(mapping)!=set(gep.assets) or not set(mapping.values())<=set(buses):
        raise ValueError("Generator locations must cover the GEP fleet")
    lines=[]
    for candidate,source in ((False,d/"16G-NET"),(True,d/"16G-TEP")):
        for r in records("candidates" if candidate else "lines",source):
            line=Line(r["l"],r["pFromBus"],r["pToBus"],number(r["pLineCapacity"]),
                      number(r["pReactance"]),number(r["pLineInvestmentCost"]) if candidate else 0.)
            if (line.origin not in buses or line.destination not in buses or line.origin==line.destination
                or min(line.limit,line.reactance)<=0 or candidate!=line.candidate):
                raise ValueError(f"Invalid line {line.name}")
            lines.append(line)
    if len({l.name for l in lines})!=len(lines) or not any(l.candidate for l in lines):
        raise ValueError("Line IDs must be unique and candidate set nonempty")
    system,=records("system",d/"16G-NET")
    base=number(system["pBasePower"]); ref=system["reference_bus"]
    multiplier=number(records("system",d/"16G-TEP")[0]["high_cost_multiplier"])
    if base<=0 or ref not in buses or multiplier<=1:
        raise ValueError("Invalid base, reference or cost multiplier")
    bounds=path_bounds(buses,lines,base)
    big_m={l.name:base/l.reactance*bounds[l.origin,l.destination] for l in lines if l.candidate}
    capacity={g:a["pExistingPowerCapacity"]+a["pMaxNewCapacity"]*fractions.get(g,0.)
              for g,a in gep.assets.items()}
    fixed_cost=sum(a["pAnnualInvestmentCost"]*a["pMaxNewCapacity"]*fractions.get(g,0.)
                   for g,a in gep.assets.items())
    return Study(buses,tuple(gep.assets),tuple(gep.states),mapping,tuple(lines),
                 {(k,g):gep.availability[k][g]*capacity[g] for k in gep.states for g in gep.assets},
                 {g:a["pVariableCost"] for g,a in gep.assets.items()},
                 {(k,b):r["pDemand"]*shares[b] for k,r in gep.states.items() for b in buses},
                 {k:gep.hours(k) for k in gep.states},gep.penalty,base,ref,big_m,fixed_cost,multiplier)
