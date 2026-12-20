"""Network-constrained economic dispatch in Pyomo (and optional SciPy backend)."""
from __future__ import annotations
import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
import numpy as np

from network_data import CASES, DC_CASES, ANGLE_CASES, load_study, connected


@dataclass(frozen=True)
class Factors:
    incidence: np.ndarray   # positive at origin
    coefficient: np.ndarray # MW/rad
    isf: np.ndarray         # line by bus, withdrawal at reference
    lodf: np.ndarray        # line by outaged line; NaN if islanding
    reduced: list
    laplacian: np.ndarray


def factors(study):
    """Compute lossless DC sensitivities using a reduced linear solve, not an inverse."""
    A=np.zeros((len(study.buses),len(study.lines)))
    for j,l in enumerate(study.lines):
        A[study.buses.index(l.origin),j]=1
        A[study.buses.index(l.destination),j]=-1
    coefficient=np.array([study.base_power/l.reactance for l in study.lines])
    K=(A*coefficient)@A.T
    free=[i for i,b in enumerate(study.buses) if b!=study.reference]
    H=np.zeros((len(study.lines),len(study.buses)))
    H[:,free]=np.linalg.solve(K[np.ix_(free,free)],A[free,:]*coefficient).T
    T=H@A
    lodf=np.full_like(T,np.nan)
    for k in range(len(study.lines)):
        if not connected(study.buses,tuple(l for j,l in enumerate(study.lines) if j!=k)):
            continue
        denominator=1-T[k,k]
        if abs(denominator)<1e-10:
            raise ValueError(f"Ill-conditioned outage factor for {study.lines[k].name}")
        lodf[:,k]=T[:,k]/denominator
        lodf[k,k]=-1.
    return Factors(A,coefficient,H,lodf,free,K)


@dataclass
class Solution:
    objective: float
    dispatch: dict
    price: dict
    flow: dict
    angle: dict


def build_model(study, case, f):
    """Assemble fixed-network LP; PTDF uses global balance and explicit flow rows."""
    import pyomo.environ as pyo

    if case not in CASES:
        raise ValueError(case)
    m=pyo.ConcreteModel()
    m.g=pyo.Set(initialize=[g.name for g in study.assets],ordered=True)
    m.b=pyo.Set(initialize=study.buses,ordered=True)
    m.l=pyo.Set(initialize=[l.name for l in study.lines],ordered=True)
    asset={g.name:g for g in study.assets}
    line={l.name:l for l in study.lines}
    by_bus={b:[g.name for g in study.assets if g.bus==b] for b in m.b}
    incoming={b:[l.name for l in study.lines if l.destination==b] for b in m.b}
    outgoing={b:[l.name for l in study.lines if l.origin==b] for b in m.b}
    cap=study.limits(case)
    m.vOutput=pyo.Var(m.g,domain=pyo.NonNegativeReals,bounds=lambda _,g:(0,asset[g].maximum))
    m.eTotalCost=pyo.Objective(expr=sum(study.duration*asset[g].cost*m.vOutput[g] for g in m.g))
    if case=="copperplate":
        m.eSystemBalance=pyo.Constraint(expr=sum(m.vOutput[g] for g in m.g)==sum(study.demand.values()))
        return m
    m.vLineFlow=pyo.Var(m.l,bounds=lambda _,l:(-cap[l],cap[l]))
    if case=="ptdf":
        m.eSystemBalance=pyo.Constraint(expr=sum(m.vOutput[g] for g in m.g)==sum(study.demand.values()))
        H={(l.name,b):f.isf[j,i] for j,l in enumerate(study.lines) for i,b in enumerate(study.buses)}
        m.ePTDFFlow=pyo.Constraint(m.l,rule=lambda m,l:
            m.vLineFlow[l]-sum(H[l,b]*m.vOutput[g] for b in m.b for g in by_bus[b] if H[l,b]!=0)
            == -sum(H[l,b]*study.demand[b] for b in m.b))
        return m
    m.eBalance=pyo.Constraint(m.b,rule=lambda m,b:
        sum(m.vOutput[g] for g in by_bus[b])+sum(m.vLineFlow[l] for l in incoming[b])
        -sum(m.vLineFlow[l] for l in outgoing[b])==study.demand[b])
    if case in ANGLE_CASES:
        m.vVoltageAngle=pyo.Var(m.b,domain=pyo.Reals)
        m.vVoltageAngle[study.reference].fix(0.)
        m.eDCFlow=pyo.Constraint(m.l,rule=lambda m,l:
            m.vLineFlow[l]==study.base_power/line[l].reactance*
            (m.vVoltageAngle[line[l].origin]-m.vVoltageAngle[line[l].destination]))
    if case=="security":
        if not np.isfinite(f.lodf).all():
            raise ValueError("An islanding outage requires an explicit island model")
        idx={l.name:j for j,l in enumerate(study.lines)}
        m.pairs=pyo.Set(initialize=[(l,k) for k in m.l for l in m.l if l!=k],dimen=2)
        m.ePostOutageLimit=pyo.Constraint(m.pairs,rule=lambda m,l,k:
            (-cap[l],m.vLineFlow[l]+f.lodf[idx[l],idx[k]]*m.vLineFlow[k],cap[l]))
    return m


def solve_pyomo(study,case,f,solver_factory=None):
    """Check optimal LP and dual availability before extracting values."""
    import pyomo.environ as pyo
    from pyomo.contrib.appsi.base import TerminationCondition
    from pyomo.contrib.appsi.solvers import Highs
    m=build_model(study,case,f)
    solver=(solver_factory or Highs)()
    solver.config.load_solution=False
    solver.config.time_limit=30
    if isinstance(solver,Highs):
        solver.highs_options.update({"threads":1,"random_seed":0})
    result=solver.solve(m)
    if result.termination_condition!=TerminationCondition.optimal:
        raise RuntimeError(f"{case}: {result.termination_condition}; no optimal dispatch")
    solver.load_vars()
    if case=="copperplate":
        dual=solver.get_duals([m.eSystemBalance])
        price={b:dual[m.eSystemBalance]/study.duration for b in m.b}
    elif case=="ptdf":
        dual=solver.get_duals([m.eSystemBalance,*m.ePTDFFlow.values()])
        price={b:(dual[m.eSystemBalance]-sum(f.isf[j,i]*dual[m.ePTDFFlow[l.name]]
                   for j,l in enumerate(study.lines)))/study.duration for i,b in enumerate(study.buses)}
    else:
        dual=solver.get_duals(list(m.eBalance.values()))
        price={b:dual[m.eBalance[b]]/study.duration for b in m.b}
    return Solution(pyo.value(m.eTotalCost),{g:pyo.value(m.vOutput[g]) for g in m.g},price,
                    {l:pyo.value(m.vLineFlow[l]) for l in m.l} if case!="copperplate" else {},
                    {b:pyo.value(m.vVoltageAngle[b]) for b in m.b} if case in ANGLE_CASES else {})


def solve_scipy(study,case,f):
    """Local alternative backend, same LP structure, for environments without Pyomo."""
    from scipy.optimize import linprog
    g,b,l=study.assets,study.buses,study.lines
    ng,nb,nl=len(g),len(b),len(l)
    G=np.zeros((nb,ng))
    for j,a in enumerate(g):
        G[b.index(a.bus),j]=1
    demand=np.array([study.demand[x] for x in b])
    cap=np.array(list(study.limits(case).values()))
    c=np.array([a.cost*study.duration for a in g])
    bounds=[(0,a.maximum) for a in g]
    if case=="copperplate":
        eq=np.ones((1,ng)); rhs=[demand.sum()]
        aub=bub=None
    elif case=="ptdf":
        c=np.r_[c,np.zeros(nl)]
        bounds+=list(zip(-cap,cap))
        eq=np.vstack((np.r_[np.ones(ng),np.zeros(nl)],np.c_[-f.isf@G,np.eye(nl)]))
        rhs=np.r_[demand.sum(),-f.isf@demand]
        aub=bub=None
    else:
        na=nb if case in ANGLE_CASES else 0
        c=np.r_[c,np.zeros(nl+na)]
        bounds+=list(zip(-cap,cap))
        eq=np.c_[G,-f.incidence,np.zeros((nb,na))]; rhs=demand
        if na:
            bounds += [(0,0) if x==study.reference else (None,None) for x in b]
            eq=np.vstack((eq,np.c_[np.zeros((nl,ng)),np.eye(nl),-f.coefficient[:,None]*f.incidence.T]))
            rhs=np.r_[rhs,np.zeros(nl)]
        aub=bub=None
        if case=="security":
            if not np.isfinite(f.lodf).all():
                raise ValueError("An islanding outage requires explicit island modelling")
            safe=[]
            for k in range(nl):
                for j in range(nl):
                    if j==k: continue
                    row=np.zeros(len(c))
                    row[ng+j]=1
                    row[ng+k]=f.lodf[j,k]
                    safe.append((row,cap[j]))
            aub=np.vstack([r for r,_ in safe]+[-r for r,_ in safe])
            bub=[v for _,v in safe]*2
    r=linprog(c,A_eq=eq,b_eq=rhs,A_ub=aub,b_ub=bub,bounds=bounds,method="highs")
    if not r.success:
        raise RuntimeError(f"{case}: {r.message}")
    d=r.eqlin.marginals
    price=np.repeat(d[0],nb) if case=="copperplate" else d[0]-f.isf.T@d[1:] if case=="ptdf" else d[:nb]
    return Solution(r.fun,dict(zip((a.name for a in g),r.x[:ng])),dict(zip(b,price/study.duration)),
                    dict(zip((a.name for a in l),r.x[ng:ng+nl])) if case!="copperplate" else {},
                    dict(zip(b,r.x[ng+nl:])) if case in ANGLE_CASES else {})


def write_csv(path,fields,rows):
    with path.open("w",newline="",encoding="utf-8") as stream:
        writer=csv.writer(stream);writer.writerow(fields.split());writer.writerows(rows)


def run(directory, backend="pyomo"):
    study=load_study()
    f=factors(study)
    result=[]; generations=[]; buses=[]; flows=[]; angles=[]; outages=[]
    for case in CASES:
        sol=(solve_pyomo if backend=="pyomo" else solve_scipy)(study,case,f)
        generation={b:sum(sol.dispatch[g.name] for g in study.assets if g.bus==b) for b in study.buses}
        injection=np.array([generation[b]-study.demand[b] for b in study.buses])
        physical=f.isf@injection
        limits=study.limits(case)
        payment=study.duration*sum(sol.price[b]*study.demand[b] for b in study.buses)
        revenue=study.duration*sum(sol.price[b]*generation[b] for b in study.buses)
        result.append((case,"optimal",sol.objective,payment,revenue,payment-revenue))
        generations.extend((case,g.name,sol.dispatch[g.name]) for g in study.assets)
        buses.extend((case,b,study.demand[b],generation[b],injection[i],sol.price[b]) for i,b in enumerate(study.buses))
        flows.extend((case,l.name,sol.flow.get(l.name,""),physical[j],limits[l.name]) for j,l in enumerate(study.lines))
        angles.extend((case,b,sol.angle[b]) for b in study.buses if b in sol.angle)
        if case in DC_CASES:
            for k,o in enumerate(study.lines):
                if not np.isfinite(f.lodf[:,k]).all():
                    raise ValueError(f"Cannot screen islanding outage {o.name}")
                predicted=physical+f.lodf[:,k]*physical[k]
                for j,l in enumerate(study.lines):
                    limit=limits[l.name]
                    outages.append((case,o.name,l.name,predicted[j],limit,max(0.,abs(predicted[j])-limit)))
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    write_csv(directory/"results.csv","case status objective_eur load_payment_eur generation_revenue_eur congestion_rent_eur",result)
    write_csv(directory/"generation.csv","case g output_mw",generations)
    write_csv(directory/"buses.csv","case b demand_mw generation_mw injection_mw price_eur_mwh",buses)
    write_csv(directory/"flows.csv","case l modeled_flow_mw physical_dc_flow_mw limit_mw",flows)
    write_csv(directory/"angles.csv","case b angle_rad",angles)
    write_csv(directory/"contingencies.csv","case outage l flow_mw limit_mw overload_mw",outages)
    write_csv(directory/"isf.csv","l b isf",((l.name,b,f.isf[j,i]) for j,l in enumerate(study.lines) for i,b in enumerate(study.buses)))
    write_csv(directory/"lodf.csv","l outage lodf",((l.name,k.name,f.lodf[j,i]) for j,l in enumerate(study.lines) for i,k in enumerate(study.lines)))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path)
    p.add_argument("--backend",choices=("pyomo","scipy"),default="pyomo")
    a=p.parse_args();run(a.directory,a.backend)
