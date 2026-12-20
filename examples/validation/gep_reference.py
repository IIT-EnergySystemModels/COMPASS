"""Independent merit-order enumeration and solution audit for 16G-GEP.

Only regeneration of the relaxed continuous optimum needs SciPy. The binary
reference uses enumeration of all 2^3 portfolios and exact dispatch by merit order.
"""
from __future__ import annotations
import argparse
import itertools
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"python"))
from gep_data import CASES, load_study, records

FIXTURE = HERE / "gep_reference_objectives.json"
TOL = 1e-5


def merit(s, capacity):
    invest = sum(s.assets[g]["pAnnualInvestmentCost"] * capacity[g] for g in s.candidates)
    order = sorted(s.assets, key=lambda g: s.assets[g]["pVariableCost"])
    operation, shortage = 0., 0.
    assert s.penalty >= max(s.assets[g]["pVariableCost"] for g in order)
    for k, state in s.states.items():
        remaining = state["pDemand"]
        for g in order:
            cap = capacity.get(g, s.assets[g]["pExistingPowerCapacity"])
            output = min(remaining, cap * s.availability[k][g])
            remaining -= output
            operation += s.hours(k)*output*s.assets[g]["pVariableCost"]
        shortage += s.hours(k)*remaining
    return {"objective": invest+operation+shortage*s.penalty, "investment": invest,
            "generation": operation, "shortage_cost": shortage*s.penalty,
            "unserved_mwh": shortage, "capacity": capacity}


def binary_reference(s):
    portfolios = [merit(s, dict(zip(s.candidates, sizes))) for sizes in itertools.product(
        *[(0.,) if s.case == "no_build" else (0., s.assets[g]["pMaxNewCapacity"]) for g in s.candidates])]
    return min(portfolios, key=lambda r: r["objective"]), portfolios


def relaxed_reference(s):
    """Independent LP using capacity variables directly, without build fractions."""
    import numpy as np
    from scipy.optimize import linprog
    from scipy.sparse import lil_matrix
    cand, states, gens = s.candidates, list(s.states), list(s.assets)
    ng, nk, nc = len(gens), len(states), len(cand)
    count = nc+nk*(ng+1)
    c = np.zeros(count)
    eq = lil_matrix((nk,count)); ub = lil_matrix((nk*ng,count))
    rhs, limits, bounds = [], [], []
    for j, g in enumerate(cand):
        c[j] = s.assets[g]["pAnnualInvestmentCost"]
        bounds.append((0,s.assets[g]["pMaxNewCapacity"]))
    for i,k in enumerate(states):
        rhs.append(s.states[k]["pDemand"])
        for j,g in enumerate(gens):
            col = nc+i*(ng+1)+j
            eq[i,col] = 1
            ub[i*ng+j,col] = 1
            if g in cand:
                ub[i*ng+j,cand.index(g)] = -s.availability[k][g]
            limits.append(s.availability[k][g]*s.assets[g]["pExistingPowerCapacity"])
            c[col] = s.hours(k)*s.assets[g]["pVariableCost"]
            bounds.append((0,None))
        col = nc+i*(ng+1)+ng
        eq[i,col] = 1
        c[col] = s.hours(k)*s.penalty
        bounds.append((0,rhs[-1]))
    sol = linprog(c,A_eq=eq.tocsr(),b_eq=rhs,A_ub=ub.tocsr(),b_ub=limits,bounds=bounds,method="highs")
    if not sol.success:
        raise RuntimeError(sol.message)
    r = merit(s, dict(zip(cand, map(float,sol.x[:nc]))))
    assert math.isclose(r["objective"],sol.fun,rel_tol=1e-10,abs_tol=.02)
    return r


def close(a,b,abs_tol=.05):
    if not math.isclose(float(a),float(b),abs_tol=abs_tol,rel_tol=1e-9):
        raise ValueError(f"Mismatch: {a} != {b}")


def audit(directory, expected):
    """Recalculate every physical balance, limit and annual cost from output CSVs."""
    result = records("results",directory)
    builds = records("builds",directory)
    dispatch = records("dispatch",directory)
    if sorted(r["case_id"] for r in result) != sorted(CASES):
        raise ValueError("Missing/duplicate result case")
    if any(r["case_id"] not in CASES for r in builds+dispatch):
        raise ValueError("Unexpected case")
    for case in CASES:
        s = load_study(case)
        cap = {}
        for r in builds:
            if r["case_id"] != case:
                continue
            g = r["g"]
            if g not in s.candidates or g in cap:
                raise ValueError(f"Unexpected/duplicate build {g}")
            q,z = float(r["new_mw"]),float(r["fraction"])
            close(q,z*s.assets[g]["pMaxNewCapacity"],TOL)
            if not -TOL <= z <= 1+TOL or (s.binary and abs(z-round(z))>TOL):
                raise ValueError(f"Invalid build fraction {case}/{g}: {z}")
            if case=="no_build":
                close(z,0,TOL)
            cap[g]=q
        if set(cap)!=set(s.candidates):
            raise ValueError("Incomplete build coverage")
        invest = sum(s.assets[g]["pAnnualInvestmentCost"]*q for g,q in cap.items())
        generation, shortage = 0.,0.
        seen=set()
        for r in dispatch:
            if r["case_id"]!=case:
                continue
            k=r["sc"],r["n"]
            if k not in s.states or k in seen:
                raise ValueError(f"Unexpected/duplicate state {k}")
            seen.add(k)
            ens=float(r["unserved_mw"]); d=s.states[k]["pDemand"]
            if not -TOL <= ens <= d+TOL:
                raise ValueError(f"Invalid shortage {case}/{k}")
            total=ens
            for g in s.assets:
                q=float(r[g])
                lim=s.availability[k][g]*cap.get(g,s.assets[g]["pExistingPowerCapacity"])
                if not -TOL <= q <= lim+TOL:
                    raise ValueError(f"Output violates availability {case}/{k}/{g}")
                total+=q
                generation+=s.hours(k)*q*s.assets[g]["pVariableCost"]
            close(total,d,TOL)
            shortage+=s.hours(k)*ens
        if seen!=set(s.states):
            raise ValueError("Incomplete dispatch coverage")
        obj=invest+generation+shortage*s.penalty
        r,= [r for r in result if r["case_id"]==case]
        if r["status"]!="optimal":
            raise ValueError(f"Invalid status {case}")
        close(obj,r["objective"])
        close(obj,expected[case]["objective"])
        # Avoid imposing identical schedules/capacities if multiple optimal solutions exist.
        print(f"{directory.name} {case}: validated {len(seen)} balances, EUR {obj:,.6f}, shortage {shortage:,.3f} MWh")


def reference(regenerate=False):
    expected = json.loads(FIXTURE.read_text()) if not regenerate else {}
    for case in CASES:
        s = load_study(case)
        if case=="relaxed":
            if regenerate:
                expected[case]=relaxed_reference(s)
            else:
                close(merit(s,expected[case]["capacity"])["objective"],expected[case]["objective"])
        else:
            best,portfolios=binary_reference(s)
            if regenerate:
                expected[case]=best
            else:
                close(best["objective"],expected[case]["objective"])
            if case=="base":
                print("Enumerated base portfolios:", len(portfolios))
        print(case,expected[case])
    if regenerate:
        FIXTURE.write_text(json.dumps(expected,indent=2)+"\n")
    if expected["relaxed"]["objective"]>expected["base"]["objective"]+.05 or expected["base"]["objective"]>expected["no_build"]["objective"]+.05:
        raise ValueError("Invalid relaxation or no-build bound")
    return expected


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--regenerate",action="store_true")
    ap.add_argument("directories",type=Path,nargs="*")
    args=ap.parse_args()
    e=reference(args.regenerate)
    for d in args.directories:
        audit(d,e)
