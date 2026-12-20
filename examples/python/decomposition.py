"""Decomposition of the Chapter 6 16G-GEP (all algorithm costs in million EUR).

The hourly dispatch LP is projected exactly onto capacity by its dual price
envelope. The master and continuous pricing problems are solved with HiGHS.
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from gep_data import load_study

TOL = 1e-6  # million EUR = EUR 1
ITOL = 1e-7
LIMIT = 200


@dataclass
class Result:
    objective: float
    x: np.ndarray
    dual: np.ndarray


def solve(c, bounds, rows, *, binary=0, backend="pyomo"):
    """Minimize c'x subject to sparse (indices, coefficients, sense, rhs) rows."""
    if backend == "scipy":
        from scipy.optimize import Bounds, LinearConstraint, linprog, milp
        from scipy.sparse import coo_matrix

        def matrix(rr):
            i, j, v = [], [], []
            for k, (idx, a, _, _) in enumerate(rr):
                i.extend([k] * len(idx))
                j.extend(idx)
                v.extend(a)
            return coo_matrix((v, (i, j)), shape=(len(rr), len(c))).tocsc()

        if binary:
            rhs = np.array([r[3] for r in rows])
            lo = [r[3] if r[2] == "=" else -np.inf for r in rows]
            r = milp(c, integrality=[1]*binary+[0]*(len(c)-binary),
                     bounds=Bounds([b[0] for b in bounds], [b[1] if b[1] is not None else np.inf for b in bounds]),
                     constraints=LinearConstraint(matrix(rows), lo, rhs),
                     options={"mip_rel_gap": 0})
            dual = np.empty(0)
        else:
            eq = [r for r in rows if r[2] == "="]
            le = [r for r in rows if r[2] == "<="]
            r = linprog(c, A_ub=matrix(le) if le else None, b_ub=[r[3] for r in le] if le else None,
                        A_eq=matrix(eq) if eq else None, b_eq=[r[3] for r in eq] if eq else None,
                        bounds=bounds, method="highs")
            dual = np.asarray(r.eqlin.marginals)
        if not r.success:
            raise RuntimeError(r.message)
        return Result(float(r.fun), np.asarray(r.x), dual)

    import pyomo.environ as pyo
    from pyomo.contrib.appsi.solvers import Highs
    from pyomo.contrib.appsi.base import TerminationCondition

    m = pyo.ConcreteModel()
    m.x = pyo.Var(range(len(c)), bounds=lambda _, j: bounds[j])
    for j in range(binary):
        m.x[j].domain = pyo.Binary
    m.obj = pyo.Objective(expr=sum(float(a)*m.x[j] for j, a in enumerate(c) if a))
    m.eq = pyo.ConstraintList()
    m.le = pyo.ConstraintList()
    for idx, a, sense, rhs in rows:
        expr = sum(float(v)*m.x[int(j)] for j, v in zip(idx, a))
        if sense == "=":
            m.eq.add(expr == float(rhs))
        else:
            m.le.add(expr <= float(rhs))
    solver = Highs()
    solver.config.load_solution = False
    solver.config.time_limit = 120
    solver.highs_options.update({"threads": 1, "mip_rel_gap": 0.0, "mip_abs_gap": 0.0})
    result = solver.solve(m)
    if result.termination_condition != TerminationCondition.optimal:
        raise RuntimeError(f"HiGHS: {result.termination_condition}")
    solver.load_vars()
    dual = solver.get_duals(list(m.eq.values())) if not binary and len(m.eq) else {}
    return Result(pyo.value(m.obj), np.array([pyo.value(m.x[j]) for j in range(len(c))]),
                  np.array([dual[r] for r in m.eq.values()]) if dual else np.empty(0))


@dataclass
class Case:
    names: list
    scenarios: list
    probability: np.ndarray
    investment: np.ndarray
    envelopes: list
    pricing_rows: list

    @property
    def n(self):
        return len(self.names)

    @property
    def ns(self):
        return len(self.scenarios)


def load_case():
    s = load_study("base")
    names = s.candidates
    scenarios = list(dict.fromkeys(k[0] for k in s.states))
    prob = np.array([next(r["pScenarioProbability"] for k, r in s.states.items() if k[0] == sc) for sc in scenarios])
    invest = np.array([s.assets[g]["pMaxNewCapacity"]*s.assets[g]["pAnnualInvestmentCost"]/1e6 for g in names])
    prices = sorted({0., s.penalty, *(a["pVariableCost"] for a in s.assets.values())})
    # Each row is [intercept, slope_1, ..., slope_G] in million EUR.
    envelopes, pricing_rows = [], []
    for sc in scenarios:
        states = []
        for k, r in s.states.items():
            if k[0] != sc:
                continue
            h = s.hours(k)/1e6  # probability is already included
            lines = {}
            for p in prices:
                margin = {g: max(p-a["pVariableCost"], 0.)*s.availability[k][g] for g, a in s.assets.items()}
                b = h*(p*r["pDemand"]-sum(margin[g]*a["pExistingPowerCapacity"] for g, a in s.assets.items()))
                a = tuple(-h*margin[g]*s.assets[g]["pMaxNewCapacity"] for g in names)
                lines[a] = max(b, lines.get(a, -np.inf))
            states.append(np.array([[b, *a] for a, b in lines.items()]))
        envelopes.append(states)
        rows = []
        for t, lines in enumerate(states):
            for b, *a in lines:
                rows.append((list(range(len(names)))+[len(names)+t], [*a, -1.], "<=", -b))
        pricing_rows.append(rows)
    return Case(names, scenarios, prob, invest, envelopes, pricing_rows)


def oracle(case, sc, z, start=0, stop=None):
    """Exact weighted scenario cost and supporting affine cut [b, a]."""
    cut = np.zeros(case.n+1)
    for lines in case.envelopes[sc][start:stop]:
        cut += lines[np.argmax(lines[:, 0]+lines[:, 1:]@z)]
    return float(cut[0]+cut[1:]@z), cut


def policy(case, z):
    return float(case.investment@z+sum(oracle(case, s, z)[0] for s in range(case.ns)))


def bounds_for(case, fixed):
    return [(float(fixed[j]), float(fixed[j])) if j in fixed else (0., 1.) for j in range(case.n)]


def price(case, s, adjustment, fixed, backend):
    """Continuous local subproblem, including probability-prorated investment."""
    c = case.probability[s]*case.investment+adjustment
    if len(fixed) == case.n:
        z = np.array([fixed[j] for j in range(case.n)], dtype=float)
        return float(c@z+oracle(case, s, z)[0]), z
    nstate = len(case.envelopes[s])
    r = solve(np.r_[c, np.ones(nstate)], bounds_for(case, fixed)+[(0., None)]*nstate,
              case.pricing_rows[s], backend=backend)
    z = r.x[:case.n]
    true_value = float(c@z+oracle(case, s, z)[0])
    if abs(true_value-r.objective) > TOL:
        raise RuntimeError("Pricing objective disagrees with the dispatch oracle")
    return r.objective, z


def recover(case, copies, fixed, upper, incumbent):
    """Consensus repair: evaluate rounded mean and each rounded local solution."""
    candidates = [case.probability@copies, *copies]
    for x in candidates:
        z = (np.asarray(x) >= .5).astype(float)
        for j, val in fixed.items():
            z[j] = val
        cost = policy(case, z)
        if cost < upper:
            upper, incumbent = cost, z
    return upper, incumbent


def cut_row(cut, theta):
    return ([*range(len(cut)-1), theta], [*cut[1:], -1.], "<=", -cut[0])


def benders(case, multi, binary, backend, trace, *, sddp=False):
    """Integer/continuous L-shaped master; optional finite-tree SDDP."""
    name = "sddp_lp" if sddp else f"benders_{'multi' if multi else 'mono'}_{'mip' if binary else 'lp'}"
    ntheta = case.ns if multi else 1
    rows, tails = [], [[] for _ in range(case.ns)]
    upper, lower, best = np.inf, -np.inf, None
    calls = 0
    # Deterministic seed: forward-path sequence is reproducible by design.
    rng = np.random.default_rng(7)
    for it in range(1, LIMIT+1):
        r = solve(np.r_[case.investment, np.ones(ntheta)], [(0.,1.)]*case.n+[(0.,None)]*ntheta,
                  rows, binary=case.n if binary else 0, backend=backend)
        z = r.x[:case.n]
        lower = max(lower, r.objective)
        cuts, costs = [], []
        if sddp:
            sample = int(rng.choice(case.ns, p=case.probability))
            midpoint = len(case.envelopes[sample])//2
            # Forward conditional path; the sampled cost is NOT an upper bound.
            sampled = (oracle(case, sample, z, 0, midpoint)[0] +
                       oracle(case, sample, z, midpoint)[0])/case.probability[sample]
            calls += 2
        else:
            sample, sampled = "", ""
        for s in range(case.ns):
            if sddp:
                midpoint = len(case.envelopes[s])//2
                first, c1 = oracle(case, s, z, 0, midpoint)
                last, c2 = oracle(case, s, z, midpoint)
                tails[s].append(c2)
                active = max(tails[s], key=lambda c: c[0]+c[1:]@z)
                cuts.append(c1+active)
                costs.append(first+last)
                calls += 2
            else:
                q, cut = oracle(case, s, z)
                cuts.append(cut)
                costs.append(q)
                calls += 1
        objective = float(case.investment@z+sum(costs))
        if objective < upper:
            upper, best = objective, z.copy()
        trace.append((name, 0, it, lower, upper, len(rows), calls, sample, sampled))
        if upper-lower <= TOL:
            return (name, lower, upper, best, it, len(rows), 0, calls, "integer" if binary else "LP")
        if multi:
            rows.extend(cut_row(c, case.n+s) for s, c in enumerate(cuts))
        else:
            rows.append(cut_row(np.sum(cuts, axis=0), case.n))
    raise RuntimeError(f"{name}: iteration limit, not certified")


def column_generation(case, fixed, backend, trace, node=0, name="cg_lp"):
    """Dantzig-Wolfe LP with scenario copies and common investment consensus."""
    initial = np.array([fixed.get(j, 0) for j in range(case.n)], dtype=float)
    columns = [[(initial, case.probability[s]*case.investment@initial+oracle(case,s,initial)[0])]
               for s in range(case.ns)]
    lb, ub, best, calls = -np.inf, np.inf, initial, 0
    upper = policy(case, initial)
    for it in range(1, LIMIT+1):
        flat = [(s,z,f) for s, col in enumerate(columns) for z,f in col]
        rows = []
        for s in range(case.ns):
            idx = [j for j,(t,_,_) in enumerate(flat) if t == s]
            rows.append((idx, [1.]*len(idx), "=", 1.))
        for s in range(1,case.ns):
            for k in range(case.n):
                if k in fixed:
                    continue  # redundant fixed-coordinate consensus
                idx = [j for j,(t,z,_) in enumerate(flat) if t in (0,s) and z[k] != 0.]
                a = [flat[j][1][k]*(1 if flat[j][0] == s else -1) for j in idx]
                if not idx:
                    # Keep an explicit zero row so its dual is present.
                    idx, a = [0], [0.]
                rows.append((idx,a,"=",0.))
        r = solve(np.array([f for _,_,f in flat]), [(0.,None)]*len(flat), rows, backend=backend)
        alpha = r.dual[:case.ns]
        beta = np.zeros((case.ns,case.n))
        beta[1:, [k for k in range(case.n) if k not in fixed]] = r.dual[case.ns:].reshape(case.ns-1,case.n-len(fixed))
        z = sum((r.x[j]*x for j,(s,x,_) in enumerate(flat) if s == 0), start=np.zeros(case.n))
        # A consensus mixture is feasible for the continuous full problem.
        ub = min(ub, r.objective)
        upper, best = recover(case, np.repeat(z[None,:],case.ns,axis=0), fixed, upper,best)
        reduced, new = [], []
        for s in range(case.ns):
            adjustment = beta[1:].sum(axis=0) if s == 0 else -beta[s]
            p, x = price(case,s,adjustment,fixed,backend)
            calls += 1
            rc = p-alpha[s]
            reduced.append(rc)
            if rc < -TOL/case.ns:
                f = case.probability[s]*case.investment@x+oracle(case,s,x)[0]
                new.append((s,x,f))
        lb = max(lb, r.objective+sum(min(0.,v) for v in reduced))
        trace.append((name,node,it,lb,ub,len(flat),calls,"",""))
        if ub-lb <= TOL:
            return lb, ub, z, upper, best, it, len(flat), calls
        if not new:
            raise RuntimeError("CG stalled above tolerance")
        for s,x,f in new:
            columns[s].append((x,f))
    raise RuntimeError("CG iteration limit")


def lagrangian(case, fixed, backend, trace, node=0, name="lr_basic", iterations=30):
    """Dual ascent with a diminishing step; all subproblem optima give valid bounds."""
    mu = np.zeros((case.ns,case.n))
    lb = -np.inf
    best = np.array([fixed.get(j,0) for j in range(case.n)],dtype=float)
    upper = policy(case,best)
    copies = np.zeros_like(mu)
    for it in range(1,iterations+1):
        value = 0.
        for s in range(case.ns):
            adj = -mu[1:].sum(axis=0) if s == 0 else mu[s]
            v, copies[s] = price(case,s,adj,fixed,backend)
            value += v
        lb = max(lb,value)
        upper,best = recover(case,copies,fixed,upper,best)
        trace.append((name,node,it,lb,upper,0,it*case.ns,"",""))
        disagreement = copies[1:]-copies[0]
        if np.max(np.abs(disagreement)) <= ITOL or upper-lb <= TOL:
            break
        mu[1:] += 20./it**.6*disagreement
    return lb,upper,best,case.probability@copies,it,it*case.ns


def branch(case, algorithm, root, backend, trace, nodes):
    """Finite branch-and-bound on shared binary decisions, with decomposed bounds."""
    name = "branch_price" if algorithm == "cg" else "lr_branch"
    if algorithm == "cg":
        _, _, _, upper, incumbent, *_ = root
    else:
        _, upper, incumbent, *_ = root
    stack, count, total_it, total_size, total_calls = [{}], 0, 0, 0, 0
    terminal_bounds = []
    while stack:
        fixed = stack.pop()
        count += 1
        if len(fixed) == case.n:
            z = np.array([fixed[j] for j in range(case.n)],dtype=float)
            lb = value = policy(case,z)
            if value < upper:
                upper,incumbent = value,z
            action = "leaf"
        else:
            if algorithm == "cg":
                r = root if not fixed else column_generation(case,fixed,backend,trace,count,name)
                lb,_,z,feasible,x,it,size,calls = r
            else:
                r = root if not fixed else lagrangian(case,fixed,backend,trace,count,name,iterations=15)
                lb,feasible,x,z,it,calls = r
                size = 0
            total_it += it
            total_size += size
            total_calls += calls
            if feasible < upper:
                upper,incumbent = feasible,x
            if lb >= upper-TOL:
                action = "bound"
            elif algorithm == "cg" and np.max(np.abs(z-np.round(z))) <= ITOL:
                value = policy(case,np.round(z))
                if value < upper:
                    upper,incumbent = value,np.round(z)
                if value-lb > TOL:
                    raise RuntimeError("Integral CG solution not certified")
                action = "integral"
            else:
                j = max((j for j in range(case.n) if j not in fixed),key=lambda j:min(z[j],1-z[j]))
                stack.extend([{**fixed,j:0},{**fixed,j:1}])
                action = f"branch_{case.names[j]}"
        nodes.append((name,count,";".join(f"{case.names[j]}={v}" for j,v in sorted(fixed.items())),lb,upper,action))
        if not action.startswith("branch"):
            terminal_bounds.append(lb)
    return (name,min(upper,min(terminal_bounds)),upper,incumbent,total_it,total_size,count,total_calls,"integer")


def write_csv(path, header, rows):
    with path.open("w",newline="",encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def run(directory, backend="pyomo"):
    case = load_case()
    trace, nodes, summary = [], [], []
    for binary in (True,False):
        for multi in (False,True):
            summary.append(benders(case,multi,binary,backend,trace))
    cg = column_generation(case,{},backend,trace)
    summary.append(("cg_lp",cg[0],cg[1],cg[2],cg[5],cg[6],0,cg[7],"LP"))
    summary.append(("cg_repair",cg[0],cg[3],cg[4],cg[5],cg[6],0,cg[7],"integer heuristic"))
    lr = lagrangian(case,{},backend,trace)
    summary.append(("lr_basic",lr[0],lr[1],lr[2],lr[4],0,0,lr[5],"integer heuristic"))
    summary.append(branch(case,"cg",cg,backend,trace,nodes))
    summary.append(branch(case,"lr",lr,backend,trace,nodes))
    summary.append(benders(case,False,False,backend,trace,sddp=True))
    directory = Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    write_csv(directory/"summary.csv",["method","lower_eur","upper_eur",*case.names,"iterations","master_size","nodes","subproblem_calls","upper_domain"],
              [(n,lo*1e6,hi*1e6,*z,it,size,nn,calls,domain) for n,lo,hi,z,it,size,nn,calls,domain in summary])
    write_csv(directory/"trace.csv",["method","node","iteration","lower_eur","upper_eur","master_size","subproblem_calls","sample_index","sample_operating_meur"],
              [(n,node,it,lo*1e6,hi*1e6,size,calls,s,samp) for n,node,it,lo,hi,size,calls,s,samp in trace])
    write_csv(directory/"nodes.csv",["method","node","fixed","lower_eur","incumbent_eur","action"],
              [(n,node,f,lo*1e6,hi*1e6,action) for n,node,f,lo,hi,action in nodes])
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    parser.add_argument("--backend",choices=("pyomo","scipy"),default="pyomo")
    args = parser.parse_args()
    run(args.directory,args.backend)
