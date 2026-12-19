# Measure imports/setup, first build/solve (including compilation), and warmed cases separately.
started = time_ns()
include(joinpath(@__DIR__, "..", "examples", "julia", "dispatch_model.jl"))
using .DispatchModel: load_case, build_model
import_seconds = (time_ns() - started) / 1e9

function timed(case)
    start = time_ns()
    model = build_model(case)
    built = time_ns()
    result = DispatchModel.solve_model(case, model)
    done = time_ns()
    return (built - start) / 1e9, (done - built) / 1e9, result.status
end

function main(output, import_seconds)
    cases = DispatchModel.suite(load_case())
    println("Julia ", VERSION, ", JuMP ", Base.pkgversion(DispatchModel.JuMP),
        ", HiGHS.jl ", Base.pkgversion(DispatchModel.HiGHS), "; import/setup ", round(import_seconds; digits = 3), "s")
    mkpath(dirname(abspath(output)))
    maximum_warmed = 0.0
    open(output, "w") do file
        println(file, "language,phase,case_id,build_s,solve_extract_s,total_s,status")
        base = only(case for (label, case) in cases if label == "base")
        build, solve, status = timed(base)
        println(file, join(("julia", "warmup", "base", build, solve, build + solve, status), ","))
        println("Julia warm-up: ", round(build + solve; digits = 3), "s")
        for (label, case) in cases
            build, solve, status = timed(case)
            total = build + solve
            println(file, join(("julia", "warmed", label, build, solve, total, status), ","))
            maximum_warmed = max(maximum_warmed, total)
            total > 5 && println("ADVISORY: $label took $(round(total; digits = 3))s (5s ordinary-case target)")
        end
    end
    println("Julia maximum warmed case: ", round(maximum_warmed; digits = 3), "s")
    println("Timing results: $output")
    return nothing
end

length(ARGS) == 1 || error("Usage: julia --project=. scripts/time_dispatch.jl OUTPUT")
main(only(ARGS), import_seconds)
