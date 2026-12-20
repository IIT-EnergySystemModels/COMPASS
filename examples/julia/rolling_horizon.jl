"""Full-week and rolling-horizon UC, reusing the Chapter 3 JuMP formulation."""
module RollingHorizon

using JuMP: all_variables, assert_is_solved_and_feasible, has_values, is_binary,
    num_constraints, objective_bound, objective_value, optimize!, primal_status,
    set_optimizer_attribute, set_time_limit_sec, termination_status, value, MOI
include("unit_commitment.jl")
using .UnitCommitment: Case, Record, VARIABLES, read_records, build_model

const DATA = joinpath(@__DIR__,"..","data","compass_16g","variants","16G-ADV-R")
const WEEK = 168
const WINDOW = 48
const ADVANCE = 24
const REL_GAP = 0.001
const TIME_LIMIT = 120.0
const WINDOW_HEADER = "case,window,start,end,implemented_end,target,status,objective,bound,gap,variables,rows,binaries,build_s,solve_s"

"""Global hour numbers distinguish cyclic look-ahead copies from the original week."""
struct Window
    start::Int
    stop::Int
    implemented_end::Int
end

hour_key(i) = "n"*lpad(string(i),3,'0')
ids(w::Window) = hour_key.(w.start:w.stop)
kept(w::Window) = hour_key.(w.start:w.implemented_end)
target(w::Window) = w.start <= WEEK <= w.stop ? hour_key(WEEK) : nothing

"""Create implemented slices and overlapping planning windows."""
function windows(label)
    label == "full" && return [Window(1,WEEK,WEEK)]
    label == "rolling" || throw(ArgumentError("Unknown case $label"))
    return [Window(i,i+WINDOW-1,min(i+ADVANCE-1,WEEK)) for i in 1:ADVANCE:WEEK]
end

"""Load and validate the same generated one-week data as Python."""
function load_week()
    ga,aa = read_records(joinpath(DATA,"assets.csv"),"week",Val(1))
    nt,tt = read_records(joinpath(DATA,"intervals.csv"),"week",Val(1))
    _,profile = read_records(joinpath(DATA,"availability.csv"),"week",Val(2))
    g,n = first.(ga),first.(nt)
    n == hour_key.(1:WEEK) && all(tt[(i,)]["pDuration"]==1 for i in n) ||
        throw(ArgumentError("Expected a consecutive one-hour week"))
    !isempty(g) && Set(keys(profile)) == Set((i,j) for i in n for j in g) ||
        throw(ArgumentError("Missing asset/profile coverage"))
    c = Case("week",g,n,Dict(first(k)=>v for (k,v) in aa),Dict(first(k)=>v for (k,v) in tt),profile)
    for j in thermal(c)
        r=c.assets[j]
        r["pInitialCommitment"] in (0,1) &&
            minimum(r[k]::Float64 for k in ("pMinUpTime","pMinDownTime","pInitialUpTime","pInitialDownTime"))>=0 ||
            throw(ArgumentError("Invalid initial commitment history for $j"))
    end
    for j in storage(c)
        r=c.assets[j]
        r["pMinStorage"] <= r["pInitialStorage"] <= r["pMaxStorage"] &&
            r["pTerminalStorage"] == r["pInitialStorage"] ||
            throw(ArgumentError("Invalid cyclic storage target for $j"))
    end
    return c
end

thermal(c) = [g for g in c.g if c.assets[g]["is_thermal"]==1]
storage(c) = [g for g in c.g if c.assets[g]["is_storage"]==1]

"""Return a fresh window with carried boundary states and modulo-week time-series inputs."""
function subcase(week::Case,w::Window,assets)
    n=ids(w)
    source=Dict(i=>week.n[mod1(parse(Int,i[2:end]),WEEK)] for i in n)
    return Case(week.label,week.g,n,deepcopy(assets),Dict(i=>week.time[source[i]] for i in n),
        Dict((i,g)=>week.profile[source[i],g] for i in n for g in week.g))
end

const Solution = Dict{Tuple{String,String,String},Float64}

"""Extract keyed values after checking the solver's incumbent and bound."""
function solve_window(c::Case,terminal)
    start=time_ns()
    m=build_model(c;terminal_interval=terminal)
    set_optimizer_attribute(m,"mip_rel_gap",REL_GAP)
    set_time_limit_sec(m,TIME_LIMIT)
    built=time_ns()
    optimize!(m)
    status=termination_status(m)
    status in (MOI.OPTIMAL,MOI.TIME_LIMIT) && has_values(m) && primal_status(m)==MOI.FEASIBLE_POINT ||
        error("Window $(first(c.n)): $status, primal $(primal_status(m))")
    status==MOI.OPTIMAL && assert_is_solved_and_feasible(m)
    objective,bound=objective_value(m),objective_bound(m)
    isfinite(bound) || error("No finite objective bound for $(first(c.n))")
    gap=max(0.0,(objective-bound)/max(abs(objective),1e-12))
    solved=time_ns()
    stats=(status==MOI.OPTIMAL ? "optimal_within_tolerance" : "time_limit",
        objective,bound,gap,length(all_variables(m)),
        num_constraints(m;count_variable_in_set_constraints=false),
        count(is_binary,all_variables(m)),(built-start)/1e9,(solved-built)/1e9)
    x=Solution()
    t,e=thermal(c),storage(c)
    gu=[g for g in c.g if c.assets[g]["reserve_eligible"]==1]
    pump=[g for g in e if c.assets[g]["pMaxCharge"]>0]
    groups=Dict("g"=>c.g,"t"=>t,"e"=>e,"gu"=>gu,"gd"=>gu,"-"=>[""])
    for f in sort!(collect(keys(VARIABLES)))
        _,axis=VARIABLES[f]
        v=m[Symbol(f)]
        for i in c.n,g in (f=="vStorageMode" ? pump : groups[axis])
            x[f,i,g]=value(isempty(g) ? v[i] : v[i,g])
        end
    end
    return x,stats
end

"""Carry storage, commitment, last output, and consecutive on/off ages at the commit boundary."""
function carry(c::Case,x::Solution,implemented)
    assets=deepcopy(c.assets)
    t,e=thermal(c),storage(c)
    for i in implemented
        dur=c.time[i]["pDuration"]::Float64
        for g in t
            r=assets[g]
            u=x["vCommitment",i,g]
            abs(u-round(u))<=1e-6 || error("Fractional commitment at $i/$g")
            u=round(u)
            field=u==1 ? "pInitialUpTime" : "pInitialDownTime"
            age=(u==r["pInitialCommitment"] ? r[field]::Float64 : 0.0)+dur
            r["pInitialCommitment"]=u
            r["pInitialOutput"]=x["vOutput",i,g]
            r["pInitialUpTime"]=u==1 ? age : 0.0
            r["pInitialDownTime"]=u==0 ? age : 0.0
        end
        for g in e
            assets[g]["pInitialStorage"]=x["vStorage",i,g]
        end
    end
    return assets
end

"""Export planned window results and boundary records for an independent global feasibility audit."""
function run(directory)
    week=load_week()
    mkpath(directory)
    open(joinpath(directory,"windows.csv"),"w") do fw
        open(joinpath(directory,"values.csv"),"w") do fv
            open(joinpath(directory,"boundaries.csv"),"w") do fb
                println(fw,WINDOW_HEADER)
                println(fv,"case,window,name,n,g,value")
                println(fb,"case,window,g,field,value")
                for label in ("full","rolling")
                    assets=week.assets
                    for (k,w) in enumerate(windows(label))
                        c=subcase(week,w,assets)
                        for g in thermal(c),field in ("pInitialCommitment","pInitialOutput","pInitialUpTime","pInitialDownTime")
                            println(fb,join((label,k,g,field,c.assets[g][field]),','))
                        end
                        for g in storage(c)
                            println(fb,join((label,k,g,"pInitialStorage",c.assets[g]["pInitialStorage"]),','))
                        end
                        terminal=target(w)
                        x,stats=solve_window(c,terminal)
                        println(fw,join((label,k,w.start,w.stop,w.implemented_end,something(terminal,""),stats...),','))
                        for ((f,i,g),val) in sort!(collect(x);by=first)
                            println(fv,join((label,k,f,i,g,val),','))
                        end
                        assets=carry(c,x,kept(w))
                        println("Julia RH $label/$k: EUR $(stats[2]); gap $(stats[4])")
                    end
                end
            end
        end
    end
    return nothing
end

end # module

if abspath(PROGRAM_FILE)==@__FILE__
    length(ARGS)==1 || error("Usage: julia --project=. examples/julia/rolling_horizon.jl OUTPUT")
    RollingHorizon.run(ARGS[1])
end
