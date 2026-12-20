"""Independent three-bus network reference: merit-order geometry and physical audit.

The three nodal injections sum to zero. With equal reactances in a triangle,
DC flows follow the closed-form pairwise-injection formula. In a radial
post-outage topology, each surviving flow is the net injection on its origin
side. Intersections of feasible-region boundaries and merit-order breakpoints
suffice to minimise the piecewise-linear operating cost. No solver or NumPy is
needed, including on the Julia comparison runner.
"""
from __future__ import annotations
import argparse
import csv
import itertools
import json
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"python"))
from network_data import CASES, DC_CASES, ANGLE_CASES, load_study

TOL=1e-5
PRICE_TOL=1e-4
FIXTURE=HERE/"network_reference_objectives.json"


def require(condition,message):
    if not condition:
        raise ValueError(message)


def close(a,b,label,tol=TOL):
    require(math.isfinite(a) and math.isfinite(b) and abs(a-b)<=tol,f"{label}: {a} != {b}")


def fixed_triangle(s):
    require(len(s.buses)==3 and len(s.lines)==3 and
            len({frozenset((l.origin,l.destination)) for l in s.lines})==3 and
            len({l.reactance for l in s.lines})==1,
            "Independent reference requires the equal-reactance three-bus triangle")


def dc_flows(s,injection):
    fixed_triangle(s)
    return {l.name:(injection[l.origin]-injection[l.destination])/3. for l in s.lines}


def radial_flows(s,injection,outage):
    """Direct cut balance after removing the selected line and each monitored line."""
    fixed_triangle(s)
    result={}
    for line in s.lines:
        if line.name==outage:
            result[line.name]=0.
            continue
        remaining=[l for l in s.lines if l.name not in (line.name,outage)]
        require(len(remaining)==1,"Outage must leave a two-edge tree")
        component={line.origin}
        for l in remaining:
            if l.origin in component or l.destination in component:
                component.update((l.origin,l.destination))
        require(line.destination not in component,"Expected a bridge in the post-outage tree")
        result[line.name]=sum(injection[b] for b in component)
    return result


def merit_cost(assets,amount):
    require(amount>=-TOL and amount<=sum(a.maximum for a in assets)+TOL,"Infeasible bus generation")
    remaining=max(0.,amount)
    cost=0.
    for g in sorted(assets,key=lambda a:a.cost):
        power=min(remaining,g.maximum)
        cost+=power*g.cost
        remaining-=power
    require(remaining<=TOL,"Merit order capacity exceeded")
    return cost


def reference(study,case,demand=None):
    """Exact 2D vertex/cost-breakpoint enumeration for the teaching topology."""
    fixed_triangle(study)
    d=study.demand if demand is None else demand
    buses=study.buses
    by_bus={b:[a for a in study.assets if a.bus==b] for b in buses}
    # Coordinates are injections p_A,p_B; p_C= -p_A-p_B.
    basis=dict(zip(buses,((1.,0.),(0.,1.),(-1.,-1.))))
    inequalities=[]
    breakpoint_lines=[]
    def le(coeff,rhs):
        inequalities.append((*coeff,rhs))
    def band(coeff,u):
        le(coeff,u)
        le(tuple(-v for v in coeff),u)
    for b in buses:
        a=basis[b]; maximum=sum(g.maximum for g in by_bus[b])
        le(a,maximum-d[b]);le(tuple(-x for x in a),d[b])
        accumulated=0.
        for g in sorted(by_bus[b],key=lambda x:x.cost):
            accumulated+=g.maximum
            breakpoint_lines.append((*a,accumulated-d[b]))
    ratings=study.limits(case)
    if case.startswith("transport"):
        # For a three-bus symmetric transport network, all nontrivial cut sets
        # are singletons or their complements. The cut-set limits are sufficient.
        for b in buses:
            band(basis[b],sum(ratings[l.name] for l in study.lines if b in (l.origin,l.destination)))
    if case in DC_CASES:
        for l in study.lines:
            a=tuple((x-y)/3 for x,y in zip(basis[l.origin],basis[l.destination]))
            band(a,ratings[l.name])
    if case=="security":
        unit_x={b:basis[b][0] for b in buses}
        unit_y={b:basis[b][1] for b in buses}
        for outage in study.lines:
            fx=radial_flows(study,unit_x,outage.name)
            fy=radial_flows(study,unit_y,outage.name)
            for l in study.lines:
                if l.name!=outage.name:
                    band((fx[l.name],fy[l.name]),ratings[l.name])
    best=math.inf
    lines=inequalities+breakpoint_lines
    for (a,b,c),(e,f,g) in itertools.combinations(lines,2):
        det=a*f-b*e
        if abs(det)<1e-12:
            continue
        x=(c*f-b*g)/det
        y=(a*g-c*e)/det
        if any(u*x+v*y>w+TOL for u,v,w in inequalities):
            continue
        generation={k:d[k]+basis[k][0]*x+basis[k][1]*y for k in buses}
        cost=study.duration*sum(merit_cost(by_bus[k],generation[k]) for k in buses)
        best=min(best,cost)
    require(math.isfinite(best),f"Reference infeasible: {case}")
    return best


def table(directory,name,fields,keys,expected_keys):
    with (Path(directory)/f"{name}.csv").open(newline="",encoding="utf-8") as f:
        r=csv.DictReader(f)
        require(r.fieldnames==fields.split(),f"Invalid header in {name}")
        rows=list(r)
    require(all(None not in r and all(v is not None for v in r.values()) for r in rows),f"Invalid row width in {name}")
    result={tuple(r[k] for k in keys.split()):r for r in rows}
    require(len(result)==len(rows) and set(result)==set(expected_keys),f"Missing, duplicate or unexpected {name} key")
    return result


def audit(directory):
    s=load_study()
    fixed_triangle(s)
    b=s.buses; g=[a.name for a in s.assets]; l=[a.name for a in s.lines]
    result=table(directory,"results","case status objective_eur load_payment_eur generation_revenue_eur congestion_rent_eur",
                 "case",((c,) for c in CASES))
    generation=table(directory,"generation","case g output_mw","case g",itertools.product(CASES,g))
    buses=table(directory,"buses","case b demand_mw generation_mw injection_mw price_eur_mwh","case b",itertools.product(CASES,b))
    flows=table(directory,"flows","case l modeled_flow_mw physical_dc_flow_mw limit_mw","case l",itertools.product(CASES,l))
    angles=table(directory,"angles","case b angle_rad","case b",itertools.product(ANGLE_CASES,b))
    outages=table(directory,"contingencies","case outage l flow_mw limit_mw overload_mw","case outage l",
                  itertools.product(DC_CASES,l,l))
    isf=table(directory,"isf","l b isf","l b",itertools.product(l,b))
    lodf=table(directory,"lodf","l outage lodf","l outage",itertools.product(l,l))
    for b0 in b:
        unit={k:float(k==b0)-float(k==s.reference) for k in b}
        for line,expected in dc_flows(s,unit).items():
            close(float(isf[line,b0]["isf"]),expected,f"ISF {line}/{b0}")
    for outage in s.lines:
        transfer={k:float(k==outage.origin)-float(k==outage.destination) for k in b}
        pre=dc_flows(s,transfer)
        post=radial_flows(s,transfer,outage.name)
        for line in l:
            close(float(lodf[line,outage.name]["lodf"]),(post[line]-pre[line])/pre[outage.name],
                  f"LODF {line}/{outage.name}")
    objectives={}
    tol=1e-4
    for case in CASES:
        r=result[case,];require(r["status"]=="optimal",f"{case}: nonoptimal")
        dispatch={a.name:float(generation[case,a.name]["output_mw"]) for a in s.assets}
        for a in s.assets:
            require(math.isfinite(dispatch[a.name]) and -TOL<=dispatch[a.name]<=a.maximum+TOL,f"{case}: capacity {a.name}")
        close(sum(dispatch.values()),sum(s.demand.values()),f"{case}: aggregate balance")
        actual=s.duration*sum(a.cost*dispatch[a.name] for a in s.assets)
        reported=float(r["objective_eur"])
        expected=reference(s,case)
        close(actual,reported,f"{case}: objective",tol)
        close(reported,expected,f"{case}: independent optimum",tol)
        objectives[case]=reported
        injections={}; prices={}
        for k in b:
            v=buses[case,k]; produced=sum(dispatch[a.name] for a in s.assets if a.bus==k)
            close(float(v["generation_mw"]),produced,f"{case}/{k}: generation")
            close(float(v["demand_mw"]),s.demand[k],f"{case}/{k}: demand")
            injections[k]=produced-s.demand[k]
            close(float(v["injection_mw"]),injections[k],f"{case}/{k}: injection")
            pi=float(v["price_eur_mwh"]);prices[k]=pi
            # Convex value function one-sided slopes bracket every valid subgradient.
            step=.01
            dplus={**s.demand,k:s.demand[k]+step}
            dminus={**s.demand,k:s.demand[k]-step}
            low=(expected-reference(s,case,dminus))/(step*s.duration)
            high=(reference(s,case,dplus)-expected)/(step*s.duration)
            require(math.isfinite(pi) and low-PRICE_TOL<=pi<=high+PRICE_TOL,
                    f"{case}/{k}: reported price {pi} outside finite-difference interval {low,high}")
        payment=s.duration*sum(prices[k]*s.demand[k] for k in b)
        revenue=s.duration*sum(prices[k]*(s.demand[k]+injections[k]) for k in b)
        close(float(r["load_payment_eur"]),payment,f"{case}: load payments",tol)
        close(float(r["generation_revenue_eur"]),revenue,f"{case}: generation revenue",tol)
        close(float(r["congestion_rent_eur"]),payment-revenue,f"{case}: congestion rent",tol)
        modeled={};physical=dc_flows(s,injections);cap=s.limits(case)
        for a in s.lines:
            v=flows[case,a.name]
            close(float(v["physical_dc_flow_mw"]),physical[a.name],f"{case}/{a.name}: physical DC")
            close(float(v["limit_mw"]),cap[a.name],f"{case}/{a.name}: rating")
            if case=="copperplate":
                require(v["modeled_flow_mw"]=="","Copperplate cannot report a modeled network flow")
            else:
                f=float(v["modeled_flow_mw"]);modeled[a.name]=f
                require(math.isfinite(f) and abs(f)<=cap[a.name]+TOL,f"{case}/{a.name}: line limit")
                if case in DC_CASES:
                    close(f,physical[a.name],f"{case}/{a.name}: DC consistency")
        if modeled:
            for k in b:
                net=sum(modeled[a.name] for a in s.lines if a.origin==k)-sum(modeled[a.name] for a in s.lines if a.destination==k)
                close(net,injections[k],f"{case}/{k}: nodal balance")
            flow_rent=s.duration*sum((prices[a.destination]-prices[a.origin])*modeled[a.name] for a in s.lines)
            close(flow_rent,payment-revenue,f"{case}: flow rent identity",tol)
        if case in ANGLE_CASES:
            theta={k:float(angles[case,k]["angle_rad"]) for k in b}
            close(theta[s.reference],0.,f"{case}: reference angle")
            for a in s.lines:
                f=s.base_power/a.reactance*(theta[a.origin]-theta[a.destination])
                close(f,modeled[a.name],f"{case}/{a.name}: angle-flow")
        if case in DC_CASES:
            for outage in l:
                fpost=radial_flows(s,injections,outage)
                for a in l:
                    row=outages[case,outage,a]
                    close(float(row["flow_mw"]),fpost[a],f"{case}/{outage}/{a}: direct radial outage")
                    close(float(row["limit_mw"]),cap[a],f"{case}/{outage}/{a}: outage limit")
                    close(float(row["overload_mw"]),max(0.,abs(fpost[a])-cap[a]),f"{case}/{outage}/{a}: overload")
                    if case=="security":
                        require(abs(fpost[a])<=cap[a]+TOL,f"{case}: post-outage overload")
    for a,b_case in (("copperplate","transport"),("transport","dc"),("transport","transport_tight"),
                     ("dc","dc_tight"),("transport_tight","dc_tight"),("dc","security")):
        require(objectives[a]<=objectives[b_case]+tol,f"Incorrect nesting: {a} > {b_case}")
    close(objectives["dc"],objectives["ptdf"],"PTDF versus angle LP",tol)
    print(f"Validated {directory}: seven LP objectives, primal constraints, prices, rents, ISF/LODF and direct outage flows.")
    for case,v in objectives.items():
        print(f"  {case}: EUR {v:,.6f}")
    return objectives


def fixture():
    s=load_study()
    return {case:{"objective_eur":reference(s,case)} for case in CASES}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories",nargs="*",type=Path)
    parser.add_argument("--write-reference",action="store_true")
    args=parser.parse_args()
    if args.write_reference:
        FIXTURE.write_text(json.dumps(fixture(),indent=2)+"\n",encoding="utf-8")
    if args.directories:
        results=[audit(d) for d in args.directories]
        for r in results[1:]:
            for case in CASES:
                close(r[case],results[0][case],f"paired objective {case}",1e-4)
    elif not args.write_reference:
        parser.error("Supply output directories or --write-reference")
