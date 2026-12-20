"""Data and window-state handling for the Chapter 11.2 UC study."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

from uc_data import Case, VARIABLES, key, load_case

DATA = Path(__file__).resolve().parents[1] / "data/compass_16g/variants/16G-ADV-R"
WEEK = 168
WINDOW = 48
ADVANCE = 24
# A 0.1% relative MIP gap is a solver tolerance, not proof of exact optimality.
REL_GAP = 0.001
TIME_LIMIT = 120.0


@dataclass(frozen=True)
class Window:
    start: int
    end: int
    implemented_end: int

    @property
    def ids(self):
        return [f"n{i:03}" for i in range(self.start,self.end+1)]

    @property
    def kept(self):
        return self.ids[:self.implemented_end-self.start+1]

    @property
    def target(self):
        return f"n{WEEK:03}" if self.start <= WEEK <= self.end else None


def windows(case, length=WINDOW, advance=ADVANCE):
    """Return chronological, non-overlapping implemented parts and wrapped look-ahead."""
    if case == "full":
        return [Window(1,WEEK,WEEK)]
    if case != "rolling" or not 1 <= advance <= length <= WEEK:
        raise ValueError("Require 1 <= advance <= length <= 168 and a known case")
    return [Window(i,i+length-1,min(i+advance-1,WEEK)) for i in range(1,WEEK+1,advance)]


def load_week(directory=DATA):
    c = load_case("week",directory)
    if c.n != [f"n{i:03}" for i in range(1,WEEK+1)] or any(c.h(i,"pDuration")!=1 for i in c.n):
        raise ValueError("Expected consecutive one-hour week")
    for g in c.t:
        r=c.assets[g]
        if r["pInitialCommitment"] not in (0,1) or min(r["pMinUpTime"],r["pMinDownTime"],r["pInitialUpTime"],r["pInitialDownTime"]) < 0:
            raise ValueError(f"Invalid initial commitment history for {g}")
    for g in c.e:
        r=c.assets[g]
        if not r["pMinStorage"] <= r["pInitialStorage"] <= r["pMaxStorage"] or r["pTerminalStorage"] != r["pInitialStorage"]:
            raise ValueError(f"Invalid cyclic storage target for {g}")
    return c


def subcase(week, window, assets):
    """Copy carried boundary state; supply original or cyclically repeated input profiles."""
    source={i:week.n[(int(i[1:])-1)%WEEK] for i in window.ids}
    return Case(week.label,deepcopy(assets),{i:week.time[k] for i,k in source.items()},
                {(i,g):week.profile[k,g] for i,k in source.items() for g in week.g})


def domains(c):
    """Yield all UC variable keys in stable business-key order."""
    groups={"g":c.g,"t":c.t,"gu":c.gu,"gd":c.gu,"e":c.e}
    for family, (_,axis) in VARIABLES.items():
        for i in c.n:
            for g in ([""] if axis=="-" else c.pump if family=="vStorageMode" else groups[axis]):
                yield family,i,g


def solution_key(family,i,g=""):
    axis=VARIABLES[family][1]
    return family,key(axis,i if axis=="-" else (i,g))


def carry(case, x, kept):
    """Return new asset records from committed hours only; reset ages only at transitions."""
    carried=deepcopy(case.assets)
    for i in kept:
        for g in case.t:
            r=carried[g]
            u=x[solution_key("vCommitment",i,g)]
            if abs(u-round(u))>1e-6:
                raise ValueError(f"Fractional commitment at {i}/{g}")
            u=round(u)
            age_field="pInitialUpTime" if u else "pInitialDownTime"
            age=(r[age_field] if u==r["pInitialCommitment"] else 0)+case.h(i,"pDuration")
            r.update(pInitialCommitment=u,pInitialOutput=x[solution_key("vOutput",i,g)],
                     pInitialUpTime=age if u else 0,pInitialDownTime=0 if u else age)
        for g in case.e:
            carried[g]["pInitialStorage"]=x[solution_key("vStorage",i,g)]
    return carried


def boundary_rows(c):
    for g in c.t:
        for field in ("pInitialCommitment","pInitialOutput","pInitialUpTime","pInitialDownTime"):
            yield g,field,c.a(g,field)
    for g in c.e:
        yield g,"pInitialStorage",c.a(g,"pInitialStorage")
