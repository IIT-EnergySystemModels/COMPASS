"""Deterministic single-bus unit commitment in JuMP, using COMPASS-16G."""
module UnitCommitment

using JuMP
using HiGHS
include("validation_tables.jl")
using .ValidationTables: empty_bundle, add_row!, write_bundle, digest

const DATA = joinpath(@__DIR__, "..", "data", "compass_16g", "variants", "16G-UC")
const VALIDATION = joinpath(@__DIR__, "..", "validation")
const CASES = ["base", "no_reserve", "hand"]
const VARIABLES = Dict(
    "vOutput" => ("MW", "g"), "vOutputAboveMin" => ("MW", "t"),
    "vCommitment" => ("1", "t"), "vStartup" => ("1", "t"), "vShutdown" => ("1", "t"),
    "vCharge" => ("MW", "e"), "vStorage" => ("MWh", "e"), "vSpillage" => ("MWh", "e"),
    "vStorageMode" => ("1", "e"), "vReserveUp" => ("MW", "gu"),
    "vReserveDown" => ("MW", "gd"), "vUnservedPower" => ("MW", "-"),
)
const ROWS = Dict(
    "eBalance" => ("MW", "-"), "eMaxOutput" => ("MW", "g"),
    "eTotalOutput" => ("MW", "t"), "eMaxOutput2ndBlock" => ("MW", "t"),
    "eMinOutput2ndBlock" => ("MW", "gd"), "eUCStrShut" => ("1", "t"),
    "eStartupShutdownExclusive" => ("1", "t"), "eRampUp" => ("MW", "t"),
    "eRampDw" => ("MW", "t"), "eMinUpTime" => ("1", "t"), "eMinDownTime" => ("1", "t"),
    "eInitialCommitment" => ("1", "t"), "eOperReserveUp" => ("MW", "-"),
    "eOperReserveDw" => ("MW", "-"), "eReserveRampUp" => ("MW", "gu"),
    "eReserveRampDown" => ("MW", "gd"), "eESSInventory" => ("MWh", "e"),
    "eStorageTerminal" => ("MWh", "terminal"), "eChargeMode" => ("MW", "e"),
    "eDischargeMode" => ("MW", "e"),
)
const UNITS = Dict(
    "pExistingPowerCapacity"=>"MW", "pVariableCost"=>"EUR/MWh", "pMinOutput"=>"MW",
    "pFixedCost"=>"EUR/h", "pStartupCost"=>"EUR/event", "pShutdownCost"=>"EUR/event",
    "pRampUp"=>"MW/h", "pRampDown"=>"MW/h", "pMinUpTime"=>"h", "pMinDownTime"=>"h",
    "pInitialOutput"=>"MW", "pInitialUpTime"=>"h", "pInitialDownTime"=>"h",
    "pMaxCharge"=>"MW", "pInitialStorage"=>"MWh", "pMinStorage"=>"MWh",
    "pMaxStorage"=>"MWh", "pTerminalStorage"=>"MWh", "pDuration"=>"h", "pDemand"=>"MW",
    "pOperReserveUp"=>"MW", "pOperReserveDw"=>"MW", "pUnservedEnergyCost"=>"EUR/MWh",
    "pReserveActivationTime"=>"h", "pMaxOutput"=>"MW", "pEnergyInflow"=>"MWh",
)
const Field = Union{Nothing, Float64, String}
const Record = Dict{String, Field}
struct Case
    label::String
    g::Vector{String}
    n::Vector{String}
    assets::Dict{String, Record}
    time::Dict{String, Record}
    profile::Dict{Tuple{String,String}, Record}
end

"""Read the generated CSVs; producer emits only unquoted delimiter-safe IDs/fields."""
function read_records(path, label, ::Val{N}) where {N}
    lines = readlines(path)
    fields = String.(split(first(lines), ','))
    records = Dict{NTuple{N,String},Record}()
    order = NTuple{N,String}[]
    for line in lines[2:end]
        cells = String.(split(line, ','; keepempty=true))
        length(cells) == length(fields) || error("Malformed generated CSV: $path")
        cells[1] == label || continue
        idx = ntuple(k -> cells[k+1], N)
        haskey(records,idx) && error("Duplicate case index $idx")
        row = Record()
        for k in (N+2):length(fields)
            row[fields[k]] = isempty(cells[k]) ? nothing :
                fields[k] == "technology" ? cells[k] : parse(Float64,cells[k])
        end
        records[idx] = row
        push!(order, idx)
    end
    return order, records
end

function load_case(label::String)
    ga, aa = read_records(joinpath(DATA,"assets.csv"),label,Val(1))
    nt, tt = read_records(joinpath(DATA,"intervals.csv"),label,Val(1))
    _, profile = read_records(joinpath(DATA,"availability.csv"),label,Val(2))
    g, n = first.(ga), first.(nt)
    isempty(g) && error("Missing assets")
    isempty(n) && error("Missing intervals")
    Set(keys(profile)) == Set((i,j) for i in n for j in g) || error("Incomplete profiles")
    return Case(label,g,n,Dict(first(k)=>v for (k,v) in aa),
                Dict(first(k)=>v for (k,v) in tt),profile)
end

function build_model(c::Case; terminal_interval=last(c.n), optimizer=HiGHS.Optimizer)
    m = Model(optimizer)
    set_silent(m)
    set_optimizer_attribute(m,"threads",1)
    set_optimizer_attribute(m,"random_seed",0)
    set_time_limit_sec(m,60.0)
    set_optimizer_attribute(m,"mip_rel_gap",0.0)
    set_optimizer_attribute(m,"mip_abs_gap",1e-5)
    n,g = c.n,c.g
    a(j,field) = c.assets[j][field]::Float64
    h(i,field) = c.time[i][field]::Float64
    q(i,j,field) = c.profile[i,j][field]::Float64
    t = [j for j in g if a(j,"is_thermal")==1]
    e = [j for j in g if a(j,"is_storage")==1]
    gu = [j for j in g if a(j,"reserve_eligible")==1]
    pump = [j for j in e if a(j,"pMaxCharge")>0]
    ru = [j for j in t if !isnothing(c.assets[j]["pRampUp"])]
    rd = [j for j in t if !isnothing(c.assets[j]["pRampDown"])]
    up = [j for j in t if a(j,"pMinUpTime")>0]
    dw = [j for j in t if a(j,"pMinDownTime")>0]
    prev = Dict(n[k]=>n[k-1] for k in 2:length(n))
    start = Dict{String,Float64}()
    elapsed = 0.0
    for i in n
        start[i] = elapsed
        elapsed += h(i,"pDuration")
    end
    previous(var,i,j,initial) = haskey(prev,i) ? var[prev[i],j] : a(j,initial)
    remaining(j) = a(j,"pInitialCommitment")==1 ?
        a(j,"pMinUpTime")-a(j,"pInitialUpTime") :
        a(j,"pMinDownTime")-a(j,"pInitialDownTime")

    @variable(m, vOutput[n,g] >= 0)
    @variable(m, vOutputAboveMin[n,t] >= 0)
    @variable(m, vCommitment[n,t], Bin)
    @variable(m, vStartup[n,t], Bin)
    @variable(m, vShutdown[n,t], Bin)
    @variable(m, vReserveUp[n,gu] >= 0)
    @variable(m, vReserveDown[n,gu] >= 0)
    @variable(m, 0 <= vUnservedPower[i in n] <= h(i,"pDemand"))
    @variable(m, 0 <= vCharge[i in n,j in e] <= a(j,"pMaxCharge"))
    @variable(m, a(j,"pMinStorage") <= vStorage[i in n,j in e] <= a(j,"pMaxStorage"))
    @variable(m, 0 <= vSpillage[i in n,j in e] <= q(i,j,"pEnergyInflow"))
    @variable(m, vStorageMode[n,pump], Bin)

    @objective(m, Min, sum(
        h(i,"pDuration") * (sum(a(j,"pVariableCost")*vOutput[i,j] for j in g)
            + sum(a(j,"pFixedCost")*vCommitment[i,j] for j in t)
            + h(i,"pUnservedEnergyCost")*vUnservedPower[i])
        + sum(a(j,"pStartupCost")*vStartup[i,j]+a(j,"pShutdownCost")*vShutdown[i,j]
            for j in t) for i in n))
    @constraint(m, eBalance[i in n], sum(vOutput[i,j] for j in g)
        - sum(vCharge[i,j] for j in e) + vUnservedPower[i] == h(i,"pDemand"))
    @constraint(m, eMaxOutput[i in n,j in setdiff(g,t)], vOutput[i,j] <= q(i,j,"pMaxOutput"))
    @constraint(m, eTotalOutput[i in n,j in t],
        vOutput[i,j] == a(j,"pMinOutput")*vCommitment[i,j]+vOutputAboveMin[i,j])
    @constraint(m, eMaxOutput2ndBlock[i in n,j in t],
        vOutputAboveMin[i,j]+(j in gu ? vReserveUp[i,j] : 0)
        <= (q(i,j,"pMaxOutput")-a(j,"pMinOutput"))*vCommitment[i,j])
    @constraint(m, eMinOutput2ndBlock[i in n,j in gu], vReserveDown[i,j]<=vOutputAboveMin[i,j])
    @constraint(m, eUCStrShut[i in n,j in t],
        vCommitment[i,j]-previous(vCommitment,i,j,"pInitialCommitment") == vStartup[i,j]-vShutdown[i,j])
    @constraint(m, eStartupShutdownExclusive[i in n,j in t], vStartup[i,j]+vShutdown[i,j]<=1)
    @constraint(m, eRampUp[i in n,j in ru],
        vOutput[i,j]-previous(vOutput,i,j,"pInitialOutput") <=
        h(i,"pDuration")*a(j,"pRampUp")*previous(vCommitment,i,j,"pInitialCommitment")
        + a(j,"pExistingPowerCapacity")*vStartup[i,j])
    @constraint(m, eRampDw[i in n,j in rd],
        previous(vOutput,i,j,"pInitialOutput")-vOutput[i,j] <=
        h(i,"pDuration")*a(j,"pRampDown")*vCommitment[i,j]
        + a(j,"pExistingPowerCapacity")*vShutdown[i,j])
    @constraint(m, eMinUpTime[i in n,j in up],
        sum(vStartup[k,j] for k in n if 0<=start[i]-start[k]<a(j,"pMinUpTime"))<=vCommitment[i,j])
    @constraint(m, eMinDownTime[i in n,j in dw],
        sum(vShutdown[k,j] for k in n if 0<=start[i]-start[k]<a(j,"pMinDownTime"))<=1-vCommitment[i,j])
    @constraint(m, eInitialCommitment[i in n,j in t; start[i]<remaining(j)],
        vCommitment[i,j]==a(j,"pInitialCommitment"))
    @constraint(m, eOperReserveUp[i in n], sum(vReserveUp[i,j] for j in gu)>=h(i,"pOperReserveUp"))
    @constraint(m, eOperReserveDw[i in n], sum(vReserveDown[i,j] for j in gu)>=h(i,"pOperReserveDw"))
    @constraint(m, eReserveRampUp[i in n,j in gu],
        vReserveUp[i,j]<=h(i,"pReserveActivationTime")*a(j,"pRampUp")*vCommitment[i,j])
    @constraint(m, eReserveRampDown[i in n,j in gu],
        vReserveDown[i,j]<=h(i,"pReserveActivationTime")*a(j,"pRampDown")*vCommitment[i,j])
    @constraint(m, eESSInventory[i in n,j in e],
        vStorage[i,j]==previous(vStorage,i,j,"pInitialStorage")+q(i,j,"pEnergyInflow")
        + h(i,"pDuration")*(a(j,"pChargeEfficiency")*vCharge[i,j]-vOutput[i,j]/a(j,"pDischargeEfficiency"))
        - vSpillage[i,j])
    if !isnothing(terminal_interval)
        terminal_interval in n || throw(ArgumentError("Terminal interval outside the model"))
        @constraint(m, eStorageTerminal[j in e], vStorage[terminal_interval,j]==a(j,"pTerminalStorage"))
    end
    @constraint(m, eChargeMode[i in n,j in pump],vCharge[i,j]<=a(j,"pMaxCharge")*vStorageMode[i,j])
    @constraint(m, eDischargeMode[i in n,j in pump],
        vOutput[i,j]<=q(i,j,"pMaxOutput")*(1-vStorageMode[i,j]))
    return m
end

function business_key(full_name, families)
    matched = match(r"^([^\[]+)\[([^\]]+)\]$",full_name)
    isnothing(matched) && error("Unexpected named component $full_name")
    family = String(matched.captures[1])
    unit, axis = families[family]
    idx = split(matched.captures[2],',')
    k = axis=="terminal" ? "e=$(only(idx))" :
        axis=="-" ? "n=$(only(idx))" : "n=$(idx[1])|$axis=$(idx[2])"
    return family,k,unit
end

function affine(f::JuMP.VariableRef)
    return 0.0, [(1.0,f)]
end
function affine(f::JuMP.AffExpr)
    return JuMP.constant(f), collect(JuMP.linear_terms(f))
end
row_bounds(s::JuMP.MOI.LessThan) = (nothing,s.upper)
row_bounds(s::JuMP.MOI.GreaterThan) = (s.lower,nothing)
row_bounds(s::JuMP.MOI.EqualTo) = (s.value,s.value)
row_bounds(s::JuMP.MOI.Interval) = (s.lower,s.upper)

function add_inputs!(bundle,c)
    for (records,axis) in ((c.assets,"g"),(c.time,"n"),(c.profile,"profile"))
        for (idx,record) in records
            k = axis=="profile" ? "n=$(idx[1])|g=$(idx[2])" : "$axis=$idx"
            for (field,value) in record
                kind = isnothing(value) ? "missing" : value isa String ? "text" : "number"
                add_row!(bundle,"inputs",c.label,field,k,get(UNITS,field,"1"),kind,value)
            end
        end
    end
end

"""Export actual JuMP coefficients and bounds, not a second implementation of equations."""
function snapshot!(bundle,c,m)
    label = c.label
    add_inputs!(bundle,c)
    variables = Dict{VariableRef,Tuple{String,String,String}}()
    for var in all_variables(m)
        family,k,unit = business_key(name(var),VARIABLES)
        variables[var]=(family,k,unit)
        domain = is_binary(var) ? "binary" : "continuous"
        lo = is_binary(var) ? 0 : has_lower_bound(var) ? lower_bound(var) : nothing
        hi = is_binary(var) ? 1 : has_upper_bound(var) ? upper_bound(var) : nothing
        add_row!(bundle,"variables",label,family,k,unit,domain,lo,hi)
    end
    function add_terms(family,k,func)
        offset,terms=affine(func)
        for (coef,var) in terms
            coef==0 && continue
            vf,vk,_=variables[var]
            add_row!(bundle,"terms",label,family,k,vf,vk,coef)
        end
        return offset
    end
    constraints = Tuple{String,String,String,ConstraintRef}[]
    for row in all_constraints(m;include_variable_in_set_constraints=false)
        family,k,unit = business_key(name(row),ROWS)
        obj=constraint_object(row)
        offset=add_terms(family,k,obj.func)
        lo,hi=row_bounds(obj.set)
        add_row!(bundle,"rows",label,family,k,unit,"constraint",
            isnothing(lo) ? nothing : lo-offset,isnothing(hi) ? nothing : hi-offset,0)
        push!(constraints,(family,k,unit,row))
    end
    offset=add_terms("eTotalCost","-",objective_function(m))
    objective_sense(m)==JuMP.MOI.MIN_SENSE || error("Expected minimization")
    add_row!(bundle,"rows",label,"eTotalCost","-","EUR","min",nothing,nothing,offset)
    return variables,constraints
end

function cost_components(c,m)
    n,g=c.n,c.g
    t=[j for j in g if c.assets[j]["is_thermal"]==1]
    a(j,field)=c.assets[j][field]::Float64
    h(i,field)=c.time[i][field]::Float64
    return Dict(
        "variable_cost"=>sum(h(i,"pDuration")*a(j,"pVariableCost")*value(m[:vOutput][i,j]) for i in n for j in g),
        "no_load_cost"=>sum(h(i,"pDuration")*a(j,"pFixedCost")*value(m[:vCommitment][i,j]) for i in n for j in t),
        "startup_cost"=>sum(a(j,"pStartupCost")*value(m[:vStartup][i,j]) for i in n for j in t),
        "shutdown_cost"=>sum(a(j,"pShutdownCost")*value(m[:vShutdown][i,j]) for i in n for j in t),
        "unserved_cost"=>sum(h(i,"pDuration")*h(i,"pUnservedEnergyCost")*value(m[:vUnservedPower][i]) for i in n),
    )
end

function run(output,cases=CASES)
    bundle=empty_bundle()
    root=dirname(VALIDATION)
    for path in readlines(joinpath(VALIDATION,"uc_provenance.txt"))
        add_row!(bundle,"provenance",path,digest(joinpath(root,path)))
    end
    for label in cases
        c=load_case(label)
        started=time()
        model=build_model(c)
        vars,rows=snapshot!(bundle,c,model)
        optimize!(model)
        termination_status(model)==JuMP.MOI.OPTIMAL && primal_status(model)==JuMP.MOI.FEASIBLE_POINT ||
            error("$label: $(termination_status(model))")
        objective=objective_value(model)
        add_row!(bundle,"results",label,"optimal",objective)
        for (var,(family,k,unit)) in vars
            add_row!(bundle,"values",label,family,k,unit,value(var))
        end
        for (family,k,unit,row) in rows
            obj=constraint_object(row)
            lo,hi=row_bounds(obj.set)
            z=value(obj.func)
            residual=max(0.0,isnothing(lo) ? 0.0 : lo-z,isnothing(hi) ? 0.0 : z-hi)
            add_row!(bundle,"residuals",label,family,k,unit,residual)
        end
        for (name,val) in cost_components(c,model)
            add_row!(bundle,"metrics",label,"cost",name,"-","EUR",val)
        end
        println("Julia UC $label: optimal; EUR $objective; $(round(time()-started;digits=3)) s")
    end
    write_bundle(bundle,output)
    return nothing
end

end # module

if abspath(PROGRAM_FILE)==abspath(@__FILE__)
    length(ARGS) in (1,2) || error("Usage: julia --project=. examples/julia/unit_commitment.jl OUTPUT_DIR [--base-only]")
    UnitCommitment.run(ARGS[1],length(ARGS)==2 && ARGS[2]=="--base-only" ? ["base"] : UnitCommitment.CASES)
end
