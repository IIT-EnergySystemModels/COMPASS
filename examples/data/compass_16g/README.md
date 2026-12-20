# COMPASS-16G reference data (Step 6)

This directory is the shared, versioned input contract for the book's Python
and Julia examples. It is a reproducible normalization of the **existing
COMPASS `16g` case**, not a 16-bus network and not a replacement by the
current public openSDUC example. The 11 original files remain unchanged in
[Chapter 3](../../../chapters/03-unit-commitment/data). No solver is required
to reproduce the data.

Current source scope: 22 assets, including 11 thermal units and four
electrical-energy storage systems; 168 hourly intervals per scenario
(January 13–19, original time labels with +01:00 offset); positive-probability
scenarios WS003 (0.5), WS021 (0.3), WS029 (0.2). The source Period label is
2027, not necessarily the Gregorian year of those load records. Rated
generation power totals 14,860 MW and storage capacity 8,550 MWh under
the documented source unit interpretation. No network topology, annual
distribution, candidate investments or verified initial thermal states are
present.

See the [audit](../../../metadata/data_audit_16g.md) and
[field mapping](../../../metadata/data_field_map_16g.csv) for source evidence,
conversions and outstanding assumptions. This draft uses openSDUC's
documented raw input conventions as a comparator, not as proof of the
COMPASS case's original lineage.

## Reproduce and verify

From the repository root:

```bash
python examples/data/compass_16g/build_case.py --check
python examples/data/compass_16g/test_build_case.py
# Only when intentionally regenerating the checked-in derived tables:
python examples/data/compass_16g/build_case.py --write
```

The scripts use Python's standard library only. The generator verifies
all 11 source-file SHA-256 hashes and rejects changes pending a new audit.
It never changes the original CSVs, never downloads an upstream case,
and deterministically writes CSV/JSON using decimal arithmetic, UTF-8 and
LF line endings. The [source manifest](source_manifest.json) pins original
Git blobs, SHA-256 values and the public comparator commit. The generated
[data manifest](data_manifest.json) records schema/build/variant hashes and
each derived file hash. To modify source data intentionally, review the
audit, change the case version and source manifest together, then regenerate
and run tests. Do not edit a generated CSV by hand.

## Tables and schemas

The detailed machine-readable contract is [schema.json](schema.json).
All keys are stable; use explicit joins, not row position. An empty CSV
field signifies missing/not applicable, not 0. Field-specific defaults and
derived quantities are documented in the audit; preserve raw inputs and do
not blanket-fill missing values.

| Canonical file | Primary key / dimensions | Contents |
|---|---|---|
| [assets.csv](canonical/assets.csv) | g | 22 original asset IDs, technology and flags; rated power, thermal and storage parameters, marginal cost including CO₂, event and raw cost components |
| [intervals.csv](canonical/intervals.csv) | n | Stable n001–n168, original Period and LoadLevel string, physical duration (h) |
| [scenarios.csv](canonical/scenarios.csv) | sc | Three stochastic paths, incomplete supplied mean and separately derived expected inputs |
| [system.csv](canonical/system.csv) | singleton | Unserved-energy penalty, CO₂ price and original time step |
| [demand.csv](canonical/demand.csv) | sc,n | pDemand (MW) |
| [reserves.csv](canonical/reserves.csv) | sc,n | pOperReserveUp and pOperReserveDw (MW) |
| [maximum_output.csv](canonical/maximum_output.csv) | sc,n; asset-specific columns | Six profiled assets' available pMaxOutput (MW); not all assets have a profile |
| [storage_inflows.csv](canonical/storage_inflows.csv) | sc,n; storage asset columns | Interval pEnergyInflow (MWh), integrated once from source MW |
| [run_of_river.csv](canonical/run_of_river.csv) | sc,n | Original RunOfRiver inflow rate (MW), separate from stored energy |

Each scenario/time table contains 840 rows: 4 × 168 original key pairs,
plus 168 derived deterministic expected-input rows. The source has 672
original pairs. The supplied mean is incomplete and is retained as a
diagnostic only. Do not substitute a rated-capacity fallback for its
missing required profiles or impute missing runoff.

For the wide maximum-output and storage-inflow tables, each asset column
is a stable ID, all cells share the parameter and unit in the schema.
Map cell values into `pMaxOutput[sc,n,g]` or `pEnergyInflow[sc,n,e]`
in **both** model languages. Assets without an output-profile column
may use their rated power when the formulation permits. Run-of-river
availability must also use the separately documented inflow rate in ED.
Storage energy/capability constraints must additionally bound discharge;
rated power alone does not imply available energy. No thermal or reserve
eligibility state is inferred from a zero cost.

### Scenario comparison

The original zero-probability `mean` has complete demand, but lacks all six
available-generation profiles and RunOfRiver inflows. The StorageHydro and
PumpedHydroOpen inflows are not the weighted means. A separate deterministic
`expected_inputs` case is derived by weighting each complete canonical
profile by 0.5/0.3/0.2. It has probability 0 in the scenario register to
prevent accidental use in the stochastic distribution; when deliberately
used as a deterministic model, do **not** multiply cost by zero. Same for
a deterministic selection of an original positive-probability scenario:
it is conditional, not probability-weighted. Do not interpret expected
inputs as a feasible stochastic policy; Chapter 4 must fix the appropriate
first-stage decisions and evaluate them against the original paths.

## Materialized pilot variant: 16G-ED

The [variant registry](variants.json) records every distinct case ID referred
to by the plan (15), its predecessor, selection, constraints, necessary
extensions and readiness. **16G-ED, 16G-UC, 16G-STO and 16G-HYD are materialized.** It uses
scenario WS003, original January 13 18:00+01:00 (n019) and all 18 non-storage
assets, without thermal commitment/minimum-output constraints, ramping,
reserves, unmet demand or network. RunOfRiver is capped by its inflow rate
and rated power; output of the six profiled assets respects the canonical
available cap; other available limits use nameplate power. This interval
has a mix of wind, solar, run-of-river, nuclear, other generation and gas,
including a partially dispatched gas unit in the simple merit order.
Excluding all four storage assets avoids implicitly assuming energy is
available at no intertemporal cost. Chapter 3 adds storage and state.

Both languages must read the same files:

- [generators.csv](variants/16G-ED/generators.csv): g, technology, pMaxOutput
  (MW), pVariableCost (EUR/MWh).
- [demand.csv](variants/16G-ED/demand.csv): sc, n, pDemand (MW), pDuration (h).
- [manifest.json](variants/16G-ED/manifest.json): original selection and
  independent capacity/cost arithmetic as a reference for Step 7, not
  solver results.

The base interval is one hour. The half-hour exercise changes only pDuration;
the infeasible-demand exercise sets demand to summed available capacity + 1 MW.
These are declarative sensitivity changes, not duplicated case files. Step 7
will validate both actual solver implementations, status handling and objective
reconstruction. Do not mistake the exact-arithmetic benchmark for a solver run.

## Materialized Chapter 3 variant: 16G-UC

The independently generated [16G-UC variant](variants/16G-UC) selects the
first 24 original hourly intervals of WS003, all 22 assets, the scenario's
availability, demand, energy inflows and reserve requirements. The
[author-approved assumptions](uc_assumptions.json) record initial thermal
states, gas-only reserve eligibility, a one-hour activation time and
per-asset terminal storage equal to initial storage. Missing nuclear ramp
rates remain blank; the model omits those rows. Maximum-capacity event
ramping and the spillage bound are explicitly simplified teaching rules.
The materialized files also contain a no-reserve case (only requirements
changed) and a clearly labeled synthetic four-hour hand calculation.

Reproduce or check this derived case independently:

```bash
python examples/data/compass_16g/build_uc_case.py --write
python examples/data/compass_16g/build_uc_case.py --check
```

The UC manifest hashes every canonical CSV, the assumptions, builder and
derived tables. Both implementations use the same three tables and
export model coefficients and solutions. See the [Chapter 3 review
record](../../../metadata/chapter_03_review.md) for validation and
limitations. The ED files and canonical input tables remain unchanged.

## Materialized Chapter 4 variant: 16G-STO

The [16G-STO variant](variants/16G-STO) retains the Chapter 3 asset data,
initial and terminal conditions, and 24-hour window. The original WS003,
WS021 and WS029 paths use probabilities 0.5, 0.3 and 0.2. The complete
derived `expected_inputs` comparator uses probability-weighted inputs,
not the incomplete supplied `mean`. Neither is an additional path.
A separate `reweighted` distribution (0.2, 0.3, 0.5) evaluates the same
original RP commitment policy without modifying the original paths.

The three original tables retain the UC schema; `case_id` identifies a
path or the expected-input comparator, and `probabilities.csv` contains
only the actual paths. Both languages read the same data. The manifest
hashes the canonical data and Chapter 3 inputs as well as the derived
files, and records the two-stage information assumptions.

```bash
python examples/data/compass_16g/build_sto_case.py --write
python examples/data/compass_16g/build_sto_case.py --check
```

See [Chapter 4 review](../../../metadata/chapter_04_review.md) for the
independent reference, policy evaluation, and limits.

## Materialized Chapter 5 variant: 16G-HYD

The [16G-HYD variant](variants/16G-HYD) selects all 168 original hourly
intervals and all 22 reference assets. Both languages read canonical
tables directly and the same compact cases, stages and synthetic reservoir
tables. The root uses WS029 on hours 1–24; at hour 25 each original positive
probability continuation is revealed. These weights are teaching assumptions
rather than estimated conditional probabilities. The perfect-information
case uses the identical hybrid paths and removes the shared root decision.

The continuous LP retains electrical-equivalent storage and source inflows.
The cyclic, free-hydro and extra-initial cases change only documented
boundary conditions. The physical-cyclic case replaces StorageHydro's
energy state by one explicitly synthetic physical reservoir with 250
MWh/hm3 conversion, 2.68 hm3 initial/terminal volume, and 5 hm3 capacity.
No measured head, reservoir geometry or basin routing is inferred. The
remaining storage assets stay electrical-equivalent. All raw and canonical
data remain unchanged.

```bash
python examples/data/compass_16g/build_hyd_case.py --write
python examples/data/compass_16g/build_hyd_case.py --check
```

See [Chapter 5 review](../../../metadata/chapter_05_review.md) for case
definition, source locators, independent objectives, water value and checks.

## 16G-GEP

The [16G-GEP variant](variants/16G-GEP) materializes the 18 non-storage assets
and 504 conditional operating states from the canonical data, and adds
three explicitly synthetic project blocks. Candidate annualized cost rates
are derived from three specific openTEPES example rows, recorded in
`candidates.csv` and the manifest with source blob identifiers. The
openSDUC upstream case was checked but never substitutes the book's
canonical operating inputs. Use 52 weeks (8736 hours) within each scenario
and multiply operating costs by scenario probabilities. Storage and
commitment are excluded to isolate the investment/dispatch coupling.

```bash
python examples/data/compass_16g/build_gep_case.py --check
```

See [Chapter 6 review](../../../metadata/chapter_06_review.md) for assumptions,
independent enumeration and relaxed LP results.

## Chapter 7: same generation expansion case, alternative solution methods

16G-BND, 16G-LGR, 16G-CG and 16G-SDDP all reference the existing
`variants/16G-GEP` data without copying or changing it. Mono/multicut
Benders use the original LP recourse and binary/LP build masters.
Column generation and LR use continuous scenario copies, then exact
branching on the original common build. The illustrated SDDP splits the
168-state paths at state 84, preserving original probabilities, operating
weights, availability and one investment decision. See
[Chapter 7 review](../../../metadata/chapter_07_review.md).

## 16G-NET

The [network overlay](variants/16G-NET) retains the original 16G-ED generator
and demand tables, which are read directly at run time. It adds three
synthetic buses, load shares, asset-bus links, three lines, ratings,
reactances and a base/reference configuration. No real world geographic
mapping is implied. The assumptions and materialization command are:

```bash
python examples/data/compass_16g/build_net_case.py --write
python examples/data/compass_16g/build_net_case.py --check
```

The manifest records the source ED and generated overlay hashes. The
seven matched teaching LPs change only their network relations, AB rating
sensitivity, or preventive line-outage limits. Read
[Chapter 8 review](../../../metadata/chapter_08_review.md) for the checks
and limitations.

## Later cases

Other variants are `planned_blocked` until their inputs and assumptions have
been resolved.  Later cases reuse the same original asset/time identities.
Candidate costs and annual weights have been selected for 16G-GEP only. The 16G-NET synthetic topology is reused by 16G-TEP with three candidate circuits; additional years remain unselected. The Chapter 5 physical reservoir is explicitly synthetic. Chapter 10 has
three reserved variants with no method selected; complete Chapter 11 first
and obtain the authors' supplementary research.

### Readiness and provenance

The raw inputs already reside in COMPASS, which has a root Apache-2.0 license.
Current openSDUC files are differently keyed and populated and none of the
11 matching filenames is byte-identical. The upstream repository has an
AGPL-3.0 root license. No upstream source code or upstream dataset is
redistributed or imported by this builder. The original history and any
data-specific attribution/reuse terms of the COMPASS inputs remain an
author review item before claims about external reuse rights. Diego confirmed the authoritative case, documented field-specific defaults,
ED storage exclusion/RunOfRiver cap, and separate derived expected-input
case on 19 December 2026. Specific defaults and the original operating-hour
selection remain documented implementation choices for review; see the audit.

The schema and file equality checks do not establish UC feasibility,
investment adequacy, exact upstream replication or Julia/Pyomo numerical
parity. These are separate chapter and implementation gates.


## 16G-TEP

The [TEP overlay](variants/16G-TEP) preserves the 16G-NET and 16G-GEP
inputs and fixes the GEP generation portfolio. Three synthetic parallel
AC circuits use annual cost-only proxies from the pinned openTEPES NG2030
case, derived in `build_tep_case.py` from the recorded overnight costs and
fixed charge rate. Source circuit identities and nontransferred fields
are recorded in `transmission_assumptions.json`. The data manifest hashes
all consumed predecessor inputs and generated overlay tables.

```bash
python examples/data/compass_16g/build_tep_case.py --check
```

See [Chapter 9 review](../../../metadata/chapter_09_review.md) for the
source audit and limitations.

### 16G-ADV-I (Chapter 11, multi-year investment)

The two-year overlay in `variants/16G-ADV-I/` references unchanged 16G-GEP asset, scenario, state and availability inputs by SHA-256. `nodes.csv` defines the four decision structures and marginal node probabilities; `weather_assets.csv` identifies assets whose availability changes by weather. Both language loaders compute matched expected demand and availability from the original positive-probability GEP inputs. One original candidate block per technology can be added at each investment node; additions carry into year two. Annual charges apply to installed new stock and the 4% discount to year-two costs. Demand scale, pathway probabilities, independent yearly weather and the extra second-year block opportunity are teaching assumptions. Run `python examples/data/compass_16g/build_adv_i_case.py --check`, then the paired scripts and `examples/validation/adv_i_reference.py` as documented in the subsection. Other Chapter 11 variants and Chapter 10 remain planned/deferred.
