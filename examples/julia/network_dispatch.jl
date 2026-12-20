"""Network-constrained economic dispatch in JuMP, using the shared 16G-NET overlay."""
module NetworkDispatch

using JuMP
import HiGHS
using LinearAlgebra
using DelimitedFiles: readdlm

const VARIANTS = joinpath(@__DIR__,"..","data","compass_16g","variants")
const CASES = ("copperplate","transport","dc","ptdf","transport_tight","dc_tight","security")
const DC_CASES = ("dc","ptdf","dc_tight","security")
const ANGLE_CASES = ("dc","dc_tight","security")
const DEFAULT_OPTIMIZER = optimizer_with_attributes(HiGHS.Optimizer,"threads"=>1,
    "random_seed"=>0,"time_limit"=>30.,"output_flag"=>false)

struct Asset
    name::String
    bus::String
    maximum::Float64
    cost::Float64
end

struct Line
    name::String
    origin::String
    destination::String
    limit::Float64
    reactance::Float64
end

"""Validated one-interval ED data and connected network overlay."""
struct Study
    buses::Vector{String}
    assets::Vector{Asset}
    lines::Vector{Line}
    demand::Dict{String,Float64}
    duration::Float64
    scenario::String
    interval::String
    base_power::Float64
    reference::String
    tightened_line::String
    tightened_limit::Float64
end

function rows(path,fields)
    data,header = readdlm(path,',',String;header=true,quotes=true)
    vec(header)==split(fields) && size(data,2)==length(split(fields)) &&
        size(data,1)>0 && all(!isempty,data) || throw(ArgumentError("Invalid CSV: $path"))
    return eachrow(data)
end

function number(value;positive=false)
    v=parse(Float64,value)
    isfinite(v) && (positive ? v>0 : v>=0) || throw(DomainError(v,"Invalid input coefficient"))
    return v
end

function unique_ids(ids,key)
    allunique(ids) || throw(ArgumentError("Duplicate $key identifiers"))
    return ids
end

function connected(buses,lines)
    seen=Set([first(buses)])
    while true
        extended=copy(seen)
        for l in lines
            l.origin in seen && push!(extended,l.destination)
            l.destination in seen && push!(extended,l.origin)
        end
        extended==seen && return seen==Set(buses)
        seen=extended
    end
end

"""Load the ED data and bus shares, asset mappings and line coefficients."""
function load_study(;net=joinpath(VARIANTS,"16G-NET"),ed=joinpath(VARIANTS,"16G-ED"))
    br=rows(joinpath(net,"buses.csv"),"b pDemandShare description")
    buses=unique_ids([r[1] for r in br],"bus")
    shares=Dict(r[1]=>number(r[2]) for r in br)
    isapprox(sum(values(shares)),1;rtol=0,atol=1e-12) || throw(ArgumentError("Demand shares must sum to one"))
    mr=rows(joinpath(net,"asset_bus.csv"),"g b")
    unique_ids([r[1] for r in mr],"asset mapping")
    mapping=Dict(r[1]=>r[2] for r in mr)
    gr=rows(joinpath(ed,"generators.csv"),"g technology pMaxOutput pVariableCost")
    ids=unique_ids([r[1] for r in gr],"generator")
    Set(keys(mapping))==Set(ids) && all(b in buses for b in values(mapping)) ||
        throw(ArgumentError("Asset mapping must cover the ED fleet and valid buses"))
    assets=[Asset(r[1],mapping[r[1]],number(r[3]),number(r[4])) for r in gr]
    lr=rows(joinpath(net,"lines.csv"),"l pFromBus pToBus pLineCapacity pReactance")
    unique_ids([r[1] for r in lr],"line")
    lines=[Line(r[1],r[2],r[3],number(r[4];positive=true),number(r[5];positive=true)) for r in lr]
    all(l.origin in buses && l.destination in buses && l.origin!=l.destination for l in lines) ||
        throw(ArgumentError("Invalid line endpoints"))
    connected(buses,lines) || throw(ArgumentError("This teaching solver expects a connected base network"))
    sy=only(rows(joinpath(net,"system.csv"),"pBasePower reference_bus tightened_line tightened_capacity_MW"))
    base=number(sy[1];positive=true)
    tight=number(sy[4];positive=true)
    sy[2] in buses && any(l.name==sy[3] && tight<l.limit for l in lines) ||
        throw(ArgumentError("Invalid reference bus or tightened line"))
    d=only(rows(joinpath(ed,"demand.csv"),"sc n pDemand pDuration"))
    total=number(d[3])
    return Study(buses,assets,lines,Dict(b=>total*shares[b] for b in buses),number(d[4];positive=true),
                 d[1],d[2],base,sy[2],sy[3],tight)
end

function limits(study,case)
    case in CASES || throw(ArgumentError("Unknown case $case"))
    return Dict(l.name=>(endswith(case,"_tight") && l.name==study.tightened_line ? study.tightened_limit : l.limit)
                for l in study.lines)
end

"""DC transfer and outage sensitivities with reference-bus withdrawal."""
struct Factors
    incidence::Matrix{Float64}
    coefficient::Vector{Float64}
    isf::Matrix{Float64}
    lodf::Matrix{Float64}
end

"""Compute sensitivities by solving a reduced Laplacian system; mask bridges."""
function factors(study)
    A=zeros(length(study.buses),length(study.lines))
    idx=Dict(b=>i for (i,b) in enumerate(study.buses))
    for (j,l) in enumerate(study.lines)
        A[idx[l.origin],j]=1
        A[idx[l.destination],j]=-1
    end
    coef=[study.base_power/l.reactance for l in study.lines]
    K=A*Diagonal(coef)*A'
    free=[i for (i,b) in enumerate(study.buses) if b!=study.reference]
    H=zeros(length(study.lines),length(study.buses))
    H[:,free]=(K[free,free]\(A[free,:]*Diagonal(coef)))'
    T=H*A
    L=fill(NaN,size(T))
    for k in eachindex(study.lines)
        connected(study.buses,[l for (j,l) in enumerate(study.lines) if j!=k]) || continue
        denominator=1-T[k,k]
        abs(denominator)>=1e-10 || error("Ill-conditioned outage factor for $(study.lines[k].name)")
        L[:,k]=T[:,k]/denominator
        L[k,k]=-1.
    end
    return Factors(A,coef,H,L)
end

"""Construct one of the seven fixed-network LPs with an injectable optimizer."""
function build_model(s,case,f;optimizer=DEFAULT_OPTIMIZER)
    case in CASES || throw(ArgumentError("Unknown case $case"))
    model=Model(optimizer)
    set_silent(model)
    g=[a.name for a in s.assets]
    b=s.buses
    l=[a.name for a in s.lines]
    aset=Dict(a.name=>a for a in s.assets)
    line=Dict(a.name=>a for a in s.lines)
    by_bus=Dict(x=>[a.name for a in s.assets if a.bus==x] for x in b)
    incoming=Dict(x=>[a.name for a in s.lines if a.destination==x] for x in b)
    outgoing=Dict(x=>[a.name for a in s.lines if a.origin==x] for x in b)
    cap=limits(s,case)
    @variable(model,0<=vOutput[j in g]<=aset[j].maximum)
    @objective(model,Min,s.duration*sum(aset[j].cost*vOutput[j] for j in g))
    if case=="copperplate"
        @constraint(model,eSystemBalance,sum(vOutput[j] for j in g)==sum(values(s.demand)))
        return model
    end
    @variable(model,-cap[e]<=vLineFlow[e in l]<=cap[e])
    if case=="ptdf"
        H=Dict((e,x)=>f.isf[j,i] for (j,e) in enumerate(l) for (i,x) in enumerate(b))
        @constraint(model,eSystemBalance,sum(vOutput[j] for j in g)==sum(values(s.demand)))
        @constraint(model,ePTDFFlow[e in l],
            vLineFlow[e]-sum(H[e,x]*vOutput[j] for x in b for j in by_bus[x] if H[e,x]!=0)
            == -sum(H[e,x]*s.demand[x] for x in b))
        return model
    end
    @constraint(model,eBalance[x in b],sum(vOutput[j] for j in by_bus[x])+
        sum(vLineFlow[e] for e in incoming[x])-sum(vLineFlow[e] for e in outgoing[x])==s.demand[x])
    if case in ANGLE_CASES
        @variable(model,vVoltageAngle[x in b])
        fix(vVoltageAngle[s.reference],0.;force=true)
        @constraint(model,eDCFlow[e in l],vLineFlow[e]==s.base_power/line[e].reactance*
            (vVoltageAngle[line[e].origin]-vVoltageAngle[line[e].destination]))
    end
    if case=="security"
        all(isfinite,f.lodf) || error("Islanding outage requires an explicit island model")
        idx=Dict(e=>j for (j,e) in enumerate(l))
        @constraint(model,ePostOutageLimit[e in l,k in l; e != k],
            -cap[e]<=vLineFlow[e]+f.lodf[idx[e],idx[k]]*vLineFlow[k]<=cap[e])
    end
    return model
end

"""Optimal dispatch (MW), balance prices (EUR/MWh), flows (MW), angles (rad)."""
struct Solution
    objective::Float64
    dispatch::Dict{String,Float64}
    price::Dict{String,Float64}
    flow::Dict{String,Float64}
    angle::Dict{String,Float64}
end

function extract_solution(s,case,f,model)
    termination_status(model)==JuMP.MOI.OPTIMAL && has_values(model) &&
        primal_status(model)==JuMP.MOI.FEASIBLE_POINT && dual_status(model)==JuMP.MOI.FEASIBLE_POINT ||
        error("$case: missing optimal primal/dual solution ($(termination_status(model)))")
    g=model[:vOutput]
    # For minimization, the equality dual is the signed derivative with
    # respect to its RHS. shadow_price describes relaxation in either
    # active direction and is not the nodal price for an equality.
    price=Dict{String,Float64}()
    if case=="copperplate"
        price=Dict(b=>dual(model[:eSystemBalance])/s.duration for b in s.buses)
    elseif case=="ptdf"
        lambda=dual(model[:eSystemBalance])
        gamma=[dual(model[:ePTDFFlow][l.name]) for l in s.lines]
        price=Dict(b=>(lambda-dot(f.isf[:,i],gamma))/s.duration for (i,b) in enumerate(s.buses))
    else
        price=Dict(b=>dual(model[:eBalance][b])/s.duration for b in s.buses)
    end
    flow=case=="copperplate" ? Dict{String,Float64}() :
        Dict(l.name=>value(model[:vLineFlow][l.name]) for l in s.lines)
    angle=case in ANGLE_CASES ? Dict(b=>value(model[:vVoltageAngle][b]) for b in s.buses) :
        Dict{String,Float64}()
    return Solution(objective_value(model),Dict(a.name=>value(g[a.name]) for a in s.assets),price,flow,angle)
end

"""Optimize and extract only after verifying optimal primal and dual status."""
function solve(s,case,f;optimizer=DEFAULT_OPTIMIZER)
    model=build_model(s,case,f;optimizer)
    optimize!(model)
    return extract_solution(s,case,f,model)
end

function write_csv(path,header,records)
    open(path,"w") do io
        println(io,join(split(header),','))
        for r in records
            println(io,join(r,','))
        end
    end
    return nothing
end

"""Run all variants and write normalised teaching and validation tables."""
function run(directory;optimizer=DEFAULT_OPTIMIZER)
    s=load_study()
    f=factors(s)
    results=Tuple{String,String,Float64,Float64,Float64,Float64}[]
    generation=Tuple{String,String,Float64}[]
    buses=Tuple{String,String,Float64,Float64,Float64,Float64}[]
    flows=Tuple{String,String,Union{String,Float64},Float64,Float64}[]
    angles=Tuple{String,String,Float64}[]
    outages=Tuple{String,String,String,Float64,Float64,Float64}[]
    for case in CASES
        sol=solve(s,case,f;optimizer)
        gen=Dict(b=>sum(sol.dispatch[g.name] for g in s.assets if g.bus==b) for b in s.buses)
        injection=[gen[b]-s.demand[b] for b in s.buses]
        physical=f.isf*injection
        cap=limits(s,case)
        payment=s.duration*sum(sol.price[b]*s.demand[b] for b in s.buses)
        revenue=s.duration*sum(sol.price[b]*gen[b] for b in s.buses)
        push!(results,(case,"optimal",sol.objective,payment,revenue,payment-revenue))
        append!(generation,[(case,g.name,sol.dispatch[g.name]) for g in s.assets])
        append!(buses,[(case,b,s.demand[b],gen[b],injection[i],sol.price[b]) for (i,b) in enumerate(s.buses)])
        append!(flows,[(case,l.name,get(sol.flow,l.name,""),physical[j],cap[l.name]) for (j,l) in enumerate(s.lines)])
        append!(angles,[(case,b,sol.angle[b]) for b in s.buses if haskey(sol.angle,b)])
        if case in DC_CASES
            for (k,o) in enumerate(s.lines)
                all(isfinite,f.lodf[:,k]) || error("Cannot screen islanding outage $(o.name)")
                predicted=physical+f.lodf[:,k]*physical[k]
                for (j,l) in enumerate(s.lines)
                    push!(outages,(case,o.name,l.name,predicted[j],cap[l.name],max(0.,abs(predicted[j])-cap[l.name])))
                end
            end
        end
    end
    mkpath(directory)
    write_csv(joinpath(directory,"results.csv"),"case status objective_eur load_payment_eur generation_revenue_eur congestion_rent_eur",results)
    write_csv(joinpath(directory,"generation.csv"),"case g output_mw",generation)
    write_csv(joinpath(directory,"buses.csv"),"case b demand_mw generation_mw injection_mw price_eur_mwh",buses)
    write_csv(joinpath(directory,"flows.csv"),"case l modeled_flow_mw physical_dc_flow_mw limit_mw",flows)
    write_csv(joinpath(directory,"angles.csv"),"case b angle_rad",angles)
    write_csv(joinpath(directory,"contingencies.csv"),"case outage l flow_mw limit_mw overload_mw",outages)
    write_csv(joinpath(directory,"isf.csv"),"l b isf",((l.name,b,f.isf[j,i]) for (j,l) in enumerate(s.lines) for (i,b) in enumerate(s.buses)))
    write_csv(joinpath(directory,"lodf.csv"),"l outage lodf",((l.name,k.name,f.lodf[j,i]) for (j,l) in enumerate(s.lines) for (i,k) in enumerate(s.lines)))
    return nothing
end

end # module

if abspath(PROGRAM_FILE)==@__FILE__
    length(ARGS)==1 || error("Usage: julia --project=. examples/julia/network_dispatch.jl OUTPUT")
    NetworkDispatch.run(ARGS[1])
end
