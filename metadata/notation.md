# COMPASS model vocabulary — Step 4

## Decisions and scope

Confirmed by the authors on 19 December 2026:

- Common electrical and monetary units: MW, MWh, h and EUR (€ in prose).
- Binary commitment, startup and shutdown are indexed by thermal units only
  in the base UC model; storage and variable renewables have separate constraints.
- Reference case: the existing `16g` dataset, not a 16-bus system. No raw data
  or model behavior is changed by this step. Chapter 8 selects the network size.
- Chapter 10 is developed last, after Chapter 11, with supplementary research
  provided by the authors. No new Chapter 10 method-specific names are assigned here.

Chapter 1's [computer implementation section](../chapters/01-introduction/03-computer-implementation.qmd)
is the authority for naming rules. Source B, Andrés Ramos,
[Good Optimization Modeling Practices with Pyomo](https://pascua.iit.comillas.edu/aramos/simio/transpa/s_GoodOptimizationModelingPracticesPyomo.pdf)
(May 2026, PDF p. 16; `ramos2026PyomoPractices`), informs those rules.
Source C, the existing UC draft and both existing dispatch modules inform
the core notation. Source identifiers refer to [lecture_sources.csv](lecture_sources.csv);
the corresponding citations and additional references are in [reference_register.csv](reference_register.csv).
Names for later chapters are editorial proposals, not claims that Ramos uses
those exact identifiers or that their complete formulations have been verified.
Check the chapter source and model when finalizing each reserved concept.

## Using the dictionary

- [notation.csv](notation.csv): the authoritative machine-readable vocabulary.
  `identifier` is the exact case-sensitive model component name; `symbol` is
  a LaTeX-like mathematical stem for sets, parameters and variables (omit
  dollar delimiters); objective/constraint symbols are descriptive labels.
  `indices` is a semicolon-separated base index signature, or `-` for scalar
  or no independent indexing. For subsets it identifies the parent set.
  `domain` describes valid values or relation. `unit` uses ASCII EUR,
  hm3 (10^6 m³), 1 (dimensionless), p.u., etc.
- `first_chapter` and `chapters` indicate planned introduction and possible reuse;
  these are not assertions that the present draft implements each entry.
  `core` defines shared vocabulary; `proposed` is reserved for later
  chapter-specific decisions and can be revised with a documented reason.
  Only include the rows actually used in a final chapter, and supply all
  required indices. Additional concepts go in this one dictionary first.
- [notation_chapter_map.csv](notation_chapter_map.csv) is generated from
  the dictionary. It marks introductions versus reused vocabulary, with
  chapter context; the map is not a complete model specification.
- [notation_migration.csv](notation_migration.csv) traces current names and
  their proposed canonical equivalents, with transformation or review notes.
- [uc_dimensional_review.csv](uc_dimensional_review.csv) is the Chapter 3
  formulation backlog. It is an audit, not a corrected model.
- Run `python metadata/validate_notation.py` from the repository root to
  validate the dictionary, map and audit registers. Run
  `python metadata/validate_notation.py --write-map` after approved edits.
  To extract a chapter's planned vocabulary:
  `python metadata/validate_notation.py --chapter 03`.

### Index convention

Use year, scenario, operating interval, then asset or network element:
`y,sc,n,g` (thermal `t`, storage `e`, reservoir `r`, bus `b`, line `l`
or their subsets as appropriate). The dictionary gives default indices for the
earliest formulation. Add only axes that carry actual information; do not
duplicate scalars or known first-stage decisions across scenarios unnecessarily.
For instance:

| Model | Demand | Total generator output | Power balance |
|---|---|---|---|
| ED (one interval retained) | pDemand[n] | vOutput[n,g] | eBalance[n] |
| UC (ordered intervals) | pDemand[n] | vOutput[n,g] | eBalance[n] |
| Stochastic UC | pDemand[sc,n] if scenario dependent | vOutput[sc,n,g] | eBalance[sc,n] |
| Network DC dispatch | pDemand[n,b] | vOutput[n,g] | eBalance[n,b] |
| Multi-year stochastic network | pDemand[y,sc,n,b] | vOutput[y,sc,n,g] | eBalance[y,sc,n,b] |

A deterministic parameter can remain indexed by `n` even in a stochastic model.
Here a first-stage commitment decision can be `vCommitment[n,t]` while
recourse dispatch is `vOutput[sc,n,g]`. If commitments themselves are
scenario copies, enforce nonanticipativity at each relevant information set,
not across all scenarios after revelation. In the network, sum asset output
over the relevant bus mapping; don't add a duplicate bus dimension to each
uniquely located generator. A decomposition cut uses its iteration index `k`;
a rolling-horizon window `w` is usually external to the optimization model.
First use of `b,l,y,k,w` is planned, not a commitment to a particular topology,
algorithm or financial convention.

Use meaningful sets, e.g. `t ⊆ g`, `e ⊆ g`, `gu ⊆ g` and `gd ⊆ g`.
Do not assume all non-renewable assets are committed or infer reserve
eligibility from a zero variable cost. For a thermal-only reserve example,
define gu and gd as eligible thermal subsets and use zero contribution from
ineligible assets without creating their reserve variables. Storage provision,
when introduced, needs its own energy and charge/discharge capability limits.

Exact model identifiers are shared in Julia/JuMP and Python/Pyomo even if
ordinary helper functions and local variables use snake_case in their respective
language conventions. The mathematical stem for above-minimum power is
`p` (legacy UC); do not confuse it with the parameter code prefix.
If one physical quantity changes meaning, assign a new name: power shortage
`vUnservedPower` (MW), for instance, is not energy not served (MWh), which
is derived in result reporting. Model objectives and equations share the
`e` prefix; the objective `eTotalCost` is the modeled total monetary amount,
not the separate reporting helper `total_cost`. Julia's objective can use a
named expression followed by an objective declaration so the named component
is traceable even without a named objective API. No requirement to rename
unrelated language helpers or file paths.

For chapters with multiple equations of the same concept, distinguish unique
Quarto anchors by chapter/topic, e.g. `eq-ed-balance`, `eq-uc-balance`,
`eq-net-balance`; do not reuse a label just because the code identifier is
the same. For variable bounds a documented bound can implement eMaxOutput
without adding a redundant row. Where a code representation differs (e.g.
multiple internal rows implementing a two-sided bound), record the mapping.

## Units and physical conventions

| Quantity | Canonical units | Treatment |
|---|---|---|
| Power, demand, generation, charge, flow, reserve, power capacity | MW | No duration in power balance or reserve requirement |
| Energy, storage inventory, interval storage inflow/spillage | MWh | Power × physical duration; interval energies not multiplied twice |
| Duration and elapsed on/off times | h | Predecessor and windows determined by chronology |
| Variable/shortage cost | EUR/MWh | Multiply by power and duration |
| No-load cost | EUR/h | Multiply by commitment and duration |
| Startup/shutdown cost | EUR/event | Multiply by event indicator once, not duration |
| Ramping | MW/h | Multiply by elapsed hours between modeled points |
| Efficiency, probability, availability, time frequency | 1 | Efficiency products and probability sums checked separately |
| Generation investment and annual fixed O&M | EUR/MW/year or EUR/MW upfront | Different parameters; avoid double counting |
| Line investment | EUR/circuit/year or EUR/circuit upfront | Different parameters; align accounting horizon |
| Physical hydro volume (if selected) | hm3 | MWh/hm3 conversion only if physical-volume model is implemented |
| Network reactance, voltage angle, power base | p.u., rad, MVA | DC convention F = SBASE*(theta_from-theta_to)/X |

If original units are independently verified as GW, GWh or million euros,
multiply values by 1,000, 1,000 or 1,000,000 respectively to obtain canonical
units. Do **not** apply these factors to existing 16g CSVs based on UC table
labels: the raw metadata and upstream preprocessing have to be checked first.
Record input column, unit, conversion, missing-value policy, and provenance
during Steps 6–7. Demand and capacity magnitudes alone do not prove units.
No efficiencies are inferred from a lone round-trip value; document the split
and storage-side convention from source evidence or an explicit teaching-case
assumption. When using electrical-equivalent storage, at interval end:

`i[n,e] = i[prev(n),e] + EI[n,e] + DUR[n]*(ETA_c[e]*gc[n,e] - gp[n,e]/ETA_d[e]) - s[n,e]`.

Here EI and s are interval MWh, and gp/gc are electrical MW.
If upstream inflow is an average power rate, integrate once in preprocessing.
Keep volume and electrical-equivalent state representations mutually exclusive
for the same reservoir unless a precisely defined conversion links them.

For a linear DC network, positive flow goes from the stated origin to destination
and uses a common p.u. base. Flows are signed; other nonnegative variables are
positive magnitudes. Power balance is generation minus charging plus unserved
power plus net imports equals demand. For raw duals of an unweighted MW balance,
the dimension is EUR/MW of interval balance; a marginal energy price per MWh
requires division by physical duration and, where applicable, the objective's
weight/probability, with the sign determined by the solver's row convention.
A Lagrangian multiplier is not automatically a market price.

Time frequency, scenario probability and physical duration are separate:
represented energy is sum of MW × h × frequency, and expected cost weights
scenario costs by probability. A single representative operating state does
not establish a physically valid chronological transition count. For year
aggregation specify dates and discounts; time frequency does not count years.
Investment cost parameters with annual and upfront cash-flow bases are deliberately
distinct. Select the convention in Chapter 6 and verify consistent multi-year
timing in Chapter 11.

### Unit regression examples

- 100 MW × 0.5 h × 50 EUR/MWh = EUR 2,500; the same output in 1 h costs EUR 5,000.
- Rate 20 MW/h over 0.5 h gives 10 MW, independent of the interval identifier.
- A EUR 300 startup event costs EUR 300 in either interval length.
- 10 MW charge over 0.5 h, efficiency 0.9, adds 4.5 MWh (not 9 MWh).
- 50 MW output for 0.5 h represented three times yields 75 MWh; probability
  of 0.4 yields 30 MWh of expected represented energy, not a 0.2-hour step.

The validator executes these simple checks; they are not solver regressions.

## Migration and acceptance

1. Review the proposed later-chapter vocabulary only when that chapter is
   developed. Use the chapter map as a starting point, not a mandate to add
   unused parameters, scenarios, network branches or constraints.
2. Preserve all source files and current runnable implementations in this PR.
   During Step 7, make ED the first end-to-end migration of data, symbols,
   Python, Julia, unit tests and rendered text. The existing examples assume
   an implicit one-hour period and do not currently use the 16g inputs.
3. When developing Chapter 3, resolve every row in the dimensional-review
   register, and check formula-to-code agreement against the selected
   formulation and original sources. Do not silently replace the strong
   formulation merely to fix dimensions. Validate equal-minimum/maximum,
   zero ramp, empty subset, initial/terminal state, half-hour and one-hour cases.
4. Confirm paired results using common inputs, explicit duration, comparable
   solver statuses, objective reconstruction and residual tolerances.
5. Run full Quarto render and paired tests when code migration occurs. The
   present step checks vocabulary, source traceability and metadata generation,
   not full book execution or mathematical validity of unfinished chapters.
