"""Single-year transmission expansion LP/MILP with Pyomo and a SciPy verifier."""
from __future__ import annotations
import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
from tep_data import CASES, DC_CASES, load_study


@dataclass(frozen=True)
class Solution:
    objective: float
    build: dict
    generation: dict
    unserved: dict
    flow: dict
    angle: dict


def fix_for_case(s,case,transport_design):
    if case=="no_build": return {l:0. for l in s.candidates}
    if case=="transport_evaluated":
        if transport_design is None or set(transport_design)!=set(s.candidates):
            raise ValueError("Transport design must precede its DC evaluation")
        if any(abs(v-round(v))>1e-6 or not 0<=round(v)<=1 for v in transport_design.values()):
            raise ValueError("Transport investment must be binary")
        return {l:float(round(v)) for l,v in transport_design.items()}
    return {}


def build_model(s,case,transport_design=None):
    """Construct the algebraic model, with a fixed design or optional line builds."""
    import pyomo.environ as pyo
    if case not in CASES: raise ValueError(f"Unknown case {case}")
    m=pyo.ConcreteModel()
    m.b=pyo.Set(initialize=s.buses,ordered=True)
    m.g=pyo.Set(initialize=s.assets,ordered=True)
    m.l=pyo.Set(initialize=[l.name for l in s.lines],ordered=True)
    m.ln=pyo.Set(initialize=s.candidates,ordered=True)
    m.le=pyo.Set(initialize=s.existing,ordered=True)
    m.K=pyo.Set(dimen=2,initialize=s.states,ordered=True)
    line={l.name:l for l in s.lines}
    by_bus={b:[g for g in s.assets if s.mapping[g]==b] for b in s.buses}
    incoming={b:[l.name for l in s.lines if l.destination==b] for b in s.buses}
    outgoing={b:[l.name for l in s.lines if l.origin==b] for b in s.buses}
    fixed=fix_for_case(s,case,transport_design)
    m.vBuildLine=pyo.Var(m.ln,domain=pyo.UnitInterval if case=="relaxed" or fixed else pyo.Binary)
    for l,v in fixed.items():m.vBuildLine[l].fix(v)
    m.vOutput=pyo.Var(m.K,m.g,domain=pyo.NonNegativeReals,
                      bounds=lambda _,sc,n,g:(0,s.maximum[(sc,n),g]))
    m.vUnservedPower=pyo.Var(m.K,m.b,domain=pyo.NonNegativeReals,
                             bounds=lambda _,sc,n,b:(0,s.demand[(sc,n),b]))
    m.vLineFlow=pyo.Var(m.K,m.l,bounds=lambda _,sc,n,l:(-line[l].limit,line[l].limit))
    m.eBalance=pyo.Constraint(m.K,m.b,rule=lambda m,sc,n,b:
        sum(m.vOutput[sc,n,g] for g in by_bus[b])+m.vUnservedPower[sc,n,b]
        +sum(m.vLineFlow[sc,n,l] for l in incoming[b])
        -sum(m.vLineFlow[sc,n,l] for l in outgoing[b])==s.demand[(sc,n),b])
    m.eCandidateUpper=pyo.Constraint(m.K,m.ln,rule=lambda m,sc,n,l:
        m.vLineFlow[sc,n,l]<=line[l].limit*m.vBuildLine[l])
    m.eCandidateLower=pyo.Constraint(m.K,m.ln,rule=lambda m,sc,n,l:
        -line[l].limit*m.vBuildLine[l]<=m.vLineFlow[sc,n,l])
    if case in DC_CASES:
        m.vVoltageAngle=pyo.Var(m.K,m.b,domain=pyo.Reals)
        for sc,n in m.K:m.vVoltageAngle[sc,n,s.reference].fix(0.)
        def residual(m,sc,n,l):
            return m.vLineFlow[sc,n,l]-s.base/line[l].reactance*(
                m.vVoltageAngle[sc,n,line[l].origin]-m.vVoltageAngle[sc,n,line[l].destination])
        m.eDCFlow=pyo.Constraint(m.K,m.le,rule=lambda m,sc,n,l:residual(m,sc,n,l)==0)
        m.eCandidateDCUpper=pyo.Constraint(m.K,m.ln,rule=lambda m,sc,n,l:
            residual(m,sc,n,l)<=s.big_m[l]*(1-m.vBuildLine[l]))
        m.eCandidateDCLower=pyo.Constraint(m.K,m.ln,rule=lambda m,sc,n,l:
            -s.big_m[l]*(1-m.vBuildLine[l])<=residual(m,sc,n,l))
    m.eTotalCost=pyo.Objective(expr=(
        sum(s.multiplier(case)*line[l].annual_cost*m.vBuildLine[l] for l in m.ln)
        +sum(s.hours[sc,n]*(sum(s.cost[g]*m.vOutput[sc,n,g] for g in m.g)
                             +s.penalty*sum(m.vUnservedPower[sc,n,b] for b in m.b)) for sc,n in m.K)
        )/1e6)
    return m


def solve_pyomo(s,case,transport_design=None,solver_factory=None):
    """Require an optimal status before reading the primal solution, in EUR and MW."""
    import pyomo.environ as pyo
    from pyomo.contrib.appsi.base import TerminationCondition
    from pyomo.contrib.appsi.solvers import Highs
    m=build_model(s,case,transport_design)
    solver=(solver_factory or Highs)()
    solver.config.time_limit=180
    solver.config.load_solution=False
    if isinstance(solver,Highs):
        solver.highs_options.update({"threads":1,"random_seed":0,"mip_rel_gap":0.,"mip_abs_gap":1e-8})
    result=solver.solve(m)
    if result.termination_condition!=TerminationCondition.optimal:
        raise RuntimeError(f"{case}: {result.termination_condition}; no proven optimum")
    solver.load_vars()
    v=pyo.value
    return Solution(v(m.eTotalCost)*1e6,{l:v(m.vBuildLine[l]) for l in m.ln},
        {((sc,n),g):v(m.vOutput[sc,n,g]) for sc,n in m.K for g in m.g},
        {((sc,n),b):v(m.vUnservedPower[sc,n,b]) for sc,n in m.K for b in m.b},
        {((sc,n),l):v(m.vLineFlow[sc,n,l]) for sc,n in m.K for l in m.l},
        {((sc,n),b):v(m.vVoltageAngle[sc,n,b]) for sc,n in m.K for b in m.b} if case in DC_CASES else {})


def solve_scipy(s,case,transport_design=None):
    """Optional direct sparse SciPy/HiGHS formulation for local verification.

    SciPy is not required by the locked book environment. The independent
    binary topology enumeration is separate from this matrix formulation.
    """
    import numpy as np
    from scipy.optimize import milp, Bounds, LinearConstraint
    from scipy.sparse import coo_matrix
    names=[]; lower=[]; upper=[]; costs=[]; integrality=[]
    idx={}
    def var(key,lo,hi,cost=0.,integer=0):
        idx[key]=len(names);names.append(key);lower.append(lo);upper.append(hi)
        costs.append(cost/1e6);integrality.append(integer)
    fixed=fix_for_case(s,case,transport_design)
    for line in s.lines:
        if line.candidate:
            z=fixed.get(line.name)
            var(("z",line.name),0. if z is None else z,1. if z is None else z,
                s.multiplier(case)*line.annual_cost, int(case!="relaxed" and z is None))
    for k in s.states:
        for g in s.assets:var(("g",k,g),0,s.maximum[k,g],s.hours[k]*s.cost[g])
        for b in s.buses:var(("u",k,b),0,s.demand[k,b],s.hours[k]*s.penalty)
        for l in s.lines:var(("f",k,l.name),-l.limit,l.limit)
        if case in DC_CASES:
            for b in s.buses:
                var(("a",k,b),0. if b==s.reference else -np.inf,0. if b==s.reference else np.inf)
    rr=[];cc=[];vv=[];rl=[];ru=[]
    def row(terms,lo,hi):
        i=len(rl);rl.append(lo);ru.append(hi)
        for key,value in terms:
            rr.append(i);cc.append(idx[key]);vv.append(value)
    for k in s.states:
        for b in s.buses:
            terms=[(("g",k,g),1.) for g in s.assets if s.mapping[g]==b]+[(("u",k,b),1.)]
            terms.extend((("f",k,l.name),1. if l.destination==b else -1.) for l in s.lines if b in (l.origin,l.destination))
            row(terms,s.demand[k,b],s.demand[k,b])
        for l in s.lines:
            f=("f",k,l.name); z=("z",l.name)
            if l.candidate:
                row([(f,1.),(z,-l.limit)],-np.inf,0.)
                row([(f,-1.),(z,-l.limit)],-np.inf,0.)
            if case in DC_CASES:
                beta=s.base/l.reactance
                terms=[(f,1.),(("a",k,l.origin),-beta),(("a",k,l.destination),beta)]
                if l.candidate:
                    bound=s.big_m[l.name]
                    row(terms+[(z,bound)],-np.inf,bound)
                    row([(key,-value) for key,value in terms]+[(z,bound)],-np.inf,bound)
                else:row(terms,0.,0.)
    constraints=LinearConstraint(coo_matrix((vv,(rr,cc)),shape=(len(rl),len(names))).tocsr(),rl,ru)
    result=milp(np.array(costs),integrality=integrality,bounds=Bounds(lower,upper),
                constraints=constraints,options={"mip_rel_gap":0.,"time_limit":180})
    if not result.success:raise RuntimeError(f"{case}: {result.message}")
    values=dict(zip(names,result.x))
    return Solution(result.fun*1e6,{l:values["z",l] for l in s.candidates},
                    {(k,g):values["g",k,g] for k in s.states for g in s.assets},
                    {(k,b):values["u",k,b] for k in s.states for b in s.buses},
                    {(k,l.name):values["f",k,l.name] for k in s.states for l in s.lines},
                    {(k,b):values["a",k,b] for k in s.states for b in s.buses} if case in DC_CASES else {})


def run(directory,backend="pyomo"):
    """Solve the matched suite and export keyed primal quantities and cost components."""
    s=load_study()
    solver=solve_pyomo if backend=="pyomo" else solve_scipy
    output={name:[] for name in ("results","builds","dispatch","buses","flows","angles")}
    transport_design=None
    for case in CASES:
        v=solver(s,case,transport_design)
        if case=="transport":transport_design=v.build
        gen=sum(s.hours[k]*s.cost[g]*v.generation[k,g] for k in s.states for g in s.assets)
        ens=sum(s.hours[k]*v.unserved[k,b] for k in s.states for b in s.buses)
        cost=sum(l.annual_cost*s.multiplier(case)*v.build[l.name] for l in s.lines if l.candidate)
        output["results"].append((case,"optimal",v.objective,gen,ens*s.penalty,cost,ens,s.fixed_generation_cost))
        output["builds"].extend((case,l,x) for l,x in v.build.items())
        for name,data in (("dispatch",v.generation),("buses",v.unserved),("flows",v.flow),("angles",v.angle)):
            output[name].extend((case,*k,j,p) for (k,j),p in data.items())
        print(f"{case}: EUR {v.objective:,.6f}; build {v.build}")
    headers={"results":"case status objective_eur generation_cost_eur ens_cost_eur investment_cost_eur ens_mwh fixed_generation_cost_eur",
             "builds":"case l fraction","dispatch":"case sc n g output_mw",
             "buses":"case sc n b unserved_mw","flows":"case sc n l flow_mw","angles":"case sc n b angle_rad"}
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    for name,rows in output.items():
        with (directory/(name+".csv")).open("w",newline="",encoding="utf-8") as f:
            w=csv.writer(f,lineterminator="\n");w.writerow(headers[name].split());w.writerows(rows)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path)
    p.add_argument("--backend",choices=("pyomo","scipy"),default="pyomo")
    args=p.parse_args();run(args.directory,args.backend)
