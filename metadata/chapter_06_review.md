# Chapter 6 review: generation expansion planning

## Scope and sources
- Ramos, January 2024, *Generation Expansion Planning*, PDF pp. 4, 7–18,
  29, 46–58 (source F; SHA-256
  10ae5bcc373007b58c48cae009b50d98fe4c4b2b23d853ef4ee5b249992f3240).
  Preserve the chapter, Description/Formulation sections and unlinked
  Python/Julia section files; complete and include those files. Use the
  literature in the established reference register (Conejo et al., 2016;
  Koltsaklis and Dagoumas, 2018; Ramos et al., 1989).
- New reference: Ramos, Quispe, Lumbreras (2022), [OpenTEPES](https://doi.org/10.1016/j.softx.2022.101070),
  SoftwareX 18, 101070. Published article lists Erik Quispe (institutional
  listing uses Erik F. Álvarez). Reference for the general investment
  and operation hierarchy, not the source of calculated COMPASS results.
- Directly inspected the openTEPES [9n7y generation CSV](https://github.com/IIT-EnergySystemModels/openTEPES/blob/7bc695ef0db117594638d0d9b4c0916c0f18a0d3/openTEPES/cases/9n7y/oT_Data_Generation_9n7y.csv)
  (blob 15b0cb1f30f4b6bcdebfbea448af78868fdc636e) and [RTS-GMLC_6y generation CSV](https://github.com/IIT-EnergySystemModels/openTEPES/blob/7bc695ef0db117594638d0d9b4c0916c0f18a0d3/openTEPES/cases/RTS-GMLC_6y/oT_Data_Generation_RTS-GMLC_6y.csv)
  (blob ab2b2e0337fad9024b31ed2dd61e8124edc064fe).
  The [Input Data documentation](https://opentepes.readthedocs.io/en/latest/InputData.html)
  defines FixedInvestmentCost as whole-project million EUR and FixedChargeRate
  as annualizing fraction. Selected source rows and arithmetic:
  - 309_WIND_1_NEW: 148.3 M EUR × 0.075 / 148.3 MW = 75,000 EUR/MW/year.
  - SolarPV_2: 3000 M EUR × 0.08 / 2000 MW = 120,000 EUR/MW/year.
  - 101_CT_1_NEW: 30 M EUR × 0.075 / 55 MW = 40,909.090909 EUR/MW/year;
    deterministic availability 0.966 as present in the source row.
  - The 9n7y solar candidate is divisible in the source example, while the
    COMPASS base block convention is a teaching assumption and the relaxed
    study allows partial capacity. Only selected numerical fields are used,
    no upstream model code or full external case imported.
- Upstream [openSDUC 16g generation table](https://github.com/IIT-EnergySystemModels/openSDUC/blob/c4cad6af2080956cd1e25a816ee4c5cfa03c8582/openSDUC/16g/oUC_Data_Generation_16g.csv)
  (blob cd01cdf02d1d01e79f2fafcb901aead773ab6b13) has 18 rows
  (e.g. nuclear 350 MW each) compared with the reviewed COMPASS 22 rows
  (nuclear 250 MW each). Earlier audit established that the 11 matching
  source files differ. Use canonical COMPASS inputs only for operations.
- The 52-week accounting convention comes from openTEPES docs,
  not a verified annual observation. Source candidate costs are model
  inputs, not contemporary market quotes: no common price year, location,
  or real-project design inferred. Reuse/attribution review remains open
  for the original COMPASS inputs; the extension is original code and
  derived numeric inputs, not a redistributed third-party dataset.

## Decisions made for this chapter

Use all three positive scenario paths, weight each by its original
probability and each hour by 52 repeats (8736 h conditional). Peak variant
reweights only each path's maximum gross demand state to 520 repeats and
shares remaining 8216 repeats among 167 states. Gross peak may differ
from a scarcity hour. No calendar-year or weather-representativeness
claim. Existing 18 non-storage assets unchanged; omit the four storage
assets to avoid unconstrained energy creation in independent states.
Run-of-river capped by hourly inflow and nameplate; all other availability
from the audited canonical maximum output or rating. Investment choices
shared across scenarios, continuous dispatch and bounded shortage. No
commitment, ramp, reserve, network or explicit carbon cap; canonical
variable costs already include the audited CO2 cost. No existing fixed
costs, retirement or separately charged annual FOM. NewWind, NewSolar and
NewOCGT block sizes (1200, 600, 1000 MW) are chosen teaching limits; the
candidate cost per MW is scaled linearly, VRE profiles use original
WindFarm_1 and SolarPV_1 per-unit profiles, and gas marginal cost uses
OCGT_1. These choices generate a meaningful binary-versus-relaxed example;
not a statement of economically realistic indivisible project size.

## Independent evidence

Eight portfolios enumerated using a merit-order dispatch in every
state with the canonical EUR 3000/MWh penalty. The divisible-capacity
LP was independently assembled and solved using SciPy linprog/HiGHS.
Reference fixture records capacity and all component costs.
No-build cost EUR 1,074,507,285.447535; base EUR 772,400,281.643661;
relaxed EUR 754,944,501.065131; peak EUR 803,710,408.675840.
Base builds 1200 MW wind and 1000 MW OCGT; no solar. It has zero
shortage in modeled states. Relaxed gas capacity is 565.964922 MW,
shortage 103.861011 expected MWh. The same binary portfolio is optimal
with the peak weight sensitivity. No-build shortage 80,187.169646
expected MWh. All annual costs reflect the modeled 8736 h accounting,
not forecasts. Exact component costs are reconciled in
`examples/validation/gep_reference_objectives.json`.

## Verification
- Build/check the case from canonical inputs; hash coverage in manifest.
- Recompute all binary portfolios and the relaxed LP reference, validate
  all exported state balances, build bounds and integrality, availability
  constraints, shortage limits and annual costs against the reference.
  Multiple optimal dispatches need not match.
- CI independently runs Pyomo and JuMP, validates and compares against
  the independent objectives, and renders both executable examples.
  The audit is primal/optimal objective validation, not an exhaustive
  coefficient snapshot comparison. No Binder change; defer to final
  review according to the established plan.
- No changes to earlier chapters or raw/canonical/ED/UC/STO/HYD data.
  New notation entries for generation build fraction and block relation;
  activate already reserved single-year expansion names.
