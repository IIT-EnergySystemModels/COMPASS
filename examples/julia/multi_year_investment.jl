"""Two-year generation expansion with demand-pathway and weather uncertainty."""
module MultiYearInvestment

using JuMP
import HiGHS
include("generation_expansion.jl")
import .GenerationExpansion: records, number

const DATA = joinpath(@__DIR__, "..", "data", "compass_16g", "variants", "16G-ADV-I")
const CASES = ("det", "weather", "pathway", "both")
const State = Tuple{String,String,String}

"""Investment information available before the year's weather is revealed."""
struct Node
    parent::String
    year::Int
    probability::Float64
    scale::Float64
    discount::Float64
    weather_mode::String
end

"""Validated inputs, with distinct investment nodes and operating states."""
struct Study
    label::String
    base::GenerationExpansion.Study
    h::Vector{String}
    nodes::Dict{String,Node}
    states::Vector{State}
    demand::Dict{State,Float64}
    availability::Dict{Tuple{State,String},Float64}
    hours::Dict{State,Float64}
end

"""Read the same overlay and GEP predecessor as the Python study."""
function load_study(label; directory=DATA)
    label in CASES || throw(ArgumentError("Unknown multi-year case $label"))
    predecessor = joinpath(dirname(directory), "16G-GEP")
    base = GenerationExpansion.load_study("base"; directory=predecessor)
    h = String[]
    nodes = Dict{String,Node}()
    for row in records("nodes", directory)
        row["case_id"] == label || continue
        k = row["node"]
        haskey(nodes,k) && throw(ArgumentError("Duplicate node $label/$k"))
        push!(h,k)
        nodes[k] = Node(row["parent"],parse(Int,row["year"]),number(row["probability"]),
            number(row["demand_scale"]),number(row["discount"]),row["weather_mode"])
    end
    expected = label in ("pathway","both") ? ["Y1","Low","High"] : ["Y1","Y2"]
    h == expected || throw(ArgumentError("Invalid planning-node domain"))
    root = nodes["Y1"]
    root.parent == "-" && root.year == 1 && root.probability == root.scale == root.discount == 1 ||
        throw(ArgumentError("Invalid root"))
    mode = label in ("weather","both") ? "stochastic" : "mean"
    for k in h
        r = nodes[k]
        r.weather_mode == mode && r.probability > 0 && r.scale > 0 || throw(ArgumentError("Invalid node $k"))
        if k != "Y1"
            r.parent == "Y1" && r.year == 2 && isapprox(r.discount,1/1.04) ||
                throw(ArgumentError("Invalid second-year node $k"))
        end
    end
    isapprox(sum(nodes[k].probability for k in h[2:end]),1;atol=1e-10) ||
        throw(ArgumentError("Second-year probabilities must sum to one"))
    sensitive = [r["g"] for r in records("weather_assets",directory)]
    length(unique(sensitive)) == length(sensitive) && issubset(sensitive,base.g) ||
        throw(ArgumentError("Invalid weather-sensitive asset IDs"))
    sc = unique([k[1] for k in base.states]); n = unique([k[2] for k in base.states])
    Set(base.states) == Set((p,t) for p in sc for t in n) ||
        throw(ArgumentError("Incomplete scenario/interval product"))
    probabilities = Dict{String,Float64}()
    physical = Dict{String,Float64}()
    for row in records("states",predecessor)
        p,t = row["sc"],row["n"]
        prob = number(row["pScenarioProbability"])
        weight = number(row["pDuration"])*number(row["base_weight"])
        get!(probabilities,p,prob) == prob && isapprox(get!(physical,t,weight),weight) ||
            throw(ArgumentError("Mismatched conditional hours/probability"))
    end
    mean_demand = Dict(t=>sum(probabilities[p]*base.demand[(p,t)] for p in sc) for t in n)
    mean_av = Dict((t,g)=>sum(probabilities[p]*base.availability[((p,t),g)] for p in sc) for t in n for g in base.g)
    states = State[]
    demand = Dict{State,Float64}()
    availability = Dict{Tuple{State,String},Float64}()
    hours = Dict{State,Float64}()
    for i in h
        r = nodes[i]
        weather = mode == "stochastic" ? sc : ["mean"]
        for p in weather, t in n
            k = (i,p,t)
            push!(states,k)
            demand[k] = r.scale*mean_demand[t]
            hours[k] = (p == "mean" ? 1.0 : probabilities[p])*physical[t]
            for g in base.g
                availability[(k,g)] = p != "mean" && g in sensitive ? base.availability[((p,t),g)] : mean_av[(t,g)]
            end
        end
    end
    for i in h
        isapprox(sum(hours[k] for k in states if k[1]==i),8736;atol=1e-6) ||
            throw(ArgumentError("Invalid conditional hours at $i"))
    end
    return Study(label,base,h,nodes,states,demand,availability,hours)
end

"""Construct the node-indexed model without binding it to a specific optimizer."""
function build_model(s::Study, optimizer)
    b = s.base
    m = Model(optimizer)
    @variable(m, vBuildGeneration[h in s.h,g in b.gn], Bin)
    @variable(m, vNewCapacity[h in s.h,g in b.gn] >= 0)
    @variable(m, vInstalledCapacity[h in s.h,g in b.g] >= 0)
    @variable(m, vOutput[k in s.states,g in b.g] >= 0)
    @variable(m, 0 <= vUnservedPower[k in s.states] <= s.demand[k])
    @constraint(m,eCandidateBuild[h in s.h,g in b.gn],
        vNewCapacity[h,g] == b.maximum_new[g]*vBuildGeneration[h,g])
    @constraint(m,eCapacityCarryOver[h in s.h,g in b.g],
        vInstalledCapacity[h,g] == (s.nodes[h].parent == "-" ? b.existing[g] : vInstalledCapacity[s.nodes[h].parent,g]) +
            (g in b.gn ? vNewCapacity[h,g] : 0))
    @constraint(m,eMaxOutput[k in s.states,g in b.g],
        vOutput[k,g] <= s.availability[(k,g)]*vInstalledCapacity[k[1],g])
    @constraint(m,eBalance[k in s.states],sum(vOutput[k,g] for g in b.g)+vUnservedPower[k] == s.demand[k])
    @objective(m,Min,
        sum(s.nodes[h].probability*s.nodes[h].discount*b.investment_cost[g]*vInstalledCapacity[h,g] for h in s.h,g in b.gn) +
        sum(s.nodes[k[1]].probability*s.nodes[k[1]].discount*s.hours[k]*(
            sum(b.variable_cost[g]*vOutput[k,g] for g in b.g)+b.penalty*vUnservedPower[k]) for k in s.states))
    return m
end

"""Require a proven optimal solution before accessing its values."""
function solve!(m::Model)
    optimize!(m)
    assert_is_solved_and_feasible(m)
    termination_status(m) == JuMP.MOI.OPTIMAL && has_values(m) ||
        error("Multi-year solve did not reach optimum: $(termination_status(m))")
    return m
end

"""Solve and report all four cases; one unreported warm-up separates first compilation."""
function run(directory)
    mkpath(directory)
    optimizer = optimizer_with_attributes(HiGHS.Optimizer,"threads"=>1,"time_limit"=>120.0,
        "random_seed"=>0,"mip_rel_gap"=>0.0,"output_flag"=>false)
    solve!(build_model(load_study("det"),optimizer))
    open(joinpath(directory,"results.csv"),"w") do results
        open(joinpath(directory,"builds.csv"),"w") do builds
            open(joinpath(directory,"dispatch.csv"),"w") do dispatch
                println(results,"case_id,status,objective,variables,constraints,binaries,build_s,solve_s")
                println(builds,"case_id,node,g,fraction,new_mw,installed_mw")
                println(dispatch,join(vcat(["case_id","node","sc","n","unserved_mw"],load_study("det").base.g),','))
                for label in CASES
                    s = load_study(label)
                    start = time_ns(); m = build_model(s,optimizer); built = time_ns()
                    solve!(m); solved = time_ns()
                    z,x,cap,p,ens = m[:vBuildGeneration],m[:vNewCapacity],m[:vInstalledCapacity],m[:vOutput],m[:vUnservedPower]
                    println(results,join((label,"optimal",objective_value(m),num_variables(m),
                        num_constraints(m;count_variable_in_set_constraints=false),length(s.h)*length(s.base.gn),
                        (built-start)/1e9,(solved-built)/1e9),','))
                    for h in s.h,g in s.base.gn
                        println(builds,join((label,h,g,value(z[h,g]),value(x[h,g]),value(cap[h,g])),','))
                    end
                    for k in s.states
                        println(dispatch,join((label,k...,value(ens[k]),(value(p[k,g]) for g in s.base.g)...),','))
                    end
                    println("$label: EUR $(objective_value(m))")
                end
            end
        end
    end
    return nothing
end

end # module

if abspath(PROGRAM_FILE) == @__FILE__
    length(ARGS) == 1 || error("Usage: julia --project=. examples/julia/multi_year_investment.jl OUTPUT")
    MultiYearInvestment.run(ARGS[1])
end
