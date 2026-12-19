# COMPASS-16G data audit (Step 6)

## Evidence and scope

The raw case is the 11 CSV files under
[chapters/03-unit-commitment/data](https://github.com/IIT-EnergySystemModels/COMPASS/tree/f9b6de3326160262c1024c6a2778bb0503d95a41/chapters/03-unit-commitment/data)
at COMPASS commit `f9b6de3326160262c1024c6a2778bb0503d95a41` (19 December
2026). The source manifest pins SHA-256 and exact Git blob IDs. All raw files
remain untouched. The user previously confirmed that the reference case is
the existing case label `16g`, and that MW, MWh, h and EUR are the common
book units, with binary commitment restricted to thermal units. For Step 6,
the user explicitly confirmed retaining the COMPASS inputs and using openSDUC
only for documented conventions; field-specific defaults while preserving
raw blanks; exclusion of storage and inflow-limited RunOfRiver in ED; and
a separate expected-input scenario without changing the supplied mean.

The [openSDUC input-data documentation](https://opensduc.readthedocs.io/en/latest/InputData.html)
provides the corresponding raw unit conventions, and the pinned
[documentation](https://github.com/IIT-EnergySystemModels/openSDUC/blob/c4cad6af2080956cd1e25a816ee4c5cfa03c8582/doc/md/InputData.md)
and [preprocessing](https://github.com/IIT-EnergySystemModels/openSDUC/blob/c4cad6af2080956cd1e25a816ee4c5cfa03c8582/openSDUC/openSDUC_main.py#L776-L919)
provide traceable checks. The current public openSDUC `16g` data at that
commit contain 18 assets, scenario IDs sc01/sc02/sc03 rather than WS003/WS021/
WS029, different rated capacities and demand, and omit the COMPASS Period
column. None of the 11 matching filenames is byte-identical. Accordingly,
the COMPASS source data are authoritative for values, while the source
documentation is evidence for corresponding columns, not proof of verbatim
upstream lineage. The COMPASS author-specific derivation history and any
dataset-specific license/credit need confirmation. COMPASS has a root
[Apache-2.0 license](https://github.com/IIT-EnergySystemModels/COMPASS/blob/f9b6de3326160262c1024c6a2778bb0503d95a41/LICENSE);
the upstream project has an [AGPL-3.0 root license](https://github.com/IIT-EnergySystemModels/openSDUC/blob/c4cad6af2080956cd1e25a816ee4c5cfa03c8582/LICENSE).
No external upstream code or upstream input cases are copied; this PR
derives tables only from the already-present COMPASS files. Do not make a
separate guarantee about third-party data reuse rights.

## Raw file audit

| File suffix | Data records | Key / result |
|---|---:|---|
| Generation | 22 | Unique generator IDs, 11 thermal, 4 storage, 4 wind/solar, 3 other nonstorage |
| Parameter | 1 | ENSCost 3000 EUR/MWh; CO2Cost 125 EUR/tCO₂; TimeStep 1 h |
| Scenario | 4 | WS003 0.5, WS021 0.3, WS029 0.2, mean 0 |
| Duration | 672 | 168 populated unique Period/LoadLevel records, 504 padding records with both LoadLevel and Duration empty |
| Demand | 672 | 4 scenarios × 168 original hourly keys, no missing demand |
| OperatingReserve | 672 | Upward reserve 300 MW throughout; all 672 downward values blank |
| MaximumGeneration | 672 | Six asset profiles; 504 populated records per asset (three paths), 168 blank per asset in supplied mean |
| MinimumGeneration | 672 | Key columns only; no time-dependent asset overrides |
| MaximumStorage | 672 | Key columns only; no overrides |
| MinimumStorage | 672 | Key columns only; no overrides |
| EnergyInflows | 672 | StorageHydro/PumpedHydroOpen complete; RunOfRiver missing for all 168 supplied mean records |

All seven scenario-indexed tables share identical unique
(Period, Scenario, LoadLevel) key support. The three key-only override
tables have identical file contents, but different meanings; do not
interpret absence of columns as a physical bound of zero. The 168 valid
duration rows do not have conflicting duplicates; the repeated *blank*
rows account for the prior duplicate-key concern. Remove only the 504
rows with both time and duration blank. Reject any partially populated
duration row or any duplicate populated key. The preserved chronology
runs from 01-13 00:00:00+01:00 to 01-19 23:00:00+01:00 with one-hour
spacing. Assign stable n001–n168 while preserving original Period 2027 and
exact timezone-bearing load-level strings. No inferred calendar year,
investment year or conversion to a local machine timezone.

### Reference-case summary

| Metric | Value |
|---|---:|
| Original time levels | 168 h per path |
| Positive-probability scenarios | 3 |
| Rated generation capacity | 14,860 MW |
| Storage energy capacity | 8,550 MWh |
| Initial storage energy (four assets) | 4,320 MWh |
| Positive-scenario minimum demand | 2,505.694724 MW |
| Positive-scenario maximum demand | 4,412.374902 MW |

Rated power is not necessarily deliverable power or energy. Storage
inventories at the beginning of the raw seven-day horizon are provided;
there is no verified thermal commitment, previous output, residual minimum
on/off time or terminal inventory condition. The source has no buses,
lines, investment candidates, annual weights or asset-level geographic
mapping.

## Verified source conventions and proposed transformations

The exact field mapping is in [data_field_map_16g.csv](data_field_map_16g.csv).
Use common model names in [notation.csv](notation.csv). Raw units are
supported by the comparator column definitions; case-specific provenance
is still an author review item. No lecture-table GW/GWh assumption is
applied to already-MW raw power columns.

| Raw quantity | Canonical treatment |
|---|---|
| Generation maximum/minimum, available generation, demand, reserve, ramp | Raw MW or MW/h; no factor of 1000 |
| Initial/minimum/maximum storage | Raw GWh × 1000 → MWh |
| Natural inflow | Raw MW × physical interval h → MWh for storage; RunOfRiver retained separately in MW |
| Variable cost | FuelCost × LinearTerm + OMVariableCost + CO2Cost × CO2EmissionRate in EUR/MWh |
| Thermal no-load cost | FuelCost × ConstantTerm in EUR/h |
| Startup/shutdown | Raw million EUR × 1,000,000 → EUR/event |
| Efficiency | Raw round-trip value; allocate all loss to charge, discharge efficiency 1, as in the pinned upstream electrical-equivalent state convention |
| Solar sentinel | 546 positive available-output values smaller than 0.04412374902 MW become zero in the canonical profile; leave raw sentinel values untouched |

The threshold is 10^-5 times the maximum positive-scenario demand,
following the documented source convention for near-zero available
power. Do not apply it indiscriminately to other physical variables or
to explicit zeros. Upstream uses an exact raw zero in an optional
profile to mean no override and a small positive value to force zero;
all populated COMPASS source caps are strictly positive. The builder
rejects a new exact zero profile for review. Every provided cap is
at or below rated power; no clipping of an oversized input is needed.

The combustion cost arithmetic is explicit: CCGT_1 has fuel cost 22.5
EUR/Mcal, slope 1.75 Mcal/MWh, O&M 1.6 EUR/MWh and CO₂ rate 0.355
t/MWh at 125 EUR/t, yielding 85.35 EUR/MWh. Its no-load cost is 88.59375
EUR/h and startup cost 40,000 EUR/event. OtherNonRES has no recorded
fuel/O&M coefficient but has emissions of 0.4 t/MWh, hence its derived
marginal cost is 50 EUR/MWh. It is **not** classified as a committed
thermal unit; its technology label is kept. Nuclear/Gas define the
base thermal subset, Wind/Solar the explicitly variable renewable subset,
and positive maximum storage defines storage assets. OtherRES retains its
source category without assuming technology capability.

### Missing-value policy

| Item | Treatment and caveat |
|---|---|
| Missing cost components | Treat blank omitted optional fuel/O&M/emission/no-load/event components as zero as indicated by upstream fill convention; raw blanks remain inspectable in source and cost component columns |
| Thermal minimum output | Blank OCGT minimum → 0 MW, consistent with absent limit; thermal models only |
| Thermal minimum on/off hours | Blank gas entries → no minimum time (0 h), to review at UC development |
| Missing nuclear ramp rates | Leave blank/unspecified, **not** zero ramp; Chapter 3 must select and explain constraint handling |
| Missing downward reserve | Canonical required downward reserve 0 MW, consistent with upstream absent requirement; does not specify reserve capability or exclude later sensitivity |
| Storage minimum | Blank for all four storage assets → 0 MWh; explicit teaching lower bound |
| Storage charge | Blank for noncharging StorageHydro → 0 MW; no invented charging efficiency; discharge efficiency 1 on electrical-equivalent basis |
| Storage natural inflow | No natural inflow column for closed-loop pumped hydro or battery → 0 MWh; not a claim about a physical site |
| Unspecified terminal or initial thermal state | Keep absent; no artificially feasible commitment schedule or cyclic target imposed |
| Optional asset override files | No time-specific bounds; use validated rated/default policy as applicable |
| Missing required supplied mean profiles | Keep empty; do not fill from nameplate or silently interpolate |

## Supplied mean versus expected input data

The source scenario probabilities sum to one across WS003/WS021/WS029;
the supplied `mean` has probability zero. It is not a complete weighted
expected-input scenario:

| Field | Missing supplied mean records | Largest absolute difference where comparable |
|---|---:|---:|
| Demand | 0 | 0 MW |
| Upward reserve | 0 | 0 MW |
| Six variable-generation profiles | 1,008 total | Not comparable |
| RunOfRiver inflow rate | 168 | Not comparable |
| StorageHydro interval inflow | 0 | 109.24232145 MWh |
| PumpedHydroOpen interval inflow | 0 | 6.8680357159 MWh |

Both storage series differ on all 168 intervals. Preserve the supplied
mean row set and compute a **separately labeled** `expected_inputs` case
from the three positive paths after canonical unit/sentinel conversion.
No comparison row participates in expected stochastic cost. This provides
complete deterministic expected-input data for a future policy evaluation,
not a stochastic policy or verified VSS/EVPI result.

## Data deliverables and case variants

[Canonical data and run instructions](../examples/data/compass_16g/README.md)
define the shared schema, source hashes, generated outputs and regeneration
checks. The two ED CSVs include the same original assets, one chosen
original operating state (WS003, n019, 01-13 18:00+01:00), MW available capacity
and EUR/MWh variable cost. Storage is excluded from the initial ED-only
variant, and RunOfRiver is limited by its inflow and rated output. This
keeps the LP understandable without committing biomass/hydro/storage
semantics or giving storage free discharge energy. Nuclear minimum output,
thermal event costs, reserve and all intertemporal constraints are
intentionally not applied in ED. The hand merit-order result is a
sanity check, not evidence of Pyomo/JuMP numerical equivalence.

The explicit card for each future variant lives in
[variants.json](../examples/data/compass_16g/variants.json). The first 24
original hours of WS003 are proposed for UC, with the same time support
across all three paths for stochastic UC. These selections are not
solver-ready until chapter-specific operating assumptions and state
constraints are defined. Generation and transmission investments, annual
weights, topology and planning years remain unfilled; literal placeholders
are in metadata, not in materialized solver tables. No Chapter 10 method is
selected; its three case variants are deferred until after Chapter 11 and
author supplementary research.

## Acceptance evidence and open decisions

- Source hash checks and 168-hour contiguous support; unique original
  keys and complete positive paths.
- Deterministic regeneration of 14 generated files; exact arithmetic
  checks for power/cost/energy conversions and probability-weighted
  comparison data, ED capacity and independent cost.
- Reproducibility tests reject duplicate/partial time keys and raw-source
  changes. The ED benchmark is feasible by aggregate capacity; strict
  LP solver statuses and paired Julia/Python solutions are Step 7.
- The policy of field-specific defaults, expected-input construction, ED
  non-storage scope with RunOfRiver inflow limit, and retaining COMPASS
  as the value source were confirmed by Diego on 19 December 2026. Specific
  default values and the selected ED operating hour are documented
  implementation choices for review, not measured facts.
- Original COMPASS data lineage/reuse terms remain unresolved; identify
  provenance with authors rather than importing openSDUC values or
  asserting exact upstream replication.
- Future UC initial and terminal states, reserve eligibility, missing
  ramps, actual variant sizes and solver feasibility; Chapter 5 physical
  water representation; Chapter 6 annual weights/candidates; Chapter 8
  topology; Chapter 9 candidates; Chapter 11 year/rolling policies remain
  open. No new formulas, solvers or Quarto chapter contents are changed here.

## Chapter 3 follow-up (19 December 2026)

The approved 16G-UC teaching assumptions and derived files are recorded in
[uc_assumptions.json](../examples/data/compass_16g/uc_assumptions.json)
and [the derived case manifest](../examples/data/compass_16g/variants/16G-UC/manifest.json).
Both nuclear units begin online at minimum output with up-time obligations
satisfied; gas starts offline with down-time obligations satisfied. Gas-only
reserves use committed operating range and one-hour response. Each storage
unit returns to its initial inventory. Missing nuclear ramp rates remain
unspecified; no source or canonical value was changed. The original data
lineage/reuse and physical water-volume conversion remain unresolved.
Chapter-specific acceptance is recorded separately in
[chapter_03_review.md](chapter_03_review.md).
