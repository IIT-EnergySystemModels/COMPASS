"""Continuous hydrothermal scheduling on the 16G-HYD tree in Pyomo."""
from __future__ import annotations
import argparse
from pathlib import Path
import sys
import time
import pyomo.environ as pyo
from pyomo.contrib.appsi.base import TerminationCondition
from pyomo.contrib.appsi.solvers import Highs
from pyomo.repn.standard_repn import generate_standard_repn
from hydro_data import CASES, VARIABLES, ROWS, index, load_study

VALIDATION=Path(__file__).resolve().parents[1]/"validation"
sys.path.insert(0,str(VALIDATION))
from compare import empty_bundle, write_bundle, load_policy, digest


def build_model(s):
    """Build a continuous dispatch with a single variable per information node."""
    m=pyo.ConcreteModel()
    m.N=pyo.Set(dimen=2,initialize=list(s.nodes),ordered=True)
    m.G=pyo.Set(initialize=s.g,ordered=True)
    m.E=pyo.Set(initialize=s.e,ordered=True)
    m.PUMP=pyo.Set(initialize=s.pump,ordered=True)
    m.TERMINAL=pyo.Set(dimen=3,initialize=[(*node,e) for node,e in s.terminal])
    m.vOutput=pyo.Var(m.N,m.G,domain=pyo.NonNegativeReals,
        bounds=lambda _,sc,n,g:(0,s.maximum[(sc,n),g]))
    m.vUnservedPower=pyo.Var(m.N,domain=pyo.NonNegativeReals,
        bounds=lambda _,sc,n:(0,s.demand[sc,n]))
    m.vCharge=pyo.Var(m.N,m.E,domain=pyo.NonNegativeReals,
        bounds=lambda _,sc,n,e:(0,s.a(e,"pMaxCharge")))
    m.vStorage=pyo.Var(m.N,m.E,domain=pyo.NonNegativeReals,
        bounds=lambda _,sc,n,e:(s.a(e,"pMinStorage"),s.a(e,"pMaxStorage")))
    m.vSpillage=pyo.Var(m.N,m.E,domain=pyo.NonNegativeReals,
        bounds=lambda _,sc,n,e:(0,s.inflow[(sc,n),e]))
    m.eBalance=pyo.Constraint(m.N,rule=lambda m,sc,n:
        sum(m.vOutput[sc,n,g] for g in m.G)+m.vUnservedPower[sc,n]
        -sum(m.vCharge[sc,n,e] for e in m.E)==s.demand[sc,n])

    def inventory(m,sc,n,e):
        node=sc,n; prev=s.previous[node]; dt=s.duration[node]
        prior=s.a(e,"pInitialStorage") if prev is None else m.vStorage[*prev,e]
        return (m.vStorage[sc,n,e]-prior-dt*s.a(e,"pChargeEfficiency")*m.vCharge[sc,n,e]
                +dt/s.a(e,"pDischargeEfficiency")*m.vOutput[sc,n,e]+m.vSpillage[sc,n,e]
                ==s.inflow[node,e])
    m.eESSInventory=pyo.Constraint(m.N,m.E,rule=inventory)
    m.eStoragePowerShare=pyo.Constraint(m.N,m.PUMP,rule=lambda m,sc,n,e:
        m.vCharge[sc,n,e]/s.a(e,"pMaxCharge")+m.vOutput[sc,n,e]/s.maximum[(sc,n),e]<=1)
    m.eStorageTerminal=pyo.Constraint(m.TERMINAL,rule=lambda m,sc,n,e:
        m.vStorage[sc,n,e]==s.a(e,"pTerminalStorage"))
    if s.reservoir:
        a=s.reservoir; r=a["r"]; g=a["g"]
        m.R=pyo.Set(initialize=s.r)
        m.vReservoirVolume=pyo.Var(m.N,m.R,domain=pyo.NonNegativeReals,
            bounds=lambda _,sc,n,r:(a["pMinReservoirVolume"],a["pMaxReservoirVolume"]))
        m.vWaterRelease=pyo.Var(m.N,m.R,domain=pyo.NonNegativeReals)
        m.vWaterSpillage=pyo.Var(m.N,m.R,domain=pyo.NonNegativeReals,
            bounds=lambda _,sc,n,r:(0,s.water_inflow[(sc,n),r]))

        def water_balance(m,sc,n,r):
            prev=s.previous[sc,n]
            prior=a["pInitialReservoirVolume"] if prev is None else m.vReservoirVolume[*prev,r]
            return m.vReservoirVolume[sc,n,r]-prior+m.vWaterRelease[sc,n,r]+m.vWaterSpillage[sc,n,r]==s.water_inflow[(sc,n),r]
        m.eWaterBalance=pyo.Constraint(m.N,m.R,rule=water_balance)
        m.HYDRO=pyo.Set(initialize=[g])
        m.eHydroProduction=pyo.Constraint(m.N,m.HYDRO,rule=lambda m,sc,n,g:
            s.duration[sc,n]*m.vOutput[sc,n,g]-a["pHydroConversion"]*m.vWaterRelease[sc,n,r]==0)
        m.RTERMINAL=pyo.Set(dimen=3,initialize=[(*i,r) for i in s.nodes if i[1]=="n168"])
        m.eReservoirTerminal=pyo.Constraint(m.RTERMINAL,rule=lambda m,sc,n,r:
            m.vReservoirVolume[sc,n,r]==a["pTerminalReservoirVolume"])
    m.eTotalCost=pyo.Objective(expr=sum(s.weights[sc,n]*s.duration[sc,n]*(
        sum(s.a(g,"pVariableCost")*m.vOutput[sc,n,g] for g in m.G)
        +s.shortage_cost*m.vUnservedPower[sc,n]) for sc,n in m.N))
    return m


def snapshot(s,m,bundle):
    """Capture the actual Pyomo expression coefficients and bounds."""
    lab=s.label
    bundle["inputs"].extend(s.input_rows())
    keys={}; variables=[]; constraints=[]
    for family,(unit,axis) in VARIABLES.items():
        if not hasattr(m,family):
            continue
        for idx,v in getattr(m,family).items():
            sc,n,*asset=idx
            key=index((sc,n),axis,asset[0] if asset else None)
            keys[id(v)]=(family,key)
            variables.append((family,key,unit,v))
            bundle["variables"].append((lab,family,key,unit,"continuous",v.lb,v.ub))
            if not v.is_continuous():
                raise ValueError("Unexpected noncontinuous hydro variable")
    if set(keys)!={id(v) for v in m.component_data_objects(pyo.Var,active=True)}:
        raise ValueError("Incomplete hydro variable registry")

    def terms(name,idx,expr):
        rep=generate_standard_repn(expr)
        if not rep.is_linear():
            raise ValueError(f"Nonlinear expression {name}/{idx}")
        for v,c in zip(rep.linear_vars,rep.linear_coefs):
            if c: bundle["terms"].append((lab,name,idx,*keys[id(v)],c))
        return rep.constant

    for family,unit in ROWS.items():
        if not hasattr(m,family):
            continue
        for idx,r in getattr(m,family).items():
            sc,n,*asset=idx
            axis=("r" if family in ("eWaterBalance","eReservoirTerminal") else
                  "g" if family=="eHydroProduction" else "e") if asset else None
            k=index((sc,n),axis,asset[0] if asset else None)
            offset=terms(family,k,r.body)
            lb=None if r.lower is None else pyo.value(r.lower)-offset
            ub=None if r.upper is None else pyo.value(r.upper)-offset
            bundle["rows"].append((lab,family,k,unit,"constraint",lb,ub,0))
            constraints.append((family,k,unit,r))
    if {id(r) for *_,r in constraints}!={id(r) for r in m.component_data_objects(pyo.Constraint,active=True)}:
        raise ValueError("Incomplete hydro constraint registry")
    obj,=m.component_data_objects(pyo.Objective,active=True)
    bundle["rows"].append((lab,"eTotalCost","-","EUR","min",None,None,terms("eTotalCost","-",obj.expr)))
    return variables,constraints


def run(directory):
    """Solve and export the actual model and solution for each reviewed case."""
    policy=load_policy(VALIDATION/"hyd_policy.json")
    bundle=empty_bundle()
    bundle["provenance"]=[(p,digest(VALIDATION.parent/p)) for p in policy["provenance_files"]]
    for label in CASES:
        start=time.perf_counter(); s=load_study(label); m=build_model(s)
        variables,constraints=snapshot(s,m,bundle)
        build=time.perf_counter()-start
        solver=Highs()
        solver.config.load_solution=False
        solver.highs_options.update({"threads":1,"random_seed":0,"time_limit":120.0})
        tick=time.perf_counter(); result=solver.solve(m); elapsed=time.perf_counter()-tick
        if result.termination_condition!=TerminationCondition.optimal:
            raise RuntimeError(f"{label}: {result.termination_condition}")
        solver.load_vars()
        objective=pyo.value(m.eTotalCost)
        bundle["results"].append((label,"optimal",objective))
        bundle["metrics"].append((label,"cost","expected_cost","-","EUR",objective))
        if label=="cyclic":
            row=m.eESSInventory["WS029","n001","StorageHydro"]
            marginal=solver.get_duals([row])[row]
            bundle["metrics"].append((label,"invariant","initial_inventory_marginal_cost","-","EUR/MWh",marginal))
        if label=="physical_cyclic":
            row=m.eWaterBalance["WS029","n001","StorageHydroReservoir"]
            marginal=solver.get_duals([row])[row]
            bundle["metrics"].append((label,"invariant","initial_reservoir_marginal_cost","-","EUR/hm3",marginal))
        for f,k,u,v in variables:
            bundle["values"].append((label,f,k,u,pyo.value(v)))
        for f,k,u,r in constraints:
            z=pyo.value(r.body)
            violation=max(0,pyo.value(r.lower)-z if r.lower is not None else 0,
                            z-pyo.value(r.upper) if r.upper is not None else 0)
            bundle["residuals"].append((label,f,k,u,violation))
        print(f"Python HYD {label}: optimal; EUR {objective:.6f}; build+snapshot {build:.3f}s; solve {elapsed:.3f}s")
    write_bundle(bundle,directory)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output",type=Path)
    run(ap.parse_args().output)
