# COMPASS implementation comparison contract (v1.0)

The comparison procedure is intended for the small linear and mixed integer
linear teaching instances in COMPASS. It checks the formulation as well as
the results. Two implementations can agree and both be wrong; independent
chapter evidence is required.

## Execution

From the repository root, after installing the project's Python and Julia
environments:

```sh
python3 examples/validation/ed_reference.py ed-reference
uv run python examples/python/dispatch_comparison.py ed-python/bundle
julia --project=. examples/julia/dispatch_comparison.jl ed-julia/bundle
python3 examples/validation/compare.py --policy examples/validation/ed_policy.json --reference ed-reference ed-python/bundle ed-julia/bundle
python3 -m unittest discover -s examples/tests -v
```

The existing Step 7 CSV suites and commands are retained. GitHub Actions runs
the original tests, each new adapter against the independent reference, the
direct pair comparison and the checker unit tests. Download the two
`ed-python` and `ed-julia` workflow artifacts to inspect actual exports.
No additional external packages are required by the reference or checker.

## Input and model export

Each directory contains nine UTF-8 CSV tables with exact headers defined in
[`compare.py`](compare.py). Empty optional numeric fields represent absent
bounds or values, not zero. Include all variables, even when zero. Exclude
exactly zero coefficients from the sparse term table. All keys use actual
asset, bus, interval, scenario and other business identifiers, not row
positions or solver names. The scalar index is `-`; an indexed record uses
ordered axis labels, for example `n=n019|g=CCGT_5`. Reserve `|` and `=`
for separators and reject them in IDs. Both adapters agree on the index
order for each family, following the book's notation. Sort rows by
identifiers and retain full numeric precision in exports. Display rounding
is a separate step.

| Table | Primary key | Purpose |
|---|---|---|
| provenance.csv | path | SHA-256 of selected case and lineage files |
| inputs.csv | case_id, name, index | Parsed parameters and sets, units, type (number, text, missing) and value |
| variables.csv | case_id, name, index | Unit, domain (continuous, integer, binary), lower and upper bounds |
| rows.csv | case_id, name, index | Unit, constraint or min/max objective, bounds and constant |
| terms.csv | case_id, row, row_index, variable, variable_index | Nonzero affine coefficients, linked to variable and row keys |
| results.csv | case_id | Expected solver termination and objective value when optimal |
| values.csv | case_id, name, index | Actual decision values and units, including zeros |
| metrics.csv | case_id, kind, name, index | Cost components and declared invariant totals, with units |
| residuals.csv | case_id, name, index | Nonnegative maximum bound violation of each constraint, in row unit |

The affine representation is a single row with lower and upper bounds:
`lower <= constant + sum(coefficient * variable) <= upper`. Move the
constraint body constant into the bounds so equivalent Pyomo and JuMP
expressions have the same representation. The objective retains its
constant, uses `min` or `max` and has no bounds. Cost components must add
to the objective; residuals are checked against reconstructed row activity.
Binary variables must take values in {0,1}; integer variables are checked
against their nearest integer. Fixed variables in future adapters should
be represented by identical lower and upper bounds, and their contributions
must not be counted twice (the ED adapters explicitly reject fixed variables).

The ED adapters extract actual variable domains, rows, coefficients and
objective from the built Pyomo or JuMP instance, then solve that exact
instance. Both reject unexpected model components. The independent
[`ed_reference.py`](ed_reference.py) constructs the intended equations
explicitly and uses the existing Decimal merit-order calculation, not either
solver. The shared eight-case acceptance selections and synthetic regression fleets are recorded in `examples/data/compass_16g/acceptance/`; these files are read by both implementations and the independent reference, and are included in the provenance hashes. The stored case version and selection policy are checked by
recomputing the complete Step 6 build manifest. In addition, the two
adapters compute the hashes from their actual shared input files listed in
`ed_provenance.txt`. The base and sensitivity cases use 16G-ED; tied-cost
and legacy cases are labelled synthetic regression cases, not 16G data.

## Comparison and termination policy

The general defaults are absolute 1e-6 in the declared physical unit and a
relative 1e-6 for objective cost (with a 1e-6 EUR absolute floor). A comparison
passes when the difference is at most the maximum of its absolute and
relative thresholds. The numerical model coefficient comparison uses
absolute 1e-9 and relative 1e-12. ED retains the stricter Step 7 absolute
EUR 1e-4 cost criterion (zero relative tolerance). Check integrality with
absolute 1e-6. Set solver feasibility and MIP relative/absolute gap policies
explicitly when adding discrete examples; do not substitute comparison
tolerance for a solver's optimality guarantee. Record solver settings and
versions in the chapter validation record. Do not compare solver logs,
iterations or elapsed times as correctness criteria.

The per-suite policy declares expected statuses and nonunique variable
families for every case. The checker requires matching full coverage, keys,
types, units, bounds, integrality and affine coefficients. It reconstructs
objective and feasibility for each solution separately, including cost
component totals and residuals. Then it compares both against the reference
and one another. Where a family is declared nonunique for a particular case
(for example tied-cost dispatch), its exact allocation is exempt, but its
values must still satisfy all constraints, bounds, integrality, objective
and invariant totals. Independent chapter-specific checks remain necessary
for metrics that are not derivable from the generic model (e.g., reserve
classification, expected-cost decomposition, or policy performance).

Only `optimal` allows objective, decisions, cost components or residuals in
v1.0. Expected `infeasible` and `unbounded` cases record no numerical
solution; the chapter's independent evidence must substantiate the status.
Time limits, feasible incumbents, ambiguous statuses, and unsupported model
classes fail closed until an explicit, reviewed extension is made. This
contract does not establish optimality from feasibility alone; the solver's
optimal status and independent reference are both required.

## How to add a chapter

1. Confirm the case is materialized; audit shared inputs and data lineage.
   Preserve missing values until a documented, field-specific default or
   required-data rule is applied. Export interpreted values, not raw
   duplicates that bypass the loaders.
2. Specify common sets, units, variables, named equations and cost terms.
   Write the model in Pyomo and JuMP from identical inputs; build, solve and
   extract in separate functions.
3. Add a chapter policy, including expected statuses, per-case exemptions,
   acceptance tolerances and independent evidence. Test at least one
   independently computable baseline or bound and one perturbation of the
   new modelling concept. Use a small complete affine reference for direct
   coefficient tests where practical; a future reduced reference needs a
   reviewed comparison extension, not a silent bypass of key coverage.
4. Add two adapters and one reference generator, sharing the nine-table
   contract. Use the model instance that is actually solved. Add CI jobs or
   extend the existing jobs using the same three gates; retain artifacts.
5. Check costs and units, balances, limits, chronology, linking equations and
   integrality as applicable. Confirm reported diagnostics with independent
   chapter logic. Verify perturbation effects. Round consistently only for
   the publication. Use identical plots and table order in both languages.
6. Document nonunique decisions rather than comparing accidental solver
   tie-breaking. When identical teaching schedules are necessary, define
   a common, documented secondary objective and preserve the primary optimum.

For a single-node LP, marginal energy price must have a consistent sign,
EUR/MWh normalization and duration/scenario weighting. Compare only
well-defined prices; ambiguous duals can differ without changing primal
optimality. A fixed-commitment LP price is conditional on the fixed
commitment, not a MILP dual. The ED benchmark uses the independent +1 MW
cost sensitivity (EUR 84.90/MWh at one hour); no dual export is required here.
A future price table must include the convention and validation policy.

## Chapter-specific acceptance requirements

| Chapter/case | Required additional evidence |
|---|---|
| 02, 16G-ED | Implemented: exact merit order, demand perturbation, duration scaling, boundaries, infeasibility and ties |
| 03, 16G-UC | Enumerated small thermal commitment, initial state, start/stop, min up/down, ramps, duration, energy inventories and reserve eligibility; perturb a binding restriction |
| 04, 16G-STO | Scenario coverage/probabilities, nonanticipativity, per-scenario and expected costs; check WS <= RP <= EEV for comparable feasible policies; expected-input case is not a positive-probability scenario |
| 05, 16G-HYD | Energy/water balance with explicit units, initial and terminal policy, bounds and efficiency; perturb inflow or terminal target |
| 06, 16G-GEP | Capacity addition and candidate limits, operating weights, investment/operation cost decomposition; perturb investment cost or demand |
| 07, decomposition | Implemented: matched 16G-GEP LP and MILP references, returned policy costs, cut validity, independent terminal-tree coverage and bound traces; paired solver CI |
| 08, network constrained | Kirchhoff balance, topology/reference angle, line-flow limits, consistent orientation and congestion case; synthetic three-bus network |
| 09, transmission expansion | Candidate build and linking constraints, nodal/line feasibility, investment/operation objective; perturb a circuit or investment cost |
| 11, advanced topics | Each selected method compared to its appropriately defined full/reference model, with feasibility and bounds where applicable |
| 10, aggregation / trade-off modelling | Controlled aggregation illustrations; check analytical or independent reference, original-system replay and reduction limitations |

This table describes the minimum audit requirements, not interchangeable
certification of coefficient equivalence for every case. The chapter
review records in `metadata/` document the implemented independent checks
and the [CI workflow](../../.github/workflows/test-examples.yml) runs the
paired models where applicable. Aggregation illustrations are checked
against their unreduced reference and original-system replay. The checker
is for small linear and mixed-integer teaching instances, not a substitute
for full-scale model validation or performance benchmarking.


### Chapter 7 decomposition-specific audit

```sh
uv run --locked python examples/python/decomposition.py dec-python
julia --project=. examples/julia/decomposition.jl dec-julia
python3 examples/validation/decomposition_reference.py dec-python dec-julia
```

The direct objective fixture, independent merit-order cost and enumeration
certify ten returned policies and each tree's terminal-node partition.
The scripts produce summary, trace and node CSVs; the unit test verifies
the analytical LP projection and supporting cuts over selected fractional
and all binary trial vectors. This supplements (rather than claims
conformance to) the generic nine-table affine export for direct models.
Compare certified objectives, not LP dual tie-breaking, iteration counts
or a finite-budget LR incumbent.

## 16G-NET

`network_reference.py` enumerates the feasible net-injection polygon's
vertices and merit-order breakpoints for the three-bus equal-reactance
case. It independently checks all seven objectives, generator/line limits,
balance, angle-flow equations, prices via one-sided finite differences,
load-generation settlement surplus and flows using direct radial outage
balances. Factor arrays are checked using hand-derived transfer relations.
The fixture records the baseline scenario; the live checker recomputes
the reference from the current inputs. The reference is deliberately
specialized to the 16G-NET triangle, not a generic OPF solver.

```bash
python examples/data/compass_16g/build_net_case.py --check
uv run --locked python examples/python/network_dispatch.py net-python
julia --project=. examples/julia/network_dispatch.jl net-julia
python examples/validation/network_reference.py net-python net-julia
```

## 16G-TEP

The fixed-generation transmission example has six matched cases. The
stdlib reference enumerates all eight binary designs for both transport
and DC, minimizing the piecewise-linear operating cost on the three-bus
injection polygon across the GEP operating states. The relaxed DC objective
is separately benchmarked with a sparse SciPy/HiGHS LP; SciPy is optional
and not needed by the locked book environment. The checker audits each
exported primal solution, annual accounting, design, objective and bounds.

```bash
uv run --locked python examples/python/transmission_expansion.py tep-python
julia --project=. examples/julia/transmission_expansion.jl tep-julia
python examples/validation/tep_reference.py tep-python tep-julia
python examples/validation/tep_reference.py --enumerate
```

See the [Chapter 9 review](../../metadata/chapter_09_review.md) for source
and validation details. No per-generator equality across languages is
required in case of alternate optima.
