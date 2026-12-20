"""Chapter 7: decomposition of the same 16G-GEP LP/MILP in JuMP."""
module Decomposition

include("generation_expansion.jl")
using .GenerationExpansion
using JuMP
import HiGHS
using LinearAlgebra
using Random

const TOL = 1e-6 # million EUR
const ITOL = 1e-7
const LIMIT = 200
const Row = Tuple{Vector{Int},Vector{Float64},String,Float64}
const Column = Tuple{Vector{Float64},Float64}
const Fixes = Dict{Int,Int}

struct Case
    names::Vector{String}
    scenarios::Vector{String}
    prob::Vector{Float64}
    investment::Vector{Float64}
    envelopes::Vector{Vector{Matrix{Float64}}}
    pricing_rows::Vector{Vector{Row}}
end

function load_case()
    s = GenerationExpansion.load_study("base")
    scenarios = unique(first.(s.states))
    probabilities = Dict(r["sc"] => parse(Float64,r["pScenarioProbability"])
                         for r in GenerationExpansion.records("states",GenerationExpansion.DATA))
    prob = [probabilities[sc] for sc in scenarios]
    invest = [s.maximum_new[g]*s.investment_cost[g]/1e6 for g in s.gn]
    prices = sort(unique(vcat(0.,s.penalty,collect(values(s.variable_cost)))))
    envelopes = Vector{Matrix{Float64}}[]
    rows = Vector{Row}[]
    n = length(s.gn)
    for sc in scenarios
        states = Matrix{Float64}[]
        rr = Row[]
        for k in s.states
            k[1] == sc || continue
            h = s.hours[k]/1e6
            lines = Dict{Tuple,Float64}()
            for p in prices
                margin = Dict(g => max(p-s.variable_cost[g],0.)*s.availability[(k,g)] for g in s.g)
                b = h*(p*s.demand[k]-sum(margin[g]*s.existing[g] for g in s.g))
                a = Tuple(-h*margin[g]*s.maximum_new[g] for g in s.gn)
                lines[a] = max(b,get(lines,a,-Inf))
            end
            # Sort slope vectors so tie selection is reproducible.
            data = reduce(vcat,(reshape([lines[a];collect(a)],1,:) for a in sort(collect(keys(lines)))))
            push!(states,data)
            t = length(states)
            for i in axes(data,1)
                push!(rr,([collect(1:n); n+t],[data[i,2:end];-1.],"<=",-data[i,1]))
            end
        end
        push!(envelopes,states)
        push!(rows,rr)
    end
    return Case(s.gn,scenarios,prob,invest,envelopes,rows)
end

"""Solve sparse linear model; equality duals are returned only for an LP."""
function solve(c, bounds, rows, optimizer; binary=0)
    model = Model(optimizer)
    @variable(model,x[1:length(c)])
    for j in eachindex(c)
        set_lower_bound(x[j],bounds[j][1])
        isfinite(bounds[j][2]) && set_upper_bound(x[j],bounds[j][2])
        j <= binary && set_binary(x[j])
    end
    @objective(model,Min,sum(c[j]*x[j] for j in eachindex(c)))
    eq = ConstraintRef[]
    for (idx,a,sense,rhs) in rows
        expr = AffExpr(0.)
        for (j,v) in zip(idx,a)
            add_to_expression!(expr,v,x[j])
        end
        if sense == "="
            push!(eq,@constraint(model,expr == rhs))
        else
            @constraint(model,expr <= rhs)
        end
    end
    optimize!(model)
    termination_status(model) == JuMP.MOI.OPTIMAL && has_values(model) ||
        error("HiGHS: $(termination_status(model))")
    return (objective=objective_value(model),x=value.(x),dual=binary == 0 ? dual.(eq) : Float64[])
end

function oracle(case,s,z,range=eachindex(case.envelopes[s]))
    cut = zeros(length(z)+1)
    for t in range
        lines = case.envelopes[s][t]
        j = argmax(lines[:,1]+lines[:,2:end]*z)
        cut += lines[j,:]
    end
    return cut[1]+dot(cut[2:end],z),cut
end

policy(case,z) = dot(case.investment,z)+sum(oracle(case,s,z)[1] for s in eachindex(case.scenarios))
bounds_for(case,fixed) = [(Float64(get(fixed,j,0)),Float64(get(fixed,j,1))) for j in eachindex(case.names)]

function price(case,s,adjustment,fixed,optimizer)
    n = length(case.names)
    c = case.prob[s]*case.investment+adjustment
    if length(fixed) == n
        z = Float64[fixed[j] for j in 1:n]
        return dot(c,z)+oracle(case,s,z)[1],z
    end
    nt = length(case.envelopes[s])
    r = solve([c;ones(nt)],[bounds_for(case,fixed);fill((0.,Inf),nt)],case.pricing_rows[s],optimizer)
    z = r.x[1:n]
    abs(dot(c,z)+oracle(case,s,z)[1]-r.objective) <= TOL || error("Pricing/oracle mismatch")
    return r.objective,z
end

function recover(case,copies,fixed,upper,incumbent)
    for x in [vec(case.prob'*copies),[vec(copies[s,:]) for s in axes(copies,1)]...]
        z = Float64.(x .>= .5)
        for (j,v) in fixed
            z[j] = v
        end
        obj = policy(case,z)
        if obj < upper
            upper,incumbent = obj,z
        end
    end
    return upper,incumbent
end

cut_row(cut,theta) = ([collect(1:length(cut)-1);theta],[cut[2:end];-1.],"<=",-cut[1])

function benders(case,multi,binary,optimizer,trace;sddp=false)
    n,ns = length(case.names),length(case.scenarios)
    name = sddp ? "sddp_lp" : "benders_$(multi ? "multi" : "mono")_$(binary ? "mip" : "lp")"
    nt = multi ? ns : 1
    rows = Row[]
    tails = [Vector{Float64}[] for _ in 1:ns]
    upper,lower,best,calls = Inf,-Inf,zeros(n),0
    rng = MersenneTwister(7)
    for it in 1:LIMIT
        r = solve([case.investment;ones(nt)],[fill((0.,1.),n);fill((0.,Inf),nt)],rows,optimizer;binary=binary ? n : 0)
        z = r.x[1:n]
        lower = max(lower,r.objective)
        cuts,costs = Vector{Float64}[],Float64[]
        sample,sampled = "", ""
        if sddp
            path = searchsortedfirst(cumsum(case.prob),rand(rng))
            mid = length(case.envelopes[path])÷2
            sampled = (oracle(case,path,z,1:mid)[1]+oracle(case,path,z,mid+1:length(case.envelopes[path]))[1])/case.prob[path]
            sample = string(path-1) # exported zero-based index
            calls += 2
        end
        for s in 1:ns
            if sddp
                mid = length(case.envelopes[s])÷2
                f,c1 = oracle(case,s,z,1:mid)
                l,c2 = oracle(case,s,z,mid+1:length(case.envelopes[s]))
                push!(tails[s],c2)
                active = argmax([c[1]+dot(c[2:end],z) for c in tails[s]])
                push!(cuts,c1+tails[s][active]); push!(costs,f+l)
                calls += 2
            else
                q,c = oracle(case,s,z)
                push!(cuts,c); push!(costs,q)
                calls += 1
            end
        end
        obj = dot(case.investment,z)+sum(costs)
        if obj < upper
            upper,best = obj,copy(z)
        end
        push!(trace,(name,0,it,lower,upper,length(rows),calls,sample,sampled))
        upper-lower <= TOL && return (name,lower,upper,best,it,length(rows),0,calls,binary ? "integer" : "LP")
        if multi
            append!(rows,[cut_row(c,n+s) for (s,c) in enumerate(cuts)])
        else
            push!(rows,cut_row(sum(cuts),n+1))
        end
    end
    error("$name iteration limit")
end

function column_generation(case,fixed,optimizer,trace;node=0,name="cg_lp")
    n,ns = length(case.names),length(case.scenarios)
    initial = Float64[get(fixed,j,0) for j in 1:n]
    columns = [Column[(initial,case.prob[s]*dot(case.investment,initial)+oracle(case,s,initial)[1])] for s in 1:ns]
    lb,ub,best,calls = -Inf,Inf,initial,0
    upper = policy(case,initial)
    free = [j for j in 1:n if !haskey(fixed,j)]
    for it in 1:LIMIT
        flat = [(s,z,f) for s in 1:ns for (z,f) in columns[s]]
        rows = Row[]
        for s in 1:ns
            idx = findall(t -> t[1] == s,flat)
            push!(rows,(idx,ones(length(idx)),"=",1.))
        end
        for s in 2:ns,k in free
            idx = [j for (j,(t,z,_)) in enumerate(flat) if t in (1,s) && z[k] != 0.]
            a = [flat[j][2][k]*(flat[j][1] == s ? 1 : -1) for j in idx]
            # A zero affine equality is retained to preserve the dual position.
            push!(rows,(idx,a,"=",0.))
        end
        r = solve([f for (_,_,f) in flat],fill((0.,Inf),length(flat)),rows,optimizer)
        alpha = r.dual[1:ns]
        beta = zeros(ns,n)
        i = ns
        for s in 2:ns,k in free
            i += 1; beta[s,k] = r.dual[i]
        end
        z = sum((r.x[j]*x for (j,(s,x,_)) in enumerate(flat) if s == 1);init=zeros(n))
        ub = min(ub,r.objective)
        upper,best = recover(case,repeat(z',ns,1),fixed,upper,best)
        reduced = Float64[]
        new = Tuple{Int,Vector{Float64},Float64}[]
        for s in 1:ns
            adjustment = s == 1 ? vec(sum(beta[2:end,:];dims=1)) : -beta[s,:]
            p,x = price(case,s,adjustment,fixed,optimizer)
            calls += 1
            rc = p-alpha[s]
            push!(reduced,rc)
            if rc < -TOL/ns
                f = case.prob[s]*dot(case.investment,x)+oracle(case,s,x)[1]
                push!(new,(s,x,f))
            end
        end
        lb = max(lb,r.objective+sum(min(0.,v) for v in reduced))
        push!(trace,(name,node,it,lb,ub,length(flat),calls,"",""))
        ub-lb <= TOL && return (lb,ub,z,upper,best,it,length(flat),calls)
        isempty(new) && error("CG stalled")
        for (s,x,f) in new
            push!(columns[s],(x,f))
        end
    end
    error("CG iteration limit")
end

function lagrangian(case,fixed,optimizer,trace;node=0,name="lr_basic",iterations=30)
    n,ns = length(case.names),length(case.scenarios)
    mu,copies = zeros(ns,n),zeros(ns,n)
    lb = -Inf
    best = Float64[get(fixed,j,0) for j in 1:n]
    upper = policy(case,best)
    for it in 1:iterations
        val = 0.
        for s in 1:ns
            adj = s == 1 ? -vec(sum(mu[2:end,:];dims=1)) : mu[s,:]
            v,x = price(case,s,adj,fixed,optimizer)
            val += v; copies[s,:] = x
        end
        lb = max(lb,val)
        upper,best = recover(case,copies,fixed,upper,best)
        push!(trace,(name,node,it,lb,upper,0,it*ns,"",""))
        disagreement = copies[2:end,:] .- copies[1:1,:]
        if maximum(abs.(disagreement)) <= ITOL || upper-lb <= TOL || it == iterations
            return (lb,upper,best,vec(case.prob'*copies),it,it*ns)
        end
        mu[2:end,:] += 20.0 / it^0.6*disagreement
    end
    error("Invalid LR iteration budget")
end

function branch(case,algorithm,root,optimizer,trace,nodes)
    name = algorithm == "cg" ? "branch_price" : "lr_branch"
    upper,incumbent = algorithm == "cg" ? root[4:5] : root[2:3]
    stack = Fixes[Fixes()]
    count,total_it,total_size,total_calls = 0,0,0,0
    terminal = Float64[]
    n = length(case.names)
    while !isempty(stack)
        fixed = pop!(stack)
        count += 1
        if length(fixed) == n
            z = Float64[fixed[j] for j in 1:n]
            lb = policy(case,z)
            if lb < upper
                upper,incumbent = lb,z
            end
            action = "leaf"
        else
            if algorithm == "cg"
                r = isempty(fixed) ? root : column_generation(case,fixed,optimizer,trace;node=count,name)
                lb,_,z,feasible,x,it,size,calls = r
            else
                r = isempty(fixed) ? root : lagrangian(case,fixed,optimizer,trace;node=count,name,iterations=15)
                lb,feasible,x,z,it,calls = r
                size = 0
            end
            total_it += it; total_size += size; total_calls += calls
            if feasible < upper
                upper,incumbent = feasible,x
            end
            if lb >= upper-TOL
                action = "bound"
            elseif algorithm == "cg" && maximum(abs.(z-round.(z))) <= ITOL
                val = policy(case,round.(z))
                if val < upper
                    upper,incumbent = val,round.(z)
                end
                val-lb <= TOL || error("Integral CG solution not certified")
                action = "integral"
            else
                free = [j for j in 1:n if !haskey(fixed,j)]
                j = free[argmax([min(z[j],1-z[j]) for j in free])]
                push!(stack,merge(fixed,Fixes(j=>0)),merge(fixed,Fixes(j=>1)))
                action = "branch_$(case.names[j])"
            end
        end
        label = join(["$(case.names[j])=$(fixed[j])" for j in sort(collect(keys(fixed)))],';')
        push!(nodes,(name,count,label,lb,upper,action))
        startswith(action,"branch") || push!(terminal,lb)
    end
    return (name,min(upper,minimum(terminal)),upper,incumbent,total_it,total_size,count,total_calls,"integer")
end

function run(directory;optimizer=optimizer_with_attributes(HiGHS.Optimizer,"threads"=>1,
        "time_limit"=>120.,"mip_rel_gap"=>0.,"mip_abs_gap"=>0.,"output_flag"=>false))
    case = load_case()
    trace,nodes,summary = Tuple[],Tuple[],Tuple[]
    for binary in (true,false),multi in (false,true)
        push!(summary,benders(case,multi,binary,optimizer,trace))
    end
    cg = column_generation(case,Fixes(),optimizer,trace)
    push!(summary,("cg_lp",cg[1],cg[2],cg[3],cg[6],cg[7],0,cg[8],"LP"))
    push!(summary,("cg_repair",cg[1],cg[4],cg[5],cg[6],cg[7],0,cg[8],"integer heuristic"))
    lr = lagrangian(case,Fixes(),optimizer,trace)
    push!(summary,("lr_basic",lr[1],lr[2],lr[3],lr[5],0,0,lr[6],"integer heuristic"))
    push!(summary,branch(case,"cg",cg,optimizer,trace,nodes))
    push!(summary,branch(case,"lr",lr,optimizer,trace,nodes))
    push!(summary,benders(case,false,false,optimizer,trace;sddp=true))
    mkpath(directory)
    open(joinpath(directory,"summary.csv"),"w") do io
        println(io,join(["method","lower_eur","upper_eur",case.names...,"iterations","master_size","nodes","subproblem_calls","upper_domain"],','))
        for (name,lo,hi,z,it,size,nn,calls,domain) in summary
            println(io,join((name,lo*1e6,hi*1e6,z...,it,size,nn,calls,domain),','))
        end
    end
    open(joinpath(directory,"trace.csv"),"w") do io
        println(io,"method,node,iteration,lower_eur,upper_eur,master_size,subproblem_calls,sample_index,sample_operating_meur")
        for (name,node,it,lo,hi,size,calls,s,samp) in trace
            println(io,join((name,node,it,lo*1e6,hi*1e6,size,calls,s,samp),','))
        end
    end
    open(joinpath(directory,"nodes.csv"),"w") do io
        println(io,"method,node,fixed,lower_eur,incumbent_eur,action")
        for (name,node,f,lo,hi,action) in nodes
            println(io,join((name,node,f,lo*1e6,hi*1e6,action),','))
        end
    end
    return summary
end

end # module

if abspath(PROGRAM_FILE) == @__FILE__
    length(ARGS) == 1 || error("Usage: julia --project=. examples/julia/decomposition.jl OUTPUT")
    Decomposition.run(ARGS[1])
end
