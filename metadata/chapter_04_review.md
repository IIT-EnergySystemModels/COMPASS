# Chapter 4: Stochastic Optimisation (Step 10 review)

**19 December 2026.** Draft for author/student review. PR #13 was merged.
Chapter 4 uses the validated Chapter 3 UC formulation and preserves Chapters
2 and 3, their original cases and the canonical data. The existing two
language-specific section placeholders are populated and included without
changing the book's chapter order or the number of rendered pages.

## Source-to-content mapping

The main lecture is Andrés Ramos, *Stochastic Optimization*,
[lecture D](https://pascua.iit.comillas.edu/aramos/simio/transpa/s_sp_ar.pdf),
edition recorded as August 2025 (cover, some slide footers October 2024),
retrieved 19 December 2026 (307 physical PDF pages,
SHA-256 `4002e0d5363a0608347557373c79d81eaf4e815a5aef32b619a09f11f29f4ca2`).
The complementary January 2026 [SDUC lecture](https://pascua.iit.comillas.edu/aramos/presentaciones/SDUC.pdf)
has physical PDF SHA-256 `2c371d9eb3b84bf8f33473ee9951ed3ea7d94faabe5cce929f921a83a27f924a`.
Locators below refer to physical PDF page numbers, not slide footers.

| Content | Lecture location | Attribution / adaptation |
|:--------|:-----------------|:-------------------------|
| Uncertainty and decision stages | D pp. 6–7, 9–18, 19–29 | Birge & Louveaux (2011), Ntaimo (2024); original information timing and three-path diagram |
| Expected objective, scenario copies and nonanticipativity | D pp. 96–105; C pp. 89–100 | Two-stage extensive form; adapt validated Chapter 3 physical and thermal relations, add shared thermal decisions |
| Wait-and-see, EV, EEV, EVPI and VSS | D pp. 19–29; C p. 125 | Distinguish deterministic EV optimum from its policy evaluated on all paths; cost-minimisation bounds |
| Operational application and case study | C pp. 89, 125 | Cerisola et al. (2009); original COMPASS 16G scenarios, not a reproduction of an external numerical example |
| Code, results, reweighting and figures | Original author additions | Reuse the Chapter 3 models and data conventions; graph actual solution and scenario inputs |

Existing bibliography keys: `ramos2025Stochastic`, `ramos2026SDUC`,
`birgeLouveaux2011`, `ntaimo2024`, `cerisola2009StochasticUC`.
The lecture-source evidence and original-data lineage review remain as
recorded in previous steps. This draft does not claim the original papers'
full formulations have been reproduced.

## Model and assumptions

- Retain 22 original assets, 24 one-hour intervals n001–n024, demand 81,933.097517
  MWh in each scenario, all Chapter 3 thermal initial conditions (nuclear
  online at minimum, gas offline), gas reserve eligibility and per-asset
  storage terminal inventory equal to its initial inventory.
- Positive-probability paths WS003, WS021 and WS029 have original
  probabilities 0.5, 0.3 and 0.2. The existing complete `expected_inputs`
  case is the deterministic comparator, not a fourth path. The incomplete
  supplied `mean` is left unchanged and excluded.
- Full-day thermal commitment/startup/shutdown is chosen before disclosure;
  the full path is known for second-stage dispatch, reserve, storage and
  shortage decisions. This is a two-stage teaching abstraction, not a claim
  that daily forecasts in actual operations become perfectly known at once.
- All Chapter 3 constraints apply to each path, including integer storage
  modes. In the stochastic model the three first-stage thermal families
  are linked to the reference path. EEV also fixes the reference path to
  the **solved** EV policy, so it is an evaluation rather than a second
  perfect-information optimisation.
- Risk-neutral expected cost and the existing EUR 3,000/MWh shortage
  penalty; no added scenario, changed reserve or terminal requirements.
  No claim of complete recourse for arbitrary policies; if EEV is
  infeasible in a modified case it must be reported, not silently relaxed.
- Reweighting to (0.2, 0.3, 0.5) is a teaching sensitivity only and holds
  the original RP policy fixed. All paths still have positive probability.
  No reoptimisation or probability estimate is implied.

## Independent reference and verification

The reference uses the independent Chapter 3 affine row generator, not
Pyomo or JuMP output, and builds the probability-weighted objective and
nonanticipativity/fixed-policy rows. Local SciPy 1.17.0 MILP solves produced
zero relative gap in all six cases. Check-in reference values are sparse
nonzero records, with zeros reconstructed from the variable domains.
The Pyomo model uses scenario blocks of the existing UC model. The JuMP
model copies the actual deterministic variable domains, affine constraints
and objective coefficients using its public APIs into the extensive model.
Each implementation separately solves EV and fixes the resulting thermal
schedule in EEV. Both export the complete actual extensive-form model,
not merely the reference, and the solution and residuals under the
common nine-table comparison contract.

| Case | Variables | Constraint rows | Independent optimum (EUR) |
|:-----|----------:|----------------:|--------------------------:|
| WS003 | 2,400 | 2,812 | 40,000.000000 |
| WS021 | 2,400 | 2,812 | 40,000.000000 |
| WS029 | 2,400 | 2,812 | 1,121,776.554565 |
| EV | 2,400 | 2,812 | 73,831.661737 |
| RP | 7,200 | 10,020 | 794,399.788815 |
| EEV | 7,200 | 10,812 | 5,925,997.547919 |

The two extensive cases contain 1,584 equality links (two nonreference
paths times 24 hours times 11 units times three first-stage families);
EEV contains another 792 fixed-policy rows.

| Measure | Independent value |
|:--------|------------------:|
| WS (weighted) | EUR 256,355.310913 |
| EVPI (RP − WS) | EUR 538,044.477902 |
| VSS (EEV − RP) | EUR 5,131,597.759103 |
| EEV WS029 unserved energy | 9,770.333831 MWh |
| EEV expected unserved energy | 1,954.066766 MWh |
| RP expected unserved energy | 0 MWh |
| Reweighted RP policy, original first-stage schedule | EUR 940,318.675163 |

These are conditional on the model assumptions, not results for an actual
power system. Identical nuclear units and multiple zero-cost allocations
permit alternative optimal schedules. The comparison uses independently
verified coefficients, bounds, integrality, full residuals and objective
values; the separate summary reconstructs each unweighted path cost,
checks that the EEV policy was obtained from EV, and verifies expected
cost and WS ≤ RP ≤ EEV. If alternate RP commitments have different
conditional recourse costs, the reweighted evaluation can differ; the
book reports one independently verified policy rather than requiring that
all optimal schedules be identical. The synthetic two-scenario, one-hour
exercise gives a hand-enumerated EVPI of EUR 12.50 and VSS of EUR 25.

## Reproduce

From a clean checkout with the locked environments:

```sh
python examples/data/compass_16g/build_sto_case.py --check
uv run --locked python examples/validation/sto_reference.py sto-reference
uv run --locked python examples/python/stochastic_uc.py sto-python
julia --project=. examples/julia/stochastic_uc.jl sto-julia
python examples/validation/compare.py --policy examples/validation/sto_policy.json --reference sto-reference sto-python sto-julia
python examples/validation/sto_summary.py sto-python sto-julia
```

Regenerate the independent fixture only after a reviewed change to the
inputs/equations, in an environment with SciPy, using `--regenerate`.
No SciPy dependency is added to either book environment. Timings separate
construction/snapshot and solver execution, reported by the actual CI
jobs rather than inferred from reference-solver performance.

## Review gates

- [x] Derived input regeneration, independent reference and hand enumeration.
- [ ] Actual Pyomo and JuMP model/solution validation and direct CI comparison.
- [ ] Clean Quarto render executes both suites and verifies actual metrics.
- [ ] Author/student review of information timing, interpretations, source
  attribution and assumptions. Reviewer assignments remain open.
- [ ] Final book-wide Binder checks remain deferred; Chapter 10 remains
  the final chapter update, after Chapter 11 and supplementary author
  research.
