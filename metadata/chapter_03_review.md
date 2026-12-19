# Chapter 3 — Unit commitment: Step 10 review record

**19 December 2026.** Draft for author and student review; no reviewer assigned.
PR #12 was merged; Chapter 2, its examples, materialized ED data and raw 16g
files are unchanged. Chapter 3 retains its original position and topic
(Description, Formulation, Indices, Parameters, Variables, Equations,
Example in Python and Example in Julia). The two existing language-example
placeholder files are now populated and included in the index; the book
TOC and number of rendered pages are unchanged.

## Source-to-content mapping

The lecture register's January 2026 edition of Andrés Ramos,
*Impact of renewable energy sources on short-term generation planning*,
[SDUC.pdf](https://pascua.iit.comillas.edu/aramos/presentaciones/SDUC.pdf)
was retrieved 19 December 2026 (134 physical PDF pages,
SHA-256 `2c371d9eb3b84bf8f33473ee9951ed3ea7d94faabe5cce929f921a83a27f924a`).
Physical PDF page locators are deliberately distinguished from lecture slide
numbers; the presentation and bibliography map were established in Steps 2–3.
The chapter is a fresh synthesis with original formulas/code and visuals.

| Chapter content | Main lecture location | Further attribution / adaptation |
|---|---|---|
| UC decisions, practical use and scale | [Power Systems Optimization and Electricity Markets](https://pascua.iit.comillas.edu/aramos/presentaciones/s_PowerSystemsOptimizationElectricityMarkets.pdf), PDF pp. 60, 69; SDUC pp. 77–80, 114–117; [operation cases](https://pascua.iit.comillas.edu/aramos/presentaciones/SDUC_RealCases.pdf), pp. 5–13, 28 | Tejada-Arango et al. (2020), Montero et al. (2022); descriptive synthesis, not a reproduced lecture slide |
| Cost, balance, reserves and inventory | SDUC pp. 82–100, 108; [openSDUC documentation](https://opensduc.readthedocs.io/en/latest/InputData.html) | Convert all relations to MW, MWh, h and EUR; separate stored-energy inflow from power; no stochastic probabilities applied to conditional costs |
| Thermal bounds and transitions | SDUC p. 109 | Tejada-Arango et al. (2020), Gentile et al. (2017), Morales-España et al. (2013, 2014); no divisions by minimum/available range |
| Ramping and chronology | SDUC p. 110 | Damcı-Kurt et al. (2016) and Rajan & Takriti (2005); compact total-output ramp with explicitly assumed event capability; elapsed-hour windows and initial residual obligations |
| 16G example, mode restriction, reserves and hand case | Author additions using the original COMPASS-16G data | New derived tables and original plot; no external dataset substitutions; synthetic hand case clearly separate |

Bibliography identifiers already registered: `ramos2018PowerSystems`,
`ramos2026SDUC`, `ramos2018OperationCases`, `openSDUCDocs`,
`tejadaArango2020UC`, `montero2022UC`, `gentile2017UC`,
`moralesEspana2013UC`, `moralesEspana2014Reserves`,
`damciKurt2016Ramping`, `rajanTakriti2005`. Original-paper content is
used for attribution/context; this draft does not claim to replicate their
strong formulations. Source data provenance and reuse remain open for authors.

## Case and assumptions

- Base: WS003, n001–n024, 24 hours; 22 assets, 11 thermal, 9 reserve-eligible gas,
  4 storage, 3 charge-capable storage. Demand 81,933.097517 MWh.
- Author approved both nuclear units initially on at 200 MW (minimum on-time
  already satisfied), all gas initially off with minimum off-time satisfied,
  each final inventory equal to initial, and only gas thermal reserve subject
  to committed headroom/footroom and one-hour ramp capability.
- Teaching assumptions (not raw facts): maximum rated startup/shutdown
  capability; omit missing nuclear ramp constraints; no simultaneous charging
  and discharging; spill limited to contemporaneous inflow; no end-of-horizon
  thermal lock (carry residual obligations to a later window).
- Upward reserve 300 MW per hour, downward 0 MW; the no-reserve sensitivity
  changes requirements only. The hand case is a separate synthetic unit.
- No security/network, fuel availability, startup trajectories, deployment
  energy, reserve prices, stochasticity, physical water volumes or emergency
  reserve slack are modelled. The conditional schedule is not a real system
  operator dispatch. Hourly normal ramps are weak for the original gas fleet;
  the hand case tests a binding 20 MW/h ramp and initial residual downtime.

## Validation

The two implementations build their own named rows and export the nine-table
contract, including actual affine coefficients, bounds, domains, input
records, full solution and residuals. An independent reference builds the
matrix from the formulas and recorded CSVs, separate from either modelling
implementation. The local SciPy 1.17.0 `milp` solve gave zero relative gap
for all cases. Sparse nonzero reference values are checked in; omitted values
are exactly zero and reconstructed from the reference domains. CI validates
every coefficient, status, solution feasibility and component cost against
the fixture, then compares the two languages. The base/no-reserve decisions
are allowed to differ if the objective and all constraints agree; the hand
commitment/events/output are compared directly. The HiGHS backend is shared,
but independent analytical lower bounds establish the objectives.

| Case | Variables | Constraint rows | Independent optimum (EUR) | Reason |
|---|---:|---:|---:|---|
| base | 2,400 | 2,812 | 40,000 | At least one gas start; minimum gas startup cost 40,000; feasible zero additional cost |
| no_reserve | 2,400 | 2,812 | 0 | All costs nonnegative; feasible zero-cost schedule |
| hand | 32 | 57 | 306 | Off–on–on–off; two hours online, 120 MWh, one start, one stop; third-hour ramp binding |

The source-derived 16G cases need not have unique dispatch, storage, or reserve
allocation. Reserve is headroom rather than energy production. The OCGT can
remain online at zero output under these assumptions. Changing commitment
or reserve qualification changes that conclusion.

Local verification: deterministic canonical/UC regeneration; existing
data tests; Python compilation; independent reference solves and checker;
existing test suite; citations checked against current bibliography and
rendered Python cells compiled. Actual Pyomo and JuMP executions and full
Quarto HTML rendering require the GitHub Actions environments, which are
the final gate; do not infer their success from the independent fixture.
Warm timing for the actual language implementations will be recorded in CI
stdout (snapshot + build + solve + export), not inferred from SciPy.
See the PR workflow and review status before merging.

The dimensional audit remains the baseline record of issues identified in
Step 4. The chapter addresses UC01–UC15's formulation corrections;
the one-hour reference and synthetic binding-ramp case do not constitute
a comprehensive nonuniform/half-hour, zero-ramp, or all terminal-policy
regression suite. Those additional stress tests remain review items;
the preceding chapter's half-hour ED exercise is unchanged.

## Reproduction

From repository root with locked Python and Julia environments:

```sh
python examples/data/compass_16g/build_uc_case.py --check
uv run --locked python examples/validation/uc_reference.py uc-reference
uv run --locked python examples/python/unit_commitment.py uc-python
julia --project=. examples/julia/unit_commitment.jl uc-julia
uv run --locked python examples/validation/compare.py --policy examples/validation/uc_policy.json --reference uc-reference uc-python uc-julia
```

If changing the data/formulas, regenerate the reference fixture deliberately
with `--regenerate` in an environment with SciPy installed, review independent
bounds, then commit the new fixture and manifest. The standard teaching
environments do not need SciPy.

## Remaining gates

- [ ] Both actual solver suites and cross-language comparison pass on the PR.
- [ ] Full clean Quarto HTML render succeeds with both actual Chapter 3 outputs.
- [ ] Authors approve source attribution, assumptions and pedagogical simplification.
- [ ] Student follows one language and explains the reserve-induced startup.
- [ ] Book-wide Binder checks only after Chapter 11 and the final chapter
  update (Chapter 10). Chapter 2 stays frozen; no supplementary Chapter 10
  literature or methods selected yet.
