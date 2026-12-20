"""Direct stochastic generation expansion with continuous operation in JuMP."""
module GenerationExpansion

using JuMP
import HiGHS

const DATA = joinpath(@__DIR__, "..", "data", "compass_16g", "variants", "16G-GEP")
const CASES = ("no_build", "base", "relaxed", "peak")
const State = Tuple{String,String}

"""Validated shared annual accounting inputs, preserving scenario and asset keys."""
struct Study
    label::String
    g::Vector{String}
    gn::Vector{String}
    states::Vector{State}
    existing::Dict{String,Float64}
    maximum_new::Dict{String,Float64}
    investment_cost::Dict{String,Float64}
    variable_cost::Dict{String,Float64}
    demand::Dict{State,Float64}
    hours::Dict{State,Float64}
    availability::Dict{Tuple{State,String},Float64}
    penalty::Float64
end

function records(name, directory)
    path = joinpath(directory, name * ".csv")
    lines = readlines(path)
    fields = String.(split(first(lines), ','))
    rows = Dict{String,String}[]
    for line in lines[2:end]
        cells = String.(split(line, ','; keepempty=true))
        length(cells) == length(fields) && !occursin('"', line) ||
            throw(ArgumentError("Invalid CSV row in $path"))
        push!(rows, Dict(zip(fields, cells)))
    end
    return rows
end

function number(field)
    x = parse(Float64, field)
    isfinite(x) && x >= 0 || throw(DomainError(x, "Expected finite nonnegative coefficient"))
    return x
end

"""Load and validate the same case tables used by the Pyomo model."""
function load_study(label; directory=DATA)
    label in CASES || throw(ArgumentError("Unknown GEP case $label"))
    g = String[]
    existing = Dict{String,Float64}()
    maximum_new = Dict{String,Float64}()
    investment_cost = Dict{String,Float64}()
    variable_cost = Dict{String,Float64}()
    for r in records("assets", directory)
        j = r["g"]
        haskey(existing,j) && throw(ArgumentError("Duplicate asset $j"))
        push!(g,j)
        existing[j] = number(r["pExistingPowerCapacity"])
        maximum_new[j] = number(r["pMaxNewCapacity"])
        investment_cost[j] = number(r["pAnnualInvestmentCost"])
        variable_cost[j] = number(r["pVariableCost"])
        (existing[j] > 0) != (maximum_new[j] > 0) ||
            throw(ArgumentError("Existing and candidate capacity must be disjoint: $j"))
    end
    gn = [j for j in g if maximum_new[j] > 0]
    isempty(gn) && throw(ArgumentError("No candidates"))
    states = State[]
    demand = Dict{State,Float64}()
    hours = Dict{State,Float64}()
    probabilities = Dict{String,Float64}()
    totals = Dict{Tuple{String,String},Float64}()
    for r in records("states",directory)
        sc, n = r["sc"], r["n"]
        k = (sc,n)
        haskey(demand,k) && throw(ArgumentError("Duplicate state $k"))
        push!(states,k)
        prob, duration = number(r["pScenarioProbability"]), number(r["pDuration"])
        0 < prob <= 1 && duration > 0 && get!(probabilities,sc,prob) == prob ||
            throw(ArgumentError("Invalid probability or duration for $k"))
        demand[k] = number(r["pDemand"])
        for field in ("base_weight","peak_weight")
            totals[(sc,field)] = get(totals,(sc,field),0.)+duration*number(r[field])
        end
        hours[k] = duration*prob*number(r[label=="peak" ? "peak_weight" : "base_weight"])
    end
    isapprox(sum(values(probabilities)),1;atol=1e-10) ||
        throw(ArgumentError("Scenario probabilities do not sum to one"))
    all(isapprox(v,8736;atol=1e-6) for v in values(totals)) ||
        throw(ArgumentError("Conditional weights must represent 8736 hours"))
    availability = Dict{Tuple{State,String},Float64}()
    seen = Set{State}()
    for r in records("availability",directory)
        k = (r["sc"],r["n"])
        k in seen && throw(ArgumentError("Duplicate availability state $k"))
        Set(keys(r)) == Set(vcat(["sc","n"],g)) ||
            throw(ArgumentError("Availability asset columns do not match assets"))
        push!(seen,k)
        for j in g
            av = number(r[j])
            av <= 1 || throw(DomainError(av,"Availability exceeds one for $k/$j"))
            availability[(k,j)] = av
        end
    end
    seen == Set(states) || throw(ArgumentError("Availability/state key mismatch"))
    penalty = number(only(records("system",directory))["pUnservedEnergyCost"])
    return Study(label,g,gn,states,existing,maximum_new,investment_cost,variable_cost,
                 demand,hours,availability,penalty)
end

"""Assemble the direct MILP or its LP relaxation with a supplied optimizer."""
function build_model(s::Study, optimizer)
    model = Model(optimizer)
    @variable(model, 0 <= vBuildGeneration[g in s.gn] <= 1)
    if s.label != "relaxed"
        for g in s.gn
            set_binary(vBuildGeneration[g])
        end
    end
    if s.label == "no_build"
        for g in s.gn
            fix(vBuildGeneration[g], 0; force=true)
        end
    end
    @variable(model, 0 <= vNewCapacity[g in s.gn] <= s.maximum_new[g])
    @variable(model, vInstalledCapacity[g in s.g] >= 0)
    @variable(model, vOutput[k in s.states,g in s.g] >= 0)
    @variable(model, 0 <= vUnservedPower[k in s.states] <= s.demand[k])
    @constraint(model, eCandidateBuild[g in s.gn],
        vNewCapacity[g] == s.maximum_new[g]*vBuildGeneration[g])
    @constraint(model, eCapacityCarryOver[g in s.g],
        vInstalledCapacity[g] == s.existing[g] + (g in s.gn ? vNewCapacity[g] : 0))
    @constraint(model, eMaxOutput[k in s.states,g in s.g],
        vOutput[k,g] <= s.availability[(k,g)]*vInstalledCapacity[g])
    @constraint(model, eBalance[k in s.states],
        sum(vOutput[k,g] for g in s.g)+vUnservedPower[k] == s.demand[k])
    @objective(model, Min,
        sum(s.investment_cost[g]*vNewCapacity[g] for g in s.gn) +
        sum(s.hours[k]*(sum(s.variable_cost[g]*vOutput[k,g] for g in s.g) +
                         s.penalty*vUnservedPower[k]) for k in s.states))
    return model
end

"""Typed keyed result; no values are read before optimal status is verified."""
struct Solution
    objective::Float64
    fraction::Dict{String,Float64}
    capacity::Dict{String,Float64}
    output::Dict{Tuple{State,String},Float64}
    shortage::Dict{State,Float64}
end

function solve(s::Study, optimizer)
    m = build_model(s,optimizer)
    optimize!(m)
    assert_is_solved_and_feasible(m)
    termination_status(m) == JuMP.MOI.OPTIMAL && has_values(m) ||
        error("GEP solve did not reach optimum: $(termination_status(m))")
    z,x,p,ens = m[:vBuildGeneration],m[:vNewCapacity],m[:vOutput],m[:vUnservedPower]
    return Solution(objective_value(m),Dict(g=>value(z[g]) for g in s.gn),
        Dict(g=>value(x[g]) for g in s.gn),
        Dict((k,g)=>value(p[k,g]) for k in s.states for g in s.g),
        Dict(k=>value(ens[k]) for k in s.states))
end

"""Solve all published cases and write normalized results, builds and dispatch."""
function run(directory)
    mkpath(directory)
    optimizer = optimizer_with_attributes(HiGHS.Optimizer,"threads"=>1,"time_limit"=>120.0,
        "mip_rel_gap"=>0.0,"output_flag"=>false)
    open(joinpath(directory,"results.csv"),"w") do results
        open(joinpath(directory,"builds.csv"),"w") do builds
            open(joinpath(directory,"dispatch.csv"),"w") do dispatch
                println(results,"case_id,status,objective")
                println(builds,"case_id,g,fraction,new_mw")
                println(dispatch,join(vcat(["case_id","sc","n","unserved_mw"],load_study("base").g),','))
                for label in CASES
                    s = load_study(label)
                    r = solve(s,optimizer)
                    println(results,join((label,"optimal",r.objective),','))
                    for g in s.gn
                        println(builds,join((label,g,r.fraction[g],r.capacity[g]),','))
                    end
                    for k in s.states
                        println(dispatch,join((label,k...,r.shortage[k],(r.output[(k,g)] for g in s.g)...),','))
                    end
                    println("$label: EUR $(r.objective)")
                end
            end
        end
    end
    return nothing
end

end # module

if abspath(PROGRAM_FILE) == @__FILE__
    length(ARGS) == 1 || error("Usage: julia --project=. examples/julia/generation_expansion.jl OUTPUT")
    GenerationExpansion.run(ARGS[1])
end
