module DispatchModel

using JuMP
import HiGHS
using DelimitedFiles

export Generator, DispatchCase, DispatchResult, load_case, build_model, solve_dispatch,
    merit_order_dispatch, total_cost

const DATA = joinpath(@__DIR__, "..", "data", "compass_16g", "variants", "16G-ED")

"""Generator with a constant marginal cost (EUR/MWh) and available capacity (MW)."""
struct Generator
    name::String
    marginal_cost::Float64
    capacity::Float64
    technology::String

    function Generator(name::AbstractString, marginal_cost::Real, capacity::Real, technology::AbstractString = "")
        !isempty(name) && isfinite(marginal_cost) || throw(ArgumentError("invalid generator name or marginal cost"))
        isfinite(capacity) && capacity >= 0 || throw(ArgumentError("capacity must be finite and non-negative"))
        return new(String(name), Float64(marginal_cost), Float64(capacity), String(technology))
    end
end

"""Data for one scenario and one physical operating interval."""
struct DispatchCase
    sc::String
    n::String
    demand::Float64
    duration::Float64
    generators::Vector{Generator}

    function DispatchCase(sc, n, demand, duration, generators)
        !isempty(sc) && !isempty(n) || throw(ArgumentError("scenario and interval IDs must be non-empty"))
        isfinite(demand) && demand >= 0 || throw(ArgumentError("invalid demand"))
        isfinite(duration) && duration > 0 || throw(ArgumentError("invalid duration"))
        names = [g.name for g in generators]
        !isempty(names) && allunique(names) || throw(ArgumentError("generator IDs must be non-empty and unique"))
        return new(String(sc), String(n), Float64(demand), Float64(duration), collect(generators))
    end
end

"""Normalised solve status, objective (EUR), and output (MW) by generator ID."""
struct DispatchResult
    status::String
    objective_eur::Union{Nothing,Float64}
    output_mw::Dict{String,Float64}
end

function read_rows(path, header)
    data, actual_header = readdlm(path, ',', String; header = true, quotes = true)
    vec(actual_header) == header || throw(ArgumentError("unexpected header in $path"))
    size(data, 2) == length(header) && all(!isempty, data) ||
        throw(ArgumentError("missing or surplus fields in $path"))
    return eachrow(data)
end

"""Load the materialised 16G-ED inputs shared with Python."""
function load_case(directory::AbstractString = DATA)
    assets = read_rows(joinpath(directory, "generators.csv"),
        ["g", "technology", "pMaxOutput", "pVariableCost"])
    demand = read_rows(joinpath(directory, "demand.csv"), ["sc", "n", "pDemand", "pDuration"])
    length(demand) == 1 || throw(ArgumentError("economic dispatch requires one demand row"))
    row = only(demand)
    generators = [
        Generator(a[1], parse(Float64, a[4]), parse(Float64, a[3]), a[2]) for a in assets
    ]
    return DispatchCase(row[1], row[2], parse(Float64, row[3]), parse(Float64, row[4]), generators)
end

"""Construct the LP using the common COMPASS notation and an injectable optimizer."""
function build_model(case::DispatchCase; optimizer = HiGHS.Optimizer)
    n = [case.n]
    g = [asset.name for asset in case.generators]
    pDemand = Dict(case.n => case.demand)
    pDuration = Dict(case.n => case.duration)
    pMaxOutput = Dict(asset.name => asset.capacity for asset in case.generators)
    pVariableCost = Dict(asset.name => asset.marginal_cost for asset in case.generators)

    model = Model(optimizer)
    set_silent(model)
    @variable(model, vOutput[i in n, j in g] >= 0)
    @constraint(model, eMaxOutput[i in n, j in g], vOutput[i, j] <= pMaxOutput[j])
    @constraint(model, eBalance[i in n], sum(vOutput[i, j] for j in g) == pDemand[i])
    @expression(model, eTotalCost,
        sum(pDuration[i] * pVariableCost[j] * vOutput[i, j] for i in n, j in g))
    @objective(model, Min, eTotalCost)
    return model
end

"""Solve a fresh model; never read a solution when the solver reports infeasibility."""
function solve_dispatch(case::DispatchCase; optimizer = HiGHS.Optimizer)
    model = build_model(case; optimizer)
    return solve_model(case, model)
end

"""Solve a previously constructed model; validation snapshots this same instance."""
function solve_model(case::DispatchCase, model::JuMP.Model)
    optimize!(model)
    status = termination_status(model)
    if status == JuMP.MOI.INFEASIBLE
        return DispatchResult("infeasible", nothing, Dict{String,Float64}())
    end
    if status != JuMP.MOI.OPTIMAL || primal_status(model) != JuMP.MOI.FEASIBLE_POINT
        error("Unexpected termination: $status, primal status: $(primal_status(model))")
    end
    vOutput = model[:vOutput]
    return DispatchResult("optimal", objective_value(model),
        Dict(a.name => value(vOutput[case.n, a.name]) for a in case.generators))
end

"""Compatibility wrapper for the former one-hour, three-generator example."""
function merit_order_dispatch(demand::Real, generators)
    items = collect(generators)
    isempty(items) && demand == 0 && return Pair{String, Float64}[]
    result = solve_dispatch(DispatchCase("legacy", "n001", demand, 1.0, items))
    result.status == "infeasible" && throw(ArgumentError("demand exceeds available capacity"))
    return [g.name => result.output_mw[g.name] for g in items if result.output_mw[g.name] > 1e-7]
end

"""Compatibility helper for a one-hour interval only (EUR)."""
function total_cost(dispatch, generators)
    costs = Dict(g.name => g.marginal_cost for g in generators)
    return sum(costs[item.first] * item.second for item in dispatch; init = 0.0)
end

function variant(case; demand = case.demand, duration = case.duration)
    return DispatchCase(case.sc, case.n, demand, duration, case.generators)
end

function suite(case)
    capacity = sum(g.capacity for g in case.generators)
    return [
        "base" => case,
        "half_hour" => variant(case; duration = 0.5),
        "plus_1_MW" => variant(case; demand = case.demand + 1),
        "above_capacity" => variant(case; demand = capacity + 1),
        "zero_demand" => variant(case; demand = 0),
        "full_capacity" => variant(case; demand = capacity),
        "tied_cost" => DispatchCase("test", "n001", 12, 1, [Generator("A", 5, 10), Generator("B", 5, 10)]),
        "legacy_regression" => DispatchCase("test", "n001", 80, 1, [
            Generator("wind", 0, 35), Generator("solar", 3, 25), Generator("gas", 75, 60)]),
    ]
end

function run_suite(output)
    mkpath(dirname(abspath(output)))
    open(output, "w") do file
        println(file, "case_id,sc,n,status,objective_eur,g,vOutput")
        for (label, case) in suite(load_case())
            result = solve_dispatch(case)
            println(label, ": ", result.status, ", objective EUR = ", result.objective_eur)
            if result.status == "infeasible"
                println(file, join((label, case.sc, case.n, result.status, "", "", ""), ","))
            else
                for asset in case.generators
                    println(file, join((label, case.sc, case.n, result.status, result.objective_eur,
                        asset.name, result.output_mw[asset.name]), ","))
                end
            end
        end
    end
    return nothing
end

end # module

if abspath(PROGRAM_FILE) == abspath(@__FILE__)
    using .DispatchModel
    if length(ARGS) == 2 && ARGS[1] == "--output"
        DispatchModel.run_suite(ARGS[2])
    elseif isempty(ARGS)
        println(solve_dispatch(load_case()))
    else
        error("Usage: julia --project=. examples/julia/dispatch_model.jl [--output FILE]")
    end
end
