"""Independent benchmark for the equal-reactance three-bus expansion case.

Enumerate binary designs; for each fixed topology solve every dispatch by
intersecting the 2D injection feasible set with merit-order breakpoints.
No optimization solver or NumPy is required for this reference.
"""
from __future__ import annotations
import argparse
import bisect
import csv
import itertools
import json
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"python"))
from tep_data import CASES, DC_CASES, load_study
from network_reference import table, require, close

TOL=1e-5
COST_TOL=0.10
FIXTURE=HERE/"tep_reference_objectives.json"
BASIS=((1.,0.),(0.,1.),(-1.,-1.))


def merit_curve(offers):
    """Cumulative power and cost for sorted nonnegative offers, including ENS."""
    power=[0.]; cost=[0.]; prices=[]
    for cap,price in sorted(offers,key=lambda p:p[1]):
        if cap>1e-12:
            power.append(power[-1]+cap)
            cost.append(cost[-1]+cap*price)
            prices.append(price)
    return power,cost,prices


def merit_value(curve,amount):
    powers,costs,prices=curve
    amount=min(max(amount,0.),powers[-1])
    k=min(bisect.bisect_right(powers,amount)-1,len(prices)-1)
    return 0. if k<0 else costs[k]+(amount-powers[k])*prices[k]


def active_lines(s,design):
    return [l for l in s.lines if not l.candidate or design[l.name]]


def fixed_limits(s,design,dc):
    """Return halfplanes in (q_A,q_B), using direct 2x2 triangle equations."""
    active=active_lines(s,design)
    require(len(s.buses)==3 and s.buses==("A","B","C"),"Reference requires triangle A,B,C")
    require(all((l.origin,l.destination) in (("A","B"),("A","C"),("B","C"))
                and math.isclose(l.reactance,s.lines[0].reactance) for l in active),
            "Reference requires oriented parallel equal-reactance circuits")
    if not dc:
        return [(sign*u,sign*v,sum(l.limit for l in active if b in (l.origin,l.destination)))
                for b,(u,v) in zip(s.buses,BASIS) for sign in (1,-1)]
    a,b,c=(sum((l.origin,l.destination)==pair for l in active)
           for pair in (("A","B"),("A","C"),("B","C")))
    require(min(a,b,c)>0,"Reference requires intact existing triangle")
    # Let x = S/X*(theta_A-theta_B), y = S/X*(theta_A-theta_C).
    # q_A = a*x+b*y; q_B = -(a+c)*x+c*y.
    det=a*c+b*(a+c)
    x=(c/det,-b/det); y=((a+c)/det,a/det)
    coefficients={("A","B"):x,("A","C"):y,("B","C"):(y[0]-x[0],y[1]-x[1])}
    # Parallel lines with identical X have identical flow, so the smallest
    # rating on each corridor determines the active limit.
    return [(sign*u,sign*v,min(l.limit for l in active if (l.origin,l.destination)==pair))
            for pair,(u,v) in coefficients.items() for sign in (1,-1)]


def state_curves(s,k):
    """Build three separable cost curves. ENS is a bounded virtual last offer."""
    demand=[s.demand[k,b] for b in s.buses]
    curves=[]
    for b,d in zip(s.buses,demand):
        offers=[(s.maximum[k,g],s.cost[g]) for g in s.assets if s.mapping[g]==b]
        offers.append((d,s.penalty))
        curves.append(merit_curve(offers))
    return demand,curves


def dispatch_cost(limits,data):
    demand,curves=data
    inequalities=list(limits)
    eqs=list(limits)
    for (u,v),d,curve in zip(BASIS,demand,curves):
        powers=curve[0]
        inequalities.extend(((u,v,powers[-1]-d),(-u,-v,d)))
        # Generator merit-order breakpoints plus the end bounds.
        eqs.extend((u,v,p-d) for p in powers)
    best=math.inf
    for (a,b,c),(e,f,g) in itertools.combinations(eqs,2):
        determinant=a*f-b*e
        if abs(determinant)<1e-12:
            continue
        x=(c*f-b*g)/determinant
        y=(a*g-c*e)/determinant
        if any(u*x+v*y>w+TOL for u,v,w in inequalities):
            continue
        value=sum(merit_value(curve,d+u*x+v*y) for (u,v),d,curve in zip(BASIS,demand,curves))
        best=min(best,value)
    require(math.isfinite(best),"Fixed-design dispatch has no feasible vertex")
    return best


def enumerate_designs(s):
    """Return the exact (floating-point) annual operating costs for 8 designs."""
    data={k:state_curves(s,k) for k in s.states}
    out={}
    for dc in (False,True):
        for bits in itertools.product((0,1),repeat=len(s.candidates)):
            design=dict(zip(s.candidates,bits))
            limits=fixed_limits(s,design,dc)
            op=math.fsum(s.hours[k]*dispatch_cost(limits,data[k]) for k in s.states)
            capex=sum(l.annual_cost*design[l.name] for l in s.lines if l.candidate)
            out["dc" if dc else "transport",bits]=(op,capex)
    return out


def exact_objectives(s,results):
    def best(model,multiplier=1.):
        return min((op+multiplier*cost,bits) for (m,bits),(op,cost) in results.items() if m==model)
    t,tbits=best("transport")
    d,dbits=best("dc")
    high,hbits=best("dc",s.high_cost_multiplier)
    zero=(0,)*len(s.candidates)
    op,cost=results["dc",tbits]
    return {"no_build":(results["dc",zero][0],zero),
            "transport":(t,tbits),"dc":(d,dbits),
            "high_cost":(high,hbits),"transport_evaluated":(op+cost,tbits)}


def audit(directory,s,reference,relaxed_expected):
    """Audit full primal CSV bundles and compare fixed-design/optimal costs."""
    cases=CASES; g=s.assets; b=s.buses; l=tuple(a.name for a in s.lines); k=s.states
    results=table(directory,"results","case status objective_eur generation_cost_eur ens_cost_eur investment_cost_eur ens_mwh fixed_generation_cost_eur",
                  "case",((c,) for c in cases))
    builds=table(directory,"builds","case l fraction","case l",itertools.product(cases,s.candidates))
    disp=table(directory,"dispatch","case sc n g output_mw","case sc n g",
               ((c,*t,a) for c in cases for t in k for a in g))
    buses=table(directory,"buses","case sc n b unserved_mw","case sc n b",
                ((c,*t,a) for c in cases for t in k for a in b))
    flows=table(directory,"flows","case sc n l flow_mw","case sc n l",
                ((c,*t,a) for c in cases for t in k for a in l))
    angles=table(directory,"angles","case sc n b angle_rad","case sc n b",
                 ((c,*t,a) for c in DC_CASES for t in k for a in b))
    objectives={}
    design_by_case={}
    for case in cases:
        r=results[case,];require(r["status"]=="optimal",f"{case}: status not optimal")
        z={a:float(builds[case,a]["fraction"]) for a in s.candidates}
        for a,v in z.items():
            require(-TOL<=v<=1+TOL,f"{case}/{a}: investment domain")
            if case!="relaxed":close(v,round(v),f"{case}/{a}: integrality")
        design_by_case[case]=tuple(round(z[a]) for a in s.candidates)
        if case=="no_build":require(all(abs(v)<=TOL for v in z.values()),"No-build case built a line")
        generation=ens=0.
        for t in k:
            inject={a:0. for a in b}
            for a in g:
                power=float(disp[case,*t,a]["output_mw"])
                require(-TOL<=power<=s.maximum[t,a]+TOL,f"{case}/{t}/{a}: generation limit")
                inject[s.mapping[a]]+=power
                generation+=s.hours[t]*s.cost[a]*power
            for a in b:
                u=float(buses[case,*t,a]["unserved_mw"])
                require(-TOL<=u<=s.demand[t,a]+TOL,f"{case}/{t}/{a}: ENS limit")
                inject[a]+=u-s.demand[t,a]
                ens+=s.hours[t]*u
            if case in DC_CASES:
                angle={a:float(angles[case,*t,a]["angle_rad"]) for a in b}
                close(angle[s.reference],0.,f"{case}/{t}: reference angle")
            for line in s.lines:
                f=float(flows[case,*t,line.name]["flow_mw"])
                v=z[line.name] if line.candidate else 1.
                require(abs(f)<=line.limit*v+TOL,f"{case}/{t}/{line.name}: rating")
                inject[line.origin]-=f; inject[line.destination]+=f
                if case in DC_CASES:
                    residual=f-s.base/line.reactance*(angle[line.origin]-angle[line.destination])
                    bound=s.big_m.get(line.name,0.)*(1-v)
                    require(abs(residual)<=bound+TOL,f"{case}/{t}/{line.name}: conditional DC")
            for a in b:close(inject[a],0.,f"{case}/{t}/{a}: balance")
        investment=sum(l.annual_cost*z[l.name]*s.multiplier(case) for l in s.lines if l.candidate)
        penalty=s.penalty*ens; total=generation+penalty+investment
        for field,expected in (("objective_eur",total),("generation_cost_eur",generation),
                ("ens_cost_eur",penalty),("investment_cost_eur",investment),
                ("ens_mwh",ens),("fixed_generation_cost_eur",s.fixed_generation_cost)):
            close(float(r[field]),expected,f"{case}: {field}",COST_TOL if field!="ens_mwh" else TOL)
        if case in reference:
            expected,bits=reference[case]
            close(total,expected,f"{case}: independent enumeration",COST_TOL)
            require(design_by_case[case]==bits,f"{case}: independent optimum design")
        else:
            close(total,relaxed_expected,"LP objective vs independent SciPy fixture",COST_TOL)
        objectives[case]=total
    require(design_by_case["transport"]==design_by_case["transport_evaluated"],"Wrong transport design evaluated")
    require(objectives["relaxed"]<=objectives["dc"]+COST_TOL,"LP bound above MILP optimum")
    require(objectives["transport"]<=objectives["dc"]+COST_TOL,"Transport bound above DC optimum")
    require(objectives["dc"]<=objectives["no_build"]+COST_TOL,"Optional builds worsened optimum")
    require(objectives["dc"]<=objectives["high_cost"]+COST_TOL,"Higher capex reduced optimum")
    require(objectives["dc"]<=objectives["transport_evaluated"]+COST_TOL,"Transport design beat DC optimum")
    print(f"{directory}: all six objectives, designs, balances, conditional flows, costs and ENS verified")
    return objectives


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directories",type=Path,nargs="*")
    p.add_argument("--enumerate",action="store_true")
    p.add_argument("--portfolio-output",type=Path)
    args=p.parse_args()
    s=load_study()
    portfolios=enumerate_designs(s)
    reference=exact_objectives(s,portfolios)
    if args.portfolio_output:
        with args.portfolio_output.open("w",newline="",encoding="utf-8") as f:
            writer=csv.writer(f,lineterminator="\n")
            writer.writerow(["model",*s.candidates,"operation_eur","investment_eur"])
            for (model,bits),(op,capex) in portfolios.items():
                writer.writerow([model,*bits,op,capex])
    if args.enumerate:
        for (model,bits),(op,capex) in portfolios.items():print(model,bits,round(op/1e6,6),capex/1e6)
        for case,(obj,bits) in reference.items():print(case,obj,bits)
    else:
        fixture=json.loads(FIXTURE.read_text())
        for case,(obj,bits) in reference.items():
            close(obj,fixture[case]["objective_eur"],case,COST_TOL)
            require(list(bits)==fixture[case]["design"],f"{case}: fixture design")
        for d in args.directories:audit(d,s,reference,fixture["relaxed"]["objective_eur"])


if __name__=="__main__":
    main()
