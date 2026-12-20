"""Two-stage stochastic unit commitment built from the Chapter 3 Pyomo blocks."""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import pyomo.environ as pyo
from pyomo.contrib.appsi.base import TerminationCondition
from pyomo.contrib.appsi.solvers import Highs
from pyomo.repn.standard_repn import generate_standard_repn

from unit_commitment import build_model as build_uc, snapshot as snapshot_uc
from sto_data import FIRST_STAGE, EXPECTED, studies, path_case, scoped, policy_key, summarize

VALIDATION = Path(__file__).resolve().parents[1] / "validation"
sys.path.insert(0, str(VALIDATION))
from compare import empty_bundle, write_bundle, load_policy, digest


def build_model(study, fixed=None):
    """Create the extensive form; preserve every deterministic UC equation.

    Block copies of thermal commitment, startup and shutdown are constrained
    to agree across scenarios. Dispatch, reserves and storage remain recourse.
    """
    m = pyo.ConcreteModel()
    m.path = pyo.Block(study.paths)
    variables, constraints, snapshots = {}, {}, {}
    for sc in study.paths:
        case = path_case(sc)
        block = m.path[sc]
        block.transfer_attributes_from(build_uc(case))
        local = empty_bundle()
        keys, rows = snapshot_uc(local, case, block)
        snapshots[sc] = local
        for var in block.component_data_objects(pyo.Var, active=True):
            family,index = keys[id(var)]
            variables[sc,family,index] = var
        for name,index,unit,row in rows:
            constraints[sc,name,index] = (unit,row)
    anchor = study.paths[0]
    first_stage = [(family,index) for sc,family,index in variables
                   if sc==anchor and family in FIRST_STAGE]
    link_keys = [(sc,family,index) for sc in study.paths[1:] for family,index in first_stage] if study.shared else []
    m.eNonanticipativity = pyo.Constraint(link_keys, rule=lambda _,sc,family,index:
        variables[sc,family,index] == variables[anchor,family,index])
    if study.fixed:
        if fixed is None or set(fixed) != set(first_stage):
            raise ValueError("Incomplete expected-input commitment policy")
        m.eFixedPolicy = pyo.Constraint(first_stage, rule=lambda _,family,index:
            variables[anchor,family,index] == fixed[family,index])
    m.eTotalCost = pyo.Objective(expr=sum(study.weights[sc]*m.path[sc].eTotalCost.expr
                                           for sc in study.paths))
    for sc in study.paths:
        m.path[sc].eTotalCost.deactivate()
    for (sc,family,index),row in m.eNonanticipativity.items():
        constraints[sc,"eNonanticipativity",f"{index}|decision={family}"] = ("1",row)
    if study.fixed:
        for (family,index),row in m.eFixedPolicy.items():
            constraints[anchor,"eFixedPolicy",f"{index}|decision={family}"] = ("1",row)
    return m, variables, constraints, snapshots


def snapshot(bundle, study, m, variables, constraints, snapshots):
    """Read actual variables, rows and objective coefficients from the final model."""
    label = study.label
    for sc, local in snapshots.items():
        for _,name,index,unit,kind,value in local["inputs"]:
            bundle["inputs"].append((label,name,scoped(sc,index),unit,kind,value))
        bundle["inputs"].append((label,"pObjectiveWeight",f"sc={sc}","1","number",study.weights[sc]))
    from uc_data import VARIABLES
    by_id={id(v):(family,scoped(sc,index)) for (sc,family,index),v in variables.items()}
    if set(by_id)!={id(v) for v in m.component_data_objects(pyo.Var,active=True)}:
        raise ValueError("Missing extensive-form variables")
    if {id(row) for _,row in constraints.values()}!={id(row) for row in m.component_data_objects(pyo.Constraint,active=True)}:
        raise ValueError("Missing extensive-form constraints")
    for (sc,family,index),var in variables.items():
        unit=VARIABLES[family][0]
        bundle["variables"].append((label,family,scoped(sc,index),unit,"binary" if var.is_binary() else "continuous",var.lb,var.ub))

    def terms(name,index,expr):
        rep=generate_standard_repn(expr)
        if not rep.is_linear():
            raise ValueError(f"Nonlinear row: {name}/{index}")
        for var,coef in zip(rep.linear_vars,rep.linear_coefs):
            if coef!=0:
                bundle["terms"].append((label,name,index,*by_id[id(var)],coef))
        return rep.constant

    for (sc,name,index),(unit,row) in constraints.items():
        idx=scoped(sc,index)
        offset=terms(name,idx,row.body)
        lb=None if row.lower is None else pyo.value(row.lower)-offset
        ub=None if row.upper is None else pyo.value(row.upper)-offset
        bundle["rows"].append((label,name,idx,unit,"constraint",lb,ub,0))
    obj,=m.component_data_objects(pyo.Objective,active=True)
    bundle["rows"].append((label,"eTotalCost","-","EUR","min",None,None,terms("eTotalCost","-",obj.expr)))


def optimize(m):
    """Solve with the common HiGHS tolerance and require an optimal solution."""
    solver=Highs()
    solver.config.load_solution=False
    solver.highs_options.update({"threads":1,"random_seed":0,"mip_rel_gap":0.0,
                                 "mip_abs_gap":1e-5,"time_limit":120.0})
    result=solver.solve(m)
    if result.termination_condition!=TerminationCondition.optimal:
        raise RuntimeError(f"Stochastic UC: {result.termination_condition}")
    solver.load_vars()
    return pyo.value(m.eTotalCost)


def run(directory):
    """Solve WS paths, EV, RP and EEV in order; export the comparison bundle."""
    from uc_data import VARIABLES
    policy=load_policy(VALIDATION/"sto_policy.json")
    bundle=empty_bundle()
    bundle["provenance"]=[(p,digest(VALIDATION.parent/p)) for p in policy["provenance_files"]]
    fixed=None
    for study in studies():
        start=time.perf_counter()
        m,variables,constraints,snapshots=build_model(study,fixed)
        snapshot(bundle,study,m,variables,constraints,snapshots)
        build_time=time.perf_counter()-start
        start_solve=time.perf_counter()
        objective=optimize(m)
        solve_time=time.perf_counter()-start_solve
        label=study.label
        bundle["results"].append((label,"optimal",objective))
        bundle["metrics"].append((label,"cost","expected_cost","-","EUR",objective))
        x={}
        for (sc,family,index),var in variables.items():
            idx=scoped(sc,index)
            value=pyo.value(var)
            x[family,idx]=value
            bundle["values"].append((label,family,idx,VARIABLES[family][0],value))
        for (sc,name,index),(unit,row) in constraints.items():
            v=pyo.value(row.body)
            violation=max(0,pyo.value(row.lower)-v if row.lower is not None else 0,
                           v-pyo.value(row.upper) if row.upper is not None else 0)
            bundle["residuals"].append((label,name,scoped(sc,index),unit,violation))
        if label=="EV":
            fixed=policy_key(x,EXPECTED)
        print(f"Python STO {label}: optimal; EUR {objective:.6f}; build+snapshot {build_time:.3f}s; solve {solve_time:.3f}s")
    write_bundle(bundle,directory)
    print(summarize(directory))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
