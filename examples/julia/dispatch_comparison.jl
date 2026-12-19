"""Export actual JuMP model coefficients and solution for the 16G-ED suite."""
module DispatchComparison

using JuMP
include("dispatch_model.jl")
using .DispatchModel: DispatchCase, load_case, build_model
include("validation_tables.jl")
using .ValidationTables: empty_bundle, add_row!, write_bundle, digest, index_key

const VALIDATION = joinpath(@__DIR__, "..", "validation")

# Both scalar variable functions and affine expressions are valid linear rows.
function affine(func::JuMP.VariableRef)
    return 0.0, [(1.0, func)]
end
function affine(func::JuMP.AffExpr)
    return JuMP.constant(func), collect(JuMP.linear_terms(func))
end

function row_bounds(set::JuMP.MOI.LessThan)
    return nothing, set.upper
end
function row_bounds(set::JuMP.MOI.GreaterThan)
    return set.lower, nothing
end
function row_bounds(set::JuMP.MOI.EqualTo)
    return set.value, set.value
end
function row_bounds(set::JuMP.MOI.Interval)
    return set.lower, set.upper
end

function add_terms!(bundle, label, name, key, func, variables)
    offset, terms = affine(func)
    for (coefficient, var) in terms
        if coefficient != 0
            add_row!(bundle, "terms", label, name, key, "vOutput", variables[var], coefficient)
        end
    end
    return offset
end

function add_constraint!(bundle, label, name, key, row, variables)
    object = constraint_object(row)
    offset = add_terms!(bundle, label, name, key, object.func, variables)
    lower, upper = row_bounds(object.set)
    # Normalize constants into the bounds.
    lower = isnothing(lower) ? nothing : lower - offset
    upper = isnothing(upper) ? nothing : upper - offset
    add_row!(bundle, "rows", label, name, key, "MW", "constraint", lower, upper, 0)
    return nothing
end

"""Read the actual model's variable domains, normalized constraints and objective."""
function snapshot!(bundle, label, case::DispatchCase, model::JuMP.Model)
    n = index_key(n = case.n)
    add_row!(bundle, "inputs", label, "sc", "-", "1", "text", case.sc)
    add_row!(bundle, "inputs", label, "n", "-", "1", "text", case.n)
    add_row!(bundle, "inputs", label, "pDemand", n, "MW", "number", case.demand)
    add_row!(bundle, "inputs", label, "pDuration", n, "h", "number", case.duration)
    variables = Dict{JuMP.VariableRef,String}()
    for asset in case.generators
        g = index_key(g = asset.name)
        ng = index_key(n = case.n, g = asset.name)
        add_row!(bundle, "inputs", label, "pMaxOutput", g, "MW", "number", asset.capacity)
        add_row!(bundle, "inputs", label, "pVariableCost", g, "EUR/MWh", "number", asset.marginal_cost)
        add_row!(bundle, "inputs", label, "technology", g, "1",
            isempty(asset.technology) ? "missing" : "text", asset.technology)
        var = model[:vOutput][case.n, asset.name]
        is_fixed(var) && error("Unexpected fixed variable")
        variables[var] = ng
        domain = is_binary(var) ? "binary" : is_integer(var) ? "integer" : "continuous"
        lower = has_lower_bound(var) ? lower_bound(var) : nothing
        upper = has_upper_bound(var) ? upper_bound(var) : nothing
        add_row!(bundle, "variables", label, "vOutput", ng, "MW", domain, lower, upper)
    end
    Set(keys(variables)) == Set(all_variables(model)) || error("Unexpected variable")
    named_rows = Tuple{String,String,JuMP.ConstraintRef}[]
    push!(named_rows, ("eBalance", n, model[:eBalance][case.n]))
    for asset in case.generators
        ng = index_key(n = case.n, g = asset.name)
        push!(named_rows, ("eMaxOutput", ng, model[:eMaxOutput][case.n, asset.name]))
    end
    actual = all_constraints(model; include_variable_in_set_constraints = false)
    Set(row[3] for row in named_rows) == Set(actual) || error("Unexpected constraint")
    for (name, key, row) in named_rows
        add_constraint!(bundle, label, name, key, row, variables)
    end
    objective = objective_function(model)
    offset = add_terms!(bundle, label, "eTotalCost", "-", objective, variables)
    sense = objective_sense(model) == JuMP.MOI.MIN_SENSE ? "min" :
        objective_sense(model) == JuMP.MOI.MAX_SENSE ? "max" : error("Expected an objective")
    add_row!(bundle, "rows", label, "eTotalCost", "-", "EUR", sense, nothing, nothing, offset)
    return named_rows
end

"""Export all eight cases, solving exactly the model that was snapshotted."""
function export_bundle(directory::AbstractString)
    bundle = empty_bundle()
    root = dirname(dirname(DispatchModel.DATA))
    for path in readlines(joinpath(VALIDATION, "ed_provenance.txt"))
        add_row!(bundle, "provenance", path, digest(joinpath(root, path)))
    end
    for (label, case) in DispatchModel.suite(load_case())
        model = build_model(case)
        rows = snapshot!(bundle, label, case, model)
        result = DispatchModel.solve_model(case, model)
        add_row!(bundle, "results", label, result.status, result.objective_eur)
        if result.status == "optimal"
            n = index_key(n = case.n)
            for (g, output) in result.output_mw
                add_row!(bundle, "values", label, "vOutput", index_key(n = case.n, g = g), "MW", output)
            end
            for (name, key, row) in rows
                object = constraint_object(row)
                activity = value(object.func)
                lower, upper = row_bounds(object.set)
                residual = max(0.0, isnothing(lower) ? 0.0 : lower - activity,
                    isnothing(upper) ? 0.0 : activity - upper)
                add_row!(bundle, "residuals", label, name, key, "MW", residual)
            end
            variable_cost = sum(a.marginal_cost * case.duration * result.output_mw[a.name]
                for a in case.generators)
            add_row!(bundle, "metrics", label, "cost", "variable_cost", "-", "EUR", variable_cost)
            add_row!(bundle, "metrics", label, "invariant", "total_generation", n, "MW",
                sum(values(result.output_mw)))
        end
    end
    write_bundle(bundle, directory)
    println("JuMP comparison bundle written to $directory")
    return nothing
end

end # module

if abspath(PROGRAM_FILE) == abspath(@__FILE__)
    length(ARGS) == 1 || error("Usage: julia --project=. examples/julia/dispatch_comparison.jl OUTPUT_DIR")
    DispatchComparison.export_bundle(only(ARGS))
end
