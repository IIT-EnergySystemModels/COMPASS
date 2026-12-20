"""Continuous hydrothermal scheduling on the 16G-HYD tree in JuMP."""
module Hydrothermal

using JuMP
import HiGHS
include("validation_tables.jl")
using .ValidationTables: empty_bundle, add_row!, write_bundle, digest

const ROOT = joinpath(@__DIR__, "..", "data", "compass_16g")
const CANONICAL = joinpath(ROOT, "canonical")
const VARIANT = joinpath(ROOT, "variants", "16G-HYD")
const VALIDATION = joinpath(@__DIR__, "..", "validation")
const CASES = ["cyclic", "free_hydro", "extra_initial", "tree", "perfect_info", "physical_cyclic"]
const Node = Tuple{String,String}
const AssetNode = Tuple{Node,String}
const VARIABLES = (
    ("vOutput","MW","g"), ("vCharge","MW","e"), ("vStorage","MWh","e"),
    ("vSpillage","MWh","e"), ("vUnservedPower","MW",""),
    ("vReservoirVolume","hm3","r"), ("vWaterRelease","hm3","r"), ("vWaterSpillage","hm3","r"),
)
const ASSET_UNITS = (
    ("pExistingPowerCapacity","MW"), ("pVariableCost","EUR/MWh"), ("pMaxCharge","MW"),
    ("pInitialStorage","MWh"), ("pMinStorage","MWh"), ("pMaxStorage","MWh"),
    ("pChargeEfficiency","1"), ("pDischargeEfficiency","1"), ("pTerminalStorage","MWh"),
)

"""Synthetic constant-conversion physical reservoir associated with one generator."""
struct Reservoir
    r::String
    g::String
    p::Dict{String,Float64}
end

"""Validated electrical-equivalent inputs and the information-node topology."""
struct Study
    label::String
    g::Vector{String}
    e::Vector{String}
    pump::Vector{String}
    assets::Dict{String,Dict{String,Float64}}
    nodes::Vector{Node}
    previous::Dict{Node,Union{Nothing,Node}}
    weights::Dict{Node,Float64}
    sources::Dict{Node,String}
    demand::Dict{Node,Float64}
    duration::Dict{Node,Float64}
    maximum::Dict{AssetNode,Float64}
    inflow::Dict{AssetNode,Float64}
    terminal::Vector{AssetNode}
    shortage_cost::Float64
    reservoir::Union{Nothing,Reservoir}
    water_inflow::Dict{AssetNode,Float64}
end

function records(path)
    # The canonical builder emits delimiter-safe fields, never quoted commas.
    lines = readlines(path)
    fields = String.(split(first(lines), ','))
    rows = Dict{String,String}[]
    for line in lines[2:end]
        cells=String.(split(line,',';keepempty=true))
        length(cells)==length(fields) && !occursin('"',line) ||
            throw(ArgumentError("Unexpected CSV format in $path"))
        push!(rows,Dict(zip(fields,cells)))
    end
    return rows
end

function keyed(rows)
    result=Dict{Node,Dict{String,String}}()
    for r in rows
        k=(r["sc"],r["n"])
        haskey(result,k) && throw(ArgumentError("Duplicate profile key $k"))
        result[k]=r
    end
    return result
end

function number(s)
    v=parse(Float64,s)
    isfinite(v) && v>=0 || throw(DomainError(v,"Expected finite nonnegative input"))
    return v
end

"""Load the same canonical data and compact stage metadata used by Python."""
function load_study(label)
    label in CASES || throw(ArgumentError("Unknown hydro case $label"))
    policy=only(r for r in records(joinpath(VARIANT,"cases.csv")) if r["case_id"]==label)
    assets=Dict{String,Dict{String,Float64}}()
    g=String[]; e=String[]
    for r in records(joinpath(CANONICAL,"assets.csv"))
        j=r["g"]
        haskey(assets,j) && throw(ArgumentError("Duplicate asset $j"))
        push!(g,j)
        a=Dict("is_storage"=>number(r["is_storage"]),
               "pExistingPowerCapacity"=>number(r["pExistingPowerCapacity"]),
               "pVariableCost"=>number(r["pVariableCost"]))
        if a["is_storage"]==1.0
            push!(e,j)
            for f in ("pMaxCharge","pInitialStorage","pMinStorage","pMaxStorage","pDischargeEfficiency")
                a[f]=number(r[f])
            end
            a["pChargeEfficiency"]=number(isempty(r["pChargeEfficiency"]) ? "1" : r["pChargeEfficiency"])
            a["pTerminalStorage"]=a["pInitialStorage"]
            if j=="StorageHydro"
                a["pInitialStorage"]+=number(policy["extra_initial_mwh"])
            end
            0<a["pChargeEfficiency"]<=1 && 0<a["pDischargeEfficiency"]<=1 &&
                a["pMinStorage"]<=a["pInitialStorage"]<=a["pMaxStorage"] ||
                throw(ArgumentError("Invalid storage inputs for $j"))
        end
        assets[j]=a
    end
    pump=[j for j in e if assets[j]["pMaxCharge"]>0]
    reservoir=nothing
    if policy["physical_volume"]=="1"
        raw=only(records(joinpath(VARIANT,"reservoirs.csv")))
        reservoir=Reservoir(raw["r"],raw["g"],Dict(k=>number(v) for (k,v) in raw if k ∉ ("r","g")))
        p=reservoir.p
        haskey(assets,reservoir.g) && assets[reservoir.g]["pMaxCharge"]==0 && p["pHydroConversion"]>0 ||
            throw(ArgumentError("Physical reservoir requires non-pumping hydro and positive conversion"))
        p["pMinReservoirVolume"]<=p["pInitialReservoirVolume"]<=p["pMaxReservoirVolume"] ||
            throw(ArgumentError("Physical reservoir initial volume outside bounds"))
    end
    chron=records(joinpath(CANONICAL,"intervals.csv"))
    ns=[r["n"] for r in chron]
    dur=Dict(r["n"]=>number(r["pDuration"]) for r in chron)
    tables=Dict(f=>keyed(records(joinpath(CANONICAL,"$f.csv")))
                for f in ("demand","maximum_output","run_of_river","storage_inflows"))
    nodes=Node[]
    previous=Dict{Node,Union{Nothing,Node}}()
    weights=Dict{Node,Float64}(); sources=Dict{Node,String}()
    demand=Dict{Node,Float64}(); duration=Dict{Node,Float64}()
    maximum=Dict{AssetNode,Float64}(); inflow=Dict{AssetNode,Float64}()
    for stage in records(joinpath(VARIANT,"stages.csv"))
        stage["case_id"]==label || continue
        sc,source=stage["sc"],stage["source_scenario"]
        start=findfirst(==(stage["first_n"]),ns); stop=findfirst(==(stage["last_n"]),ns)
        !isnothing(start) && !isnothing(stop) && start<=stop &&
            source in ("WS003","WS021","WS029") || throw(ArgumentError("Invalid stage $stage"))
        parent=stage["parent_sc"]
        prev=start==1 ? nothing : (parent,ns[start-1])
        (start==1 ? isempty(parent) : !isempty(parent) && haskey(previous,prev)) ||
            throw(ArgumentError("Invalid stage predecessor $stage"))
        weight=number(stage["probability"])
        for n in ns[start:stop]
            i=(sc,n)
            !haskey(previous,i) && 0<weight<=1 && dur[n]>0 || throw(ArgumentError("Invalid node $i"))
            push!(nodes,i); previous[i]=prev; weights[i]=weight; sources[i]=source
            duration[i]=dur[n]
            k=(source,n)
            demand[i]=number(tables["demand"][k]["pDemand"])
            for j in g
                cap=assets[j]["pExistingPowerCapacity"]
                avail=get(tables["maximum_output"][k],j,string(cap))
                if j=="RunOfRiver"
                    avail=tables["run_of_river"][k]["inflow_power_mw"]
                end
                maximum[i,j]=min(cap,number(avail))
                if assets[j]["is_storage"]==1.0
                    inflow[i,j]=number(tables["storage_inflows"][k][j])
                end
            end
            prev=i
        end
    end
    for n in ns
        isapprox(sum(weights[i] for i in nodes if i[2]==n),1;atol=1e-12) ||
            throw(ArgumentError("Probability coverage error at $n"))
    end
    terminal=[(i,j) for i in nodes for j in e if i[2]==last(ns) &&
              !(policy["free_hydro"]=="1" && j!="Battery")]
    cost=number(only(records(joinpath(CANONICAL,"system.csv")))["pUnservedEnergyCost"])
    water_inflow=Dict{AssetNode,Float64}()
    if !isnothing(reservoir)
        for i in nodes
            water_inflow[i,reservoir.r]=pop!(inflow,(i,reservoir.g))/reservoir.p["pHydroConversion"]
        end
        filter!(j->j!=reservoir.g,e)
        filter!(t->t[2]!=reservoir.g,terminal)
    end
    return Study(label,g,e,pump,assets,nodes,previous,weights,sources,demand,duration,
                 maximum,inflow,terminal,cost,reservoir,water_inflow)
end

idx(i::Node,axis="",j="") = "sc=$(i[1])|n=$(i[2])" * (isempty(axis) ? "" : "|$axis=$j")

"""Build a linear hydrothermal dispatch model from validated node-indexed inputs."""
function build_model(s::Study; optimizer=HiGHS.Optimizer)
    m=Model(optimizer)
    N,G,E=s.nodes,s.g,s.e
    a(j,f)=s.assets[j][f]
    @variable(m,0<=vOutput[i in N,j in G]<=s.maximum[i,j])
    @variable(m,0<=vUnservedPower[i in N]<=s.demand[i])
    @variable(m,0<=vCharge[i in N,j in E]<=a(j,"pMaxCharge"))
    @variable(m,a(j,"pMinStorage")<=vStorage[i in N,j in E]<=a(j,"pMaxStorage"))
    @variable(m,0<=vSpillage[i in N,j in E]<=s.inflow[i,j])
    @constraint(m,eBalance[i in N],
        sum(vOutput[i,j] for j in G)+vUnservedPower[i]-sum(vCharge[i,j] for j in E)==s.demand[i])
    prior(i,j)=isnothing(s.previous[i]) ? a(j,"pInitialStorage") : vStorage[s.previous[i],j]
    @constraint(m,eESSInventory[i in N,j in E],
        vStorage[i,j]-prior(i,j)-s.duration[i]*a(j,"pChargeEfficiency")*vCharge[i,j]
        +s.duration[i]/a(j,"pDischargeEfficiency")*vOutput[i,j]+vSpillage[i,j]==s.inflow[i,j])
    @constraint(m,eStoragePowerShare[i in N,j in s.pump],
        vCharge[i,j]/a(j,"pMaxCharge")+vOutput[i,j]/s.maximum[i,j]<=1)
    @constraint(m,eStorageTerminal[t in s.terminal],vStorage[t[1],t[2]]==a(t[2],"pTerminalStorage"))
    if !isnothing(s.reservoir)
        rv=s.reservoir; p=rv.p; R=[rv.r]; HG=[rv.g]
        @variable(m,p["pMinReservoirVolume"]<=vReservoirVolume[i in N,r in R]<=p["pMaxReservoirVolume"])
        @variable(m,vWaterRelease[i in N,r in R]>=0)
        @variable(m,0<=vWaterSpillage[i in N,r in R]<=s.water_inflow[i,r])
        prior_water(i,r)=isnothing(s.previous[i]) ? p["pInitialReservoirVolume"] : vReservoirVolume[s.previous[i],r]
        @constraint(m,eWaterBalance[i in N,r in R],
            vReservoirVolume[i,r]-prior_water(i,r)+vWaterRelease[i,r]+vWaterSpillage[i,r]==s.water_inflow[i,r])
        @constraint(m,eHydroProduction[i in N,j in HG],
            s.duration[i]*vOutput[i,j]-p["pHydroConversion"]*vWaterRelease[i,rv.r]==0)
        T=[i for i in N if i[2]=="n168"]
        @constraint(m,eReservoirTerminal[i in T,r in R],vReservoirVolume[i,r]==p["pTerminalReservoirVolume"])
    end
    @expression(m,eTotalCost,sum(s.weights[i]*s.duration[i]*(
        sum(a(j,"pVariableCost")*vOutput[i,j] for j in G)+s.shortage_cost*vUnservedPower[i]) for i in N))
    @objective(m,Min,eTotalCost)
    return m
end

function add_inputs!(b,s)
    lab=s.label
    for j in s.g
        a=s.assets[j]
        for (p,unit) in ASSET_UNITS
            haskey(a,p) && (isnothing(s.reservoir) || j!=s.reservoir.g || p in ("pExistingPowerCapacity","pVariableCost")) && add_row!(b,"inputs",lab,p,"g=$j",unit,"number",a[p])
        end
        add_row!(b,"inputs",lab,"is_storage","g=$j","1","number",a["is_storage"])
    end
    add_row!(b,"inputs",lab,"pUnservedEnergyCost","-","EUR/MWh","number",s.shortage_cost)
    if !isnothing(s.reservoir)
        rv=s.reservoir
        add_row!(b,"inputs",lab,"reservoir_asset","r=$(rv.r)","1","text",rv.g)
        add_row!(b,"inputs",lab,"pHydroConversion","g=$(rv.g)","MWh/hm3","number",rv.p["pHydroConversion"])
        for p in ("pInitialReservoirVolume","pMinReservoirVolume","pMaxReservoirVolume","pTerminalReservoirVolume")
            add_row!(b,"inputs",lab,p,"r=$(rv.r)","hm3","number",rv.p[p])
        end
    end
    for i in s.nodes
        k=idx(i); prev=s.previous[i]
        for (p,unit,val) in (("pDemand","MW",s.demand[i]),("pDuration","h",s.duration[i]),
                             ("pScenarioProbability","1",s.weights[i]))
            add_row!(b,"inputs",lab,p,k,unit,"number",val)
        end
        add_row!(b,"inputs",lab,"source_scenario",k,"1","text",s.sources[i])
        add_row!(b,"inputs",lab,"predecessor",k,"1","text",isnothing(prev) ? "initial" : join(prev,":"))
        for j in s.g
            add_row!(b,"inputs",lab,"pMaxOutput",idx(i,"g",j),"MW","number",s.maximum[i,j])
        end
        for j in s.e
            add_row!(b,"inputs",lab,"pEnergyInflow",idx(i,"e",j),"MWh","number",s.inflow[i,j])
        end
        if !isnothing(s.reservoir)
            r=s.reservoir.r
            add_row!(b,"inputs",lab,"pWaterInflow",idx(i,"r",r),"hm3","number",s.water_inflow[i,r])
        end
    end
    for (i,j) in s.terminal
        add_row!(b,"inputs",lab,"terminal_active",idx(i,"e",j),"1","number",1)
    end
    return nothing
end

affine(f::VariableRef) = (0.0,[(1.0,f)])
affine(f::AffExpr) = (JuMP.constant(f),collect(JuMP.linear_terms(f)))
bounds(s::JuMP.MOI.EqualTo)=(s.value,s.value)
bounds(s::JuMP.MOI.LessThan)=(nothing,s.upper)

"""Export actual JuMP model coefficients and return references for solution extraction."""
function snapshot!(b,s,m)
    lab=s.label
    add_inputs!(b,s)
    vkeys=Dict{VariableRef,Tuple{String,String,String}}()
    rows=Vector{Tuple{String,String,String,ConstraintRef}}()
    for (family,unit,axis) in VARIABLES
        haskey(JuMP.object_dictionary(m),Symbol(family)) || continue
        vars=m[Symbol(family)]
        for i in s.nodes
            if isempty(axis)
                vkeys[vars[i]]=(family,idx(i),unit)
            else
                for j in (axis=="g" ? s.g : axis=="e" ? s.e : [s.reservoir.r])
                    vkeys[vars[i,j]]=(family,idx(i,axis,j),unit)
                end
            end
        end
    end
    Set(keys(vkeys))==Set(all_variables(m)) || error("Incomplete variable registry")
    for (v,(family,k,unit)) in vkeys
        !is_binary(v) && !is_integer(v) || error("Expected continuous hydro variable")
        add_row!(b,"variables",lab,family,k,unit,"continuous",
                 has_lower_bound(v) ? lower_bound(v) : nothing,
                 has_upper_bound(v) ? upper_bound(v) : nothing)
    end
    for i in s.nodes
        push!(rows,("eBalance",idx(i),"MW",m[:eBalance][i]))
        for j in s.e
            push!(rows,("eESSInventory",idx(i,"e",j),"MWh",m[:eESSInventory][i,j]))
        end
        for j in s.pump
            push!(rows,("eStoragePowerShare",idx(i,"e",j),"1",m[:eStoragePowerShare][i,j]))
        end
        if !isnothing(s.reservoir)
            r,g=s.reservoir.r,s.reservoir.g
            push!(rows,("eWaterBalance",idx(i,"r",r),"hm3",m[:eWaterBalance][i,r]))
            push!(rows,("eHydroProduction",idx(i,"g",g),"MWh",m[:eHydroProduction][i,g]))
            if i[2]=="n168"
                push!(rows,("eReservoirTerminal",idx(i,"r",r),"hm3",m[:eReservoirTerminal][i,r]))
            end
        end
    end
    for t in s.terminal
        push!(rows,("eStorageTerminal",idx(t[1],"e",t[2]),"MWh",m[:eStorageTerminal][t]))
    end
    Set(r[4] for r in rows)==Set(all_constraints(m;include_variable_in_set_constraints=false)) ||
        error("Incomplete constraint registry")
    function terms!(family,k,f)
        offset,terms=affine(f)
        for (coef,v) in terms
            coef==0 && continue
            vf,vi,_=vkeys[v]
            add_row!(b,"terms",lab,family,k,vf,vi,coef)
        end
        return offset
    end
    for (family,k,unit,r) in rows
        obj=constraint_object(r); offset=terms!(family,k,obj.func); lo,hi=bounds(obj.set)
        add_row!(b,"rows",lab,family,k,unit,"constraint",isnothing(lo) ? nothing : lo-offset,
                 isnothing(hi) ? nothing : hi-offset,0)
    end
    offset=terms!("eTotalCost","-",objective_function(m))
    add_row!(b,"rows",lab,"eTotalCost","-","EUR","min",nothing,nothing,offset)
    return vkeys,rows
end

"""Solve a model and require optimal, feasible primal results."""
function solve!(m)
    set_silent(m)
    set_optimizer_attribute(m,"threads",1)
    set_optimizer_attribute(m,"random_seed",0)
    set_time_limit_sec(m,120.0)
    optimize!(m)
    termination_status(m)==JuMP.MOI.OPTIMAL && primal_status(m)==JuMP.MOI.FEASIBLE_POINT &&
        has_values(m) || error("Hydrothermal solver: $(termination_status(m)), $(primal_status(m))")
    return objective_value(m)
end

"""Run all six common cases and export model snapshots and decision values."""
function run(directory)
    b=empty_bundle()
    for path in readlines(joinpath(VALIDATION,"hyd_provenance.txt"))
        add_row!(b,"provenance",path,digest(joinpath(dirname(VALIDATION),path)))
    end
    for lab in CASES
        tick=time(); s=load_study(lab); m=build_model(s); vkeys,rows=snapshot!(b,s,m)
        build=time()-tick; tick=time(); objective=solve!(m); elapsed=time()-tick
        add_row!(b,"results",lab,"optimal",objective)
        add_row!(b,"metrics",lab,"cost","expected_cost","-","EUR",objective)
        if lab=="cyclic"
            dual_status(m)==JuMP.MOI.FEASIBLE_POINT || error("Missing LP dual solution")
            marginal=dual(m[:eESSInventory][("WS029","n001"),"StorageHydro"])
            add_row!(b,"metrics",lab,"invariant","initial_inventory_marginal_cost","-","EUR/MWh",marginal)
        end
        if lab=="physical_cyclic"
            dual_status(m)==JuMP.MOI.FEASIBLE_POINT || error("Missing LP dual solution")
            marginal=dual(m[:eWaterBalance][("WS029","n001"),"StorageHydroReservoir"])
            add_row!(b,"metrics",lab,"invariant","initial_reservoir_marginal_cost","-","EUR/hm3",marginal)
        end
        for (v,(family,k,unit)) in vkeys
            add_row!(b,"values",lab,family,k,unit,value(v))
        end
        for (family,k,unit,r) in rows
            obj=constraint_object(r); lo,hi=bounds(obj.set); z=value(obj.func)
            violation=max(0.0,isnothing(lo) ? 0.0 : lo-z,isnothing(hi) ? 0.0 : z-hi)
            add_row!(b,"residuals",lab,family,k,unit,violation)
        end
        println("Julia HYD $lab: optimal; EUR $objective; build+snapshot $(round(build;digits=3))s; solve $(round(elapsed;digits=3))s")
    end
    write_bundle(b,directory)
    return nothing
end

end # module

if abspath(PROGRAM_FILE)==abspath(@__FILE__)
    length(ARGS)==1 || error("Usage: julia --project=. examples/julia/hydrothermal.jl OUTPUT_DIR")
    Hydrothermal.run(ARGS[1])
end
