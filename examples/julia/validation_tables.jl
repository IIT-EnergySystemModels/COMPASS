"""Write the shared COMPASS linear model comparison CSV contract."""
module ValidationTables

using SHA: sha256

export empty_bundle, add_row!, write_bundle, digest, index_key

const HEADERS = Dict(
    "provenance" => "path,sha256",
    "inputs" => "case_id,name,index,unit,type,value",
    "variables" => "case_id,name,index,unit,domain,lower,upper",
    "rows" => "case_id,name,index,unit,sense,lower,upper,constant",
    "terms" => "case_id,row,row_index,variable,variable_index,coefficient",
    "results" => "case_id,status,objective",
    "values" => "case_id,name,index,unit,value",
    "metrics" => "case_id,kind,name,index,unit,value",
    "residuals" => "case_id,name,index,unit,violation",
)

"""Create empty UTF-8 row vectors for every contract table."""
function empty_bundle()
    return Dict(name => Vector{Vector{String}}() for name in keys(HEADERS))
end

"""Append a row to a contract table; serialize missing values as blank."""
function add_row!(bundle, name, values...)
    fields = [isnothing(value) ? "" : string(value) for value in values]
    length(fields) == length(split(HEADERS[name], ',')) ||
        throw(ArgumentError("incorrect number of fields in $name"))
    push!(bundle[name], fields)
    return bundle
end

"""Encode ordered named business indices using the shared delimiter convention."""
function index_key(; axes...)
    isempty(axes) && return "-"
    parts = String[]
    for (axis, value) in pairs(axes)
        s = string(value)
        !isempty(s) && !any(c -> c in s, ('|', '=', '\n', '\r')) ||
            throw(ArgumentError("invalid index $axis=$s"))
        push!(parts, "$axis=$s")
    end
    return join(parts, "|")
end

function csv_field(value)
    return any(c -> c in value, (',', '"', '\n', '\r')) ?
        "\"" * replace(value, "\"" => "\"\"") * "\"" : value
end

"""Write deterministically sorted CSVs with full precision and escaped text."""
function write_bundle(bundle, directory::AbstractString)
    mkpath(directory)
    for name in sort!(collect(keys(HEADERS)))
        open(joinpath(directory, "$name.csv"), "w") do file
            println(file, HEADERS[name])
            for row in sort(bundle[name]; by = Tuple)
                println(file, join(csv_field.(row), ','))
            end
        end
    end
    return nothing
end

"""Return the lowercase SHA-256 of the bytes actually read from a file."""
function digest(path::AbstractString)
    return bytes2hex(sha256(read(path)))
end

end # module
