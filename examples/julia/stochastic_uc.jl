"""Two-stage stochastic UC using copies of the Chapter 3 JuMP models."""
module StochasticUC

using JuMP
using HiGHS
include("unit_commitment.jl")
const UC = UnitCommitment
using .UnitCommitment.ValidationTables: empty_bundle, add_row!, write_bundle, digest

const DATA = joinpath(@__DIR__, "..", "data", "compass_16g", "variants", "16G-STO")
const VALIDATION = joinpath(@__DIR__, "..", "validation")
const SCENARIOS = ["WS003", "WS021", "WS029"]
const EXPECTED = "expected_inputs"
const FIRST_STAGE = ("vCommitment", "vStartup", "vShutdown")
const Policy = Dict{Tuple{String,String},Int}

"""Configuration of one deterministic or extensive-form study."""
struct Study
    label::String
    paths::Vector{String}
    weights::Dict{String,Float64}
    shared::Bool
    fixed::Bool
end

function probabilities(distribution="original")
    p=Dict{String,Float64}()
    order=String[]
    for line in readlines(joinpath(DATA,"probabilities.csv"))[2:end]
        d,sc,raw=split(line,',')
        d==distribution || continue
        haskey(p,sc) && error("Duplicate scenario $sc")
        p[sc]=parse(Float64,raw)
        push!(order,sc)
    end
    order==SCENARIOS && all(v>0 for v in values(p)) && isapprox(sum(values(p)),1;atol=1e-12) ||
        error("Invalid scenario distribution")
    return p
end

function studies()
    deterministic=[Study(sc,[sc],Dict(sc=>1.0),false,false) for sc in SCENARIOS]
    return vcat(deterministic,
        [Study("EV",[EXPECTED],Dict(EXPECTED=>1.0),false,false),
         Study("RP",SCENARIOS,probabilities(),true,false),
         Study("EEV",SCENARIOS,probabilities(),true,true)])
end

"""Load data with the existing UC reader and check complete scenario keys."""
function path_case(sc)
    ga,aa=UC.read_records(joinpath(DATA,"assets.csv"),sc,Val(1))
    nt,tt=UC.read_records(joinpath(DATA,"intervals.csv"),sc,Val(1))
    _,profile=UC.read_records(joinpath(DATA,"availability.csv"),sc,Val(2))
    g,n=first.(ga),first.(nt)
    !isempty(g) && !isempty(n) || error("Missing inputs for $sc")
    Set(keys(profile))==Set((i,j) for i in n for j in g) || error("Incomplete profiles for $sc")
    return UC.Case(sc,g,n,Dict(first(k)=>v for (k,v) in aa),
        Dict(first(k)=>v for (k,v) in tt),profile)
end

scoped(sc,idx) = idx=="-" ? "sc=$sc" : "sc=$sc|$idx"

"""Copy an affine function into the target model, using actual source VariableRefs."""
function remap(f,refs)
    constant,terms=UC.affine(f)
    expr=AffExpr(constant)
    for (coef,var) in terms
        coef==0 || add_to_expression!(expr,coef,refs[var])
    end
    return expr
end

"""Build scenario copies and link all first-stage thermal decisions.

The original JuMP model is built once per path. Public affine-model APIs
copy the original variable domains, rows and objective into the extensive
form, avoiding a second implementation of the Chapter 3 equations.
"""
function build_model(study::Study,fixed=nothing; optimizer=HiGHS.Optimizer)
    m=Model(optimizer)
    variables=Dict{Tuple{String,String,String},VariableRef}()
    constraints=Dict{Tuple{String,String,String},Tuple{String,ConstraintRef}}()
    inputs=empty_bundle()
    expected_cost=AffExpr(0.0)
    for sc in study.paths
        c=path_case(sc)
        block=UC.build_model(c)
        local_bundle=empty_bundle()
        old_variables,old_rows=UC.snapshot!(local_bundle,c,block)
        refs=Dict{VariableRef,VariableRef}()
        # Iterate over the model's variable order rather than dictionary order.
        for old in all_variables(block)
            family,index,_=old_variables[old]
            v=@variable(m,base_name="$family[$sc,$index]")
            if is_binary(old)
                set_binary(v)
            else
                has_lower_bound(old) && set_lower_bound(v,lower_bound(old))
                has_upper_bound(old) && set_upper_bound(v,upper_bound(old))
            end
            refs[old]=v
            variables[sc,family,index]=v
        end
        for (family,index,unit,row) in old_rows
            obj=constraint_object(row)
            expr=remap(obj.func,refs)
            new=add_constraint(m,ScalarConstraint(expr,obj.set),"$family[$sc,$index]")
            constraints[sc,family,index]=(unit,new)
        end
        offset,terms=UC.affine(objective_function(block))
        add_to_expression!(expected_cost,study.weights[sc]*offset)
        for (coef,var) in terms
            coef==0 || add_to_expression!(expected_cost,study.weights[sc]*coef,refs[var])
        end
        for (_,name,index,unit,kind,value) in local_bundle["inputs"]
            add_row!(inputs,"inputs",study.label,name,scoped(sc,index),unit,kind,value)
        end
        add_row!(inputs,"inputs",study.label,"pObjectiveWeight","sc=$sc","1","number",study.weights[sc])
    end
    anchor=first(study.paths)
    first_stage=sort!([(family,index) for (sc,family,index) in keys(variables)
                      if sc==anchor && family in FIRST_STAGE])
    if study.shared
        for sc in study.paths[2:end], (family,index) in first_stage
            row=@constraint(m,variables[sc,family,index]==variables[anchor,family,index])
            constraints[sc,"eNonanticipativity","$index|decision=$family"]=("1",row)
        end
    end
    if study.fixed
        fixed!==nothing && Set(keys(fixed))==Set(first_stage) || error("Incomplete EV policy")
        for (family,index) in first_stage
            row=@constraint(m,variables[anchor,family,index]==fixed[family,index])
            constraints[anchor,"eFixedPolicy","$index|decision=$family"]=("1",row)
        end
    end
    @objective(m,Min,expected_cost)
    return m,variables,constraints,inputs
end

"""Record the coefficients of the extensive form itself."""
function snapshot!(bundle,study,m,variables,constraints,inputs)
    label=study.label
    append!(bundle["inputs"],inputs["inputs"])
    by_ref=Dict(v=>(family,scoped(sc,index)) for ((sc,family,index),v) in variables)
    Set(keys(by_ref))==Set(all_variables(m)) || error("Missing extensive-form variables")
    Set(row for (_,row) in values(constraints))==
        Set(all_constraints(m;include_variable_in_set_constraints=false)) || error("Missing extensive-form rows")
    for ((sc,family,index),v) in variables
        unit=UC.VARIABLES[family][1]
        domain=is_binary(v) ? "binary" : "continuous"
        lo=is_binary(v) ? 0 : has_lower_bound(v) ? lower_bound(v) : nothing
        hi=is_binary(v) ? 1 : has_upper_bound(v) ? upper_bound(v) : nothing
        add_row!(bundle,"variables",label,family,scoped(sc,index),unit,domain,lo,hi)
    end
    function terms!(family,index,f)
        offset,terms=UC.affine(f)
        for (coef,v) in terms
            coef==0 && continue
            vf,vi=by_ref[v]
            add_row!(bundle,"terms",label,family,index,vf,vi,coef)
        end
        return offset
    end
    for ((sc,family,index),(unit,row)) in constraints
        idx=scoped(sc,index)
        obj=constraint_object(row)
        offset=terms!(family,idx,obj.func)
        lo,hi=UC.row_bounds(obj.set)
        add_row!(bundle,"rows",label,family,idx,unit,"constraint",
            isnothing(lo) ? nothing : lo-offset,isnothing(hi) ? nothing : hi-offset,0)
    end
    offset=terms!("eTotalCost","-",objective_function(m))
    add_row!(bundle,"rows",label,"eTotalCost","-","EUR","min",nothing,nothing,offset)
    return nothing
end

"""Optimize with the common tolerance and require an optimal, feasible result."""
function solve!(m)
    set_silent(m)
    set_optimizer_attribute(m,"threads",1)
    set_optimizer_attribute(m,"random_seed",0)
    set_optimizer_attribute(m,"mip_rel_gap",0.0)
    set_optimizer_attribute(m,"mip_abs_gap",1e-5)
    set_time_limit_sec(m,120.0)
    optimize!(m)
    termination_status(m)==JuMP.MOI.OPTIMAL && primal_status(m)==JuMP.MOI.FEASIBLE_POINT &&
        has_values(m) || error("Stochastic UC: $(termination_status(m)), $(primal_status(m))")
    return objective_value(m)
end

function extract_policy(study,variables)
    sc=first(study.paths)
    fixed=Policy()
    for ((path,family,index),v) in variables
        path==sc && family in FIRST_STAGE || continue
        z=value(v)
        k=round(Int,z)
        k in (0,1) && abs(k-z)<=1e-6 || error("Invalid policy value $family/$index")
        fixed[family,index]=k
    end
    return fixed
end

"""Solve and export the complete suite with model and decision values."""
function run(directory)
    bundle=empty_bundle()
    for path in readlines(joinpath(VALIDATION,"sto_provenance.txt"))
        add_row!(bundle,"provenance",path,digest(joinpath(dirname(VALIDATION),path)))
    end
    fixed=nothing
    for study in studies()
        start=time()
        m,variables,constraints,inputs=build_model(study,fixed)
        snapshot!(bundle,study,m,variables,constraints,inputs)
        build_time=time()-start
        start_solve=time()
        objective=solve!(m)
        solve_time=time()-start_solve
        label=study.label
        add_row!(bundle,"results",label,"optimal",objective)
        add_row!(bundle,"metrics",label,"cost","expected_cost","-","EUR",objective)
        for ((sc,family,index),v) in variables
            add_row!(bundle,"values",label,family,scoped(sc,index),UC.VARIABLES[family][1],value(v))
        end
        for ((sc,family,index),(unit,row)) in constraints
            obj=constraint_object(row)
            lo,hi=UC.row_bounds(obj.set)
            z=value(obj.func)
            residual=max(0.0,isnothing(lo) ? 0.0 : lo-z,isnothing(hi) ? 0.0 : z-hi)
            add_row!(bundle,"residuals",label,family,scoped(sc,index),unit,residual)
        end
        label=="EV" && (fixed=extract_policy(study,variables))
        println("Julia STO $label: optimal; EUR $objective; build+snapshot $(round(build_time;digits=3))s; solve $(round(solve_time;digits=3))s")
    end
    write_bundle(bundle,directory)
    return nothing
end

end # module

if abspath(PROGRAM_FILE)==abspath(@__FILE__)
    length(ARGS)==1 || error("Usage: julia --project=. examples/julia/stochastic_uc.jl OUTPUT_DIR")
    StochasticUC.run(ARGS[1])
end
