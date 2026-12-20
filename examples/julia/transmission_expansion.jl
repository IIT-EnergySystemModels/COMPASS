"""Single-year transmission expansion planning using JuMP and the 16G-TEP overlay."""
module TransmissionExpansion

using JuMP
import HiGHS
include("generation_expansion.jl")
using .GenerationExpansion: records, number, load_study, State

const DATA = joinpath(@__DIR__, "..", "data", "compass_16g", "variants")
const CASES = ("no_build","transport","dc","relaxed","high_cost","transport_evaluated")
const DC_CASES = Tuple(c for c in CASES if c != "transport")
const DEFAULT_OPTIMIZER = optimizer_with_attributes(HiGHS.Optimizer,"threads"=>1,
    "random_seed"=>0,"time_limit"=>180.,"mip_rel_gap"=>0.,"mip_abs_gap"=>1e-8,"output_flag"=>false)

"""A fixed existing or candidate circuit (MW, p.u., annual EUR)."""
struct Line
    name::String
    origin::String
    destination::String
    limit::Float64
    reactance::Float64
    annual_cost::Float64
end

"""Validated fixed-generation transmission planning inputs."""
struct Study
    buses::Vector{String}
    assets::Vector{String}
    states::Vector{State}
    mapping::Dict{String,String}
    lines::Vector{Line}
    candidates::Vector{String}
    existing::Vector{String}
    maximum::Dict{Tuple{State,String},Float64}
    cost::Dict{String,Float64}
    demand::Dict{Tuple{State,String},Float64}
    hours::Dict{State,Float64}
    penalty::Float64
    base::Float64
    reference::String
    big_m::Dict{String,Float64}
    fixed_generation_cost::Float64
    high_cost_multiplier::Float64
end

function path_bounds(buses,lines,base)
    d=Dict((i,j)=>(i==j ? 0. : Inf) for i in buses for j in buses)
    for l in lines
        if l.annual_cost==0.
            bound=min(d[l.origin,l.destination],l.limit*l.reactance/base)
            d[l.origin,l.destination]=bound
            d[l.destination,l.origin]=bound
        end
    end
    for k in buses, i in buses, j in buses
        d[i,j]=min(d[i,j],d[i,k]+d[k,j])
    end
    all(isfinite,values(d)) || error("Existing network must be connected for valid candidate angle bounds")
    return d
end

"""Read the GEP and NET predecessors and the small candidate overlay."""
function load_tep(;directory=DATA)
    gep=load_study("base";directory=joinpath(directory,"16G-GEP"))
    net=joinpath(directory,"16G-NET")
    tep=joinpath(directory,"16G-TEP")
    br=records("buses",net)
    buses=[r["b"] for r in br]
    shares=Dict(r["b"]=>number(r["pDemandShare"]) for r in br)
    allunique(buses) && isapprox(sum(values(shares)),1.;atol=1e-12) ||
        throw(ArgumentError("Invalid bus shares"))
    mr=records("asset_bus",net)
    mapping=Dict(r["g"]=>r["b"] for r in mr)
    fixed=records("fixed_generation",tep)
    fractions=Dict(r["g"]=>number(r["fraction"]) for r in fixed)
    length(mapping)==length(mr) && length(fractions)==length(fixed) &&
        Set(keys(fractions))==Set(gep.gn) && isempty(intersect(keys(mapping),keys(fractions))) &&
        all(v in (0.,1.) for v in values(fractions)) || throw(ArgumentError("Invalid fixed generation portfolio"))
    merge!(mapping,Dict(r["g"]=>r["b"] for r in fixed))
    Set(keys(mapping))==Set(gep.g) && all(b in buses for b in values(mapping)) ||
        throw(ArgumentError("Generator mapping must cover the GEP fleet"))
    lines=Line[]
    for (candidate,source,filename) in ((false,net,"lines"),(true,tep,"candidates"))
        for r in records(filename,source)
            l=Line(r["l"],r["pFromBus"],r["pToBus"],number(r["pLineCapacity"]),
                   number(r["pReactance"]),candidate ? number(r["pLineInvestmentCost"]) : 0.)
            l.origin in buses && l.destination in buses && l.origin!=l.destination &&
                min(l.reactance,l.limit)>0 && candidate==(l.annual_cost>0) ||
                throw(ArgumentError("Invalid line $(l.name)"))
            push!(lines,l)
        end
    end
    allunique([l.name for l in lines]) || throw(ArgumentError("Duplicate line IDs"))
    candidates=[l.name for l in lines if l.annual_cost>0]
    existing=[l.name for l in lines if l.annual_cost==0]
    isempty(candidates) && throw(ArgumentError("No candidate circuits"))
    system=only(records("system",net))
    base=number(system["pBasePower"])
    ref=system["reference_bus"]
    high=number(only(records("system",tep))["high_cost_multiplier"])
    base>0 && ref in buses && high>1 || throw(ArgumentError("Invalid base, reference or cost multiplier"))
    bounds=path_bounds(buses,lines,base)
    big_m=Dict(l.name=>base/l.reactance*bounds[l.origin,l.destination] for l in lines if l.annual_cost>0)
    capacity=Dict(g=>gep.existing[g]+gep.maximum_new[g]*get(fractions,g,0.) for g in gep.g)
    fixed_cost=sum(gep.investment_cost[g]*gep.maximum_new[g]*fractions[g] for g in gep.gn)
    maximum=Dict((k,g)=>gep.availability[k,g]*capacity[g] for k in gep.states for g in gep.g)
    demand=Dict((k,b)=>gep.demand[k]*shares[b] for k in gep.states for b in buses)
    return Study(buses,gep.g,gep.states,mapping,lines,candidates,existing,maximum,gep.variable_cost,
                 demand,gep.hours,gep.penalty,base,ref,big_m,fixed_cost,high)
end

function multiplier(s,case)
    return case=="high_cost" ? s.high_cost_multiplier : 1.
end

function fixed_build(s,case,transport_design)
    if case=="no_build"
        return Dict(l=>0. for l in s.candidates)
    elseif case=="transport_evaluated"
        transport_design===nothing && throw(ArgumentError("Solve transport first"))
        Set(keys(transport_design))==Set(s.candidates) &&
            all(abs(v-round(v))<=1e-6 && 0<=round(v)<=1 for v in values(transport_design)) ||
            throw(ArgumentError("Expected complete binary transport design"))
        return Dict(l=>round(v) for (l,v) in transport_design)
    end
    return Dict{String,Float64}()
end

"""Assemble one LP/MILP with an injectable optimizer; objective scaled to million EUR."""
function build_model(s,case,transport_design=nothing;optimizer=DEFAULT_OPTIMIZER)
    case in CASES || throw(ArgumentError("Unknown case $case"))
    model=Model(optimizer)
    set_silent(model)
    line=Dict(l.name=>l for l in s.lines)
    names=[l.name for l in s.lines]
    by_bus=Dict(b=>[g for g in s.assets if s.mapping[g]==b] for b in s.buses)
    incoming=Dict(b=>[l.name for l in s.lines if l.destination==b] for b in s.buses)
    outgoing=Dict(b=>[l.name for l in s.lines if l.origin==b] for b in s.buses)
    fixed=fixed_build(s,case,transport_design)
    @variable(model,0<=vBuildLine[l in s.candidates]<=1)
    if case != "relaxed" && isempty(fixed)
        for l in s.candidates
            set_binary(vBuildLine[l])
        end
    end
    for (l,v) in fixed
        fix(vBuildLine[l],v;force=true)
    end
    @variable(model,0<=vOutput[k in s.states,g in s.assets]<=s.maximum[k,g])
    @variable(model,0<=vUnservedPower[k in s.states,b in s.buses]<=s.demand[k,b])
    @variable(model,-line[l].limit<=vLineFlow[k in s.states,l in names]<=line[l].limit)
    @constraint(model,eBalance[k in s.states,b in s.buses],
        sum(vOutput[k,g] for g in by_bus[b])+vUnservedPower[k,b]+
        sum(vLineFlow[k,l] for l in incoming[b])-sum(vLineFlow[k,l] for l in outgoing[b])==s.demand[k,b])
    @constraint(model,eCandidateUpper[k in s.states,l in s.candidates],
        vLineFlow[k,l]<=line[l].limit*vBuildLine[l])
    @constraint(model,eCandidateLower[k in s.states,l in s.candidates],
        -line[l].limit*vBuildLine[l]<=vLineFlow[k,l])
    if case in DC_CASES
        @variable(model,vVoltageAngle[k in s.states,b in s.buses])
        for k in s.states
            fix(vVoltageAngle[k,s.reference],0.;force=true)
        end
        @expression(model,residual[k in s.states,l in names],
            vLineFlow[k,l]-s.base/line[l].reactance*(vVoltageAngle[k,line[l].origin]-vVoltageAngle[k,line[l].destination]))
        @constraint(model,eDCFlow[k in s.states,l in s.existing],residual[k,l]==0)
        @constraint(model,eCandidateDCUpper[k in s.states,l in s.candidates],
            residual[k,l]<=s.big_m[l]*(1-vBuildLine[l]))
        @constraint(model,eCandidateDCLower[k in s.states,l in s.candidates],
            -s.big_m[l]*(1-vBuildLine[l])<=residual[k,l])
    end
    @objective(model,Min,(sum(multiplier(s,case)*line[l].annual_cost*vBuildLine[l] for l in s.candidates)+
        sum(s.hours[k]*(sum(s.cost[g]*vOutput[k,g] for g in s.assets)+
                        s.penalty*sum(vUnservedPower[k,b] for b in s.buses)) for k in s.states))/1e6)
    return model
end

"""Primal solution using original keys, MW, radians, and EUR."""
struct Solution
    objective::Float64
    build::Dict{String,Float64}
    generation::Dict{Tuple{State,String},Float64}
    unserved::Dict{Tuple{State,String},Float64}
    flow::Dict{Tuple{State,String},Float64}
    angle::Dict{Tuple{State,String},Float64}
end

function extract_solution(s,case,model)
    termination_status(model)==JuMP.MOI.OPTIMAL && has_values(model) &&
        primal_status(model)==JuMP.MOI.FEASIBLE_POINT ||
        error("$case: no proven optimal feasible solution ($(termination_status(model)))")
    z=model[:vBuildLine]; g=model[:vOutput]; u=model[:vUnservedPower]; f=model[:vLineFlow]
    angles=Dict{Tuple{State,String},Float64}()
    if case in DC_CASES
        a=model[:vVoltageAngle]
        angles=Dict((k,b)=>value(a[k,b]) for k in s.states for b in s.buses)
    end
    return Solution(objective_value(model)*1e6,Dict(l=>value(z[l]) for l in s.candidates),
        Dict((k,j)=>value(g[k,j]) for k in s.states for j in s.assets),
        Dict((k,b)=>value(u[k,b]) for k in s.states for b in s.buses),
        Dict((k,l.name)=>value(f[k,l.name]) for k in s.states for l in s.lines),angles)
end

"""Optimize and extract only after an optimal status is available."""
function solve(s,case,transport_design=nothing;optimizer=DEFAULT_OPTIMIZER)
    model=build_model(s,case,transport_design;optimizer)
    optimize!(model)
    return extract_solution(s,case,model)
end

function write_csv(path,header,rows)
    open(path,"w") do io
        println(io,join(split(header),','))
        for row in rows
            println(io,join(row,','))
        end
    end
    return nothing
end

"""Run the matched suite and export every primal quantity and cost component."""
function run(directory;optimizer=DEFAULT_OPTIMIZER)
    s=load_tep()
    results=Tuple{String,String,Float64,Float64,Float64,Float64,Float64,Float64}[]
    builds=Tuple{String,String,Float64}[]
    dispatch=Tuple{String,String,String,String,Float64}[]
    buses=similar(dispatch,0);flows=similar(dispatch,0);angles=similar(dispatch,0)
    transport_design=nothing
    for case in CASES
        sol=solve(s,case,transport_design;optimizer)
        if case=="transport"
            transport_design=sol.build
        end
        generation=sum(s.hours[k]*s.cost[g]*sol.generation[k,g] for k in s.states for g in s.assets)
        ens=sum(s.hours[k]*sol.unserved[k,b] for k in s.states for b in s.buses)
        investment=sum(l.annual_cost*multiplier(s,case)*sol.build[l.name] for l in s.lines if l.annual_cost>0)
        push!(results,(case,"optimal",sol.objective,generation,ens*s.penalty,investment,ens,s.fixed_generation_cost))
        append!(builds,[(case,l,sol.build[l]) for l in s.candidates])
        append!(dispatch,[(case,k...,g,sol.generation[k,g]) for k in s.states for g in s.assets])
        append!(buses,[(case,k...,b,sol.unserved[k,b]) for k in s.states for b in s.buses])
        append!(flows,[(case,k...,l.name,sol.flow[k,l.name]) for k in s.states for l in s.lines])
        if case in DC_CASES
            append!(angles,[(case,k...,b,sol.angle[k,b]) for k in s.states for b in s.buses])
        end
        println("$case: EUR $(sol.objective)")
    end
    mkpath(directory)
    for (name,header,rows) in (
        ("results","case status objective_eur generation_cost_eur ens_cost_eur investment_cost_eur ens_mwh fixed_generation_cost_eur",results),
        ("builds","case l fraction",builds),("dispatch","case sc n g output_mw",dispatch),
        ("buses","case sc n b unserved_mw",buses),("flows","case sc n l flow_mw",flows),
        ("angles","case sc n b angle_rad",angles))
        write_csv(joinpath(directory,name*".csv"),header,rows)
    end
    return nothing
end

end # module

if abspath(PROGRAM_FILE)==@__FILE__
    length(ARGS)==1 || error("Usage: julia --project=. examples/julia/transmission_expansion.jl OUTPUT")
    TransmissionExpansion.run(ARGS[1])
end
