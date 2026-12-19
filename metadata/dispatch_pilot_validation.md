# Step 7 — Economic dispatch pilot

## Scope and provenance

- Chapter 2 only; existing chapter and example-page structure unchanged.
- 16G-ED input files from the Step 6 audit and materialisation: WS003 / n019 / one hour, 18 eligible assets. No edits to the canonical or variant inputs.
- Primary lecture evidence: Ramos, *Electricity Markets and Power Systems Optimization* (2018), PDF pages 65–70; Ramos, *Impact of renewable energy sources on short-term generation planning* (January 2026), PDF pages 82–93. Market context is historical, not a current rule assertion. See chapter citations, the existing bibliography and attribution map.
- The Python and Julia model APIs separate input loading, model construction, solve and result extraction. Both expose the same names and units; JuMP and Pyomo use HiGHS. An independent Decimal calculation is used as the acceptance oracle, not a claim about either implementation's solver output.

## Acceptance cases

| Case ID | Demand and duration | Independent objective (EUR) | Expected status |
|:--|:--|--:|:--|
| base | 3918.958365 MW, 1 h | 73312.3682346496 | optimal |
| half_hour | same MW, 0.5 h | 36656.1841173248 | optimal |
| plus_1_MW | 3919.958365 MW, 1 h | 73397.2682346496 | optimal |
| above_capacity | 5828.878243096 MW, 1 h | — | infeasible |
| zero_demand | 0 MW, 1 h | 0 | optimal |
| full_capacity | 5827.878243096 MW, 1 h | 244510.915885 | optimal |
| tied_cost | two 10 MW generators at 5 EUR/MWh, 12 MW, 1 h | 60 | optimal |
| legacy_regression | historical three-generator case, 80 MW, 1 h | 1575 | optimal |

The marginal unit in the base case is CCGT_5, producing 291.080121904 MW (rounded in the chapter); the incremental cost is EUR 84.90/MWh. The checker requires per-generator agreement against the independent calculation whenever the allocation is unique. It checks objective, balance and bounds without demanding identical allocation for the tied-cost case. For infeasibility, no numerical result may be present. Absolute tolerances versus the reference are 1e-6 MW and 1e-4 EUR; the direct solver-to-solver tolerances are twice those values.

## Evidence at preparation of the draft

- Independent Decimal reference and manifest checks: passed for all eight cases.
- A separate local SciPy `linprog(method="highs")` solve of the same mathematical LP: passed all eight cases through the shared checker, including infeasibility. This is a third implementation check, **not** a run of the proposed Pyomo or JuMP scripts.
- Deliberately corrupting the objective in a test result CSV: checker correctly rejected it.
- Python source and notebook chunks parsed successfully. The generated Markdown input table matches the shared inputs.
- Local Pyomo, Julia and Quarto execution were unavailable: Pyomo package installation could not reach the package host, and Julia and Quarto were not installed. GitHub Actions is the remaining execution gate for both language implementations, the paired solver outputs and the book render. Inspect the draft PR Checks before merging; do not mark these checks passed until their runs succeed.

## Reproduction

```bash
uv run python examples/python/dispatch_model.py --output ed-python.csv
julia --project=. examples/julia/dispatch_model.jl --output ed-julia.csv
python3 examples/python/dispatch_reference.py ed-python.csv ed-julia.csv
```

The checker verifies the embedded data table; regenerate it with `python3 examples/python/dispatch_reference.py --write-table` if inputs change through the data build process. Each language page presents the actual solver-derived output on rendering; the formulation's independent table and acceptance values remain available as an explicit benchmark.
