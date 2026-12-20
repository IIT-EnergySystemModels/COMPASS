# Chapter 11.1 review: multi-year investment

## Scope and source evidence

- Extend the merged Chapter 6 GEP case (PR #16) only. PR #20 was merged at `75fd5f12624e75412d15e2b74ec39bdfa785f076`; preserve the Chapter 11.2/11.3 placeholders and Chapter 10 deferral. Use the original numbered chapter page and one existing include; both language examples are nested in 11.1.
- Primary lecture context: Andrés Ramos, *Generation Expansion Planning*, January 2024 (source F, pinned edition SHA-256 `10ae5bcc373007b58c48cae009b50d98fe4c4b2b23d853ef4ee5b249992f3240`), and *Stochastic Optimization* (source D, August 2025 cover / October 2024 slide footer, SHA-256 `4002e0d5363a0608347557373c79d81eaf4e815a5aef32b619a09f11f29f4ca2`). The latter's GEP slides (printed 11–15) illustrate common investment and scenario-dependent operation; its multistage section (printed 117–122) supplies information-stage context. The specific adaptive two-year scenario tree and results are original COMPASS derivations; no lecture figure or code copied.
- [openTEPES, pinned revision 7bc695e](https://github.com/IIT-EnergySystemModels/openTEPES/tree/7bc695ef0db117594638d0d9b4c0916c0f18a0d3), in addition to its published SoftwareX paper (DOI 10.1016/j.softx.2022.101070), [Input Data](https://opentepes.readthedocs.io/en/latest/InputData.html) (Period, Scenario, Stage), and [Mathematical Formulation](https://opentepes.readthedocs.io/en/latest/MathematicalFormulation.html) (discounted annual costs and persistence). The inspected input examples provide period weights, conditional probabilities and annual accounting conventions. They do not establish the adaptive demand-tree feature or results in this subsection.

| Case | Period/weight file blob | Scenario file blob | Parameter file blob | Observed configuration |
|---|---|---|---|---|
| `9n7y` | `62f318a3a9a1a0ccb902578c5124962662c08247` | `0e251cbd978df9e3c5beeb9fd4cfc0a1ac1a3ac5` | `d5a730c6868743acfe117fb5f2414baf572a7c75` | 2020–2050 in 5-year steps, weight 5 each, sc01 probability 1 per period, base 2020, discount 0 |
| `RTS-GMLC_6y` | `382ece6ddbc10119c0774ac23feb1f2339dd1976` | `2b05796a3c015dca940db5e2ab2be3b9293d213f` | `398ac6b4d31bc88a933dc7631fe7774c1974c651` | 2020–2045 in 5-year steps, weight 5 each, sc01 probability 1 per period, base 2020, discount 0.04 |

Paths are `openTEPES/cases/<case>/oT_Data_{Period,Scenario,Parameter,Option}_<case>.csv`. Both option files have blob `398c9676bd86e56840db1e941d664ff95844a3a4` and `IndBinGenInvest=0`. No upstream numerical result or source table is imported; candidate costs and capacities are inherited from the validated Chapter 6 overlay. The original COMPASS-data provenance/reuse review remains open as recorded previously.

## Assumptions and interpretation

Use all 18 non-storage existing generators and three candidate types from 16G-GEP; all 168 original hourly keys and 52 repeats per weather scenario. Demand and all non-weather availability are common weighted means matched by interval. Wind, solar, OtherRES and inflow-capped RunOfRiver (plus wind and solar candidate proxies) are varied by the inherited WS003/WS021/WS029 weather probabilities 0.5/0.3/0.2. No hydro reservoir or interannual water inventory, UC, ramp, reserve, storage or network restrictions. The stochastic profile preserves joint renewable/inflow variation across the original scenarios, while removing their associated demand variation to isolate long-run growth. The full distribution is a teaching assumption rather than an empirical distribution of future demand/weather.

Two one-year periods, 4% discount, 2%/22% year-two demand growth with equal probabilities; deterministic growth is 12%. These numerical choices are made for the illustration and are not attributed as forecasts. One original candidate block per technology may be added at each investment node/year, so stock can accumulate two blocks along a path. This explicit extension creates useful adaptive investment opportunities without replacing the original capacity or cost data. Charge the original annualized investment rate on installed **new** stock each year, discounted to year one, with no upfront CAPEX, retirement, terminal salvage or payments beyond the study. Year-two demand is known before that year's additional builds; operational weather is not. Weather is independent across years and from demand, and carries no operating state or history-dependent costs/budgets into future years. Therefore an optimal risk-neutral year-two policy exists indexed only by the revealed demand node and root capacity. A general multistage tree may require retaining much more history. Conditional scenario weights, marginal node probabilities and accounting time weights are applied once. A scenario's dispatch is independent across weighted hours.

## Independent numerical evidence

Independent enumeration of eight root additions and eight child additions for each node, conditional on parent stock; dispatch by merit order for each fixed stock and operating state. This gives an exact optimum for the restricted teaching MILP. The common-distribution policy evaluation fixes each plan's investment decisions (replicated across demand nodes if pathway-deterministic) and optimizes operations under the full uncertain distribution. The four own-model objectives use different modeled distributions, so the common test is the appropriate expected-cost/ENS comparison.

| Case | Own NPV (million EUR) | Own ENS (MWh) | Common NPV (million EUR) | Common ENS (MWh) | Pre-presolve variables |
|---|---:|---:|---:|---:|---:|
| det | 1373.691259 | 2481.880 | 2293.157200 | 251579.926 | 7446 |
| weather | 1660.564283 | 202.184 | 1705.179225 | 13148.888 | 22230 |
| pathway | 1398.460046 | 0 | 1851.746032 | 85678.265 | 11169 |
| both | 1688.303263 | 0 | 1688.303263 | 0 | 33345 |

All build selections use wind in first year and another wind block in year two; both weather-aware models install gas in year one. Full adaptive model adds a second gas block only on high growth. Pathway-only adds its first gas block only on high growth. The deterministic model never builds gas. Exact component costs and installed block counts are in `examples/validation/adv_i_reference_objectives.json`. The annual charges, conditional hours and probabilities are included exactly once; ENS is undiscounted. Price/availability values and growth scenarios are not real investment forecasts or adequacy conclusions.

Actual model dimensions, wall-clock build/solve times and both optimal results are exported by Pyomo and JuMP and rendered live. Separate one-time deterministic warm-up; preparation/reporting excluded; one HiGHS thread; zero relative MIP gap. The solve timer includes solver-interface overhead; timing is not a language ranking. The exact dimensions (including 6/6/9/9 binary decisions and 7440/22224/11160/33336 linear rows, excluding bounds/domains) are the reproducible size comparison. Fixture objective tolerance EUR 0.15 and primal tolerance 1e-5 MW.

## Acceptance

- [x] Predecessor and node-overlay hash check; four cases, matched conditional durations, expected input alignment, discounted stock charges and policy comparison tests.
- [x] Independent exact enumeration, common-distribution evaluation and objective fixture, chapter source parse, citations and executable Python cell syntax.
- [x] Notation register/map validation (152 names), workflow YAML parse.
- [ ] Actual locked Pyomo/HiGHS and JuMP/HiGHS suites, full primal and cost audits, paired objective comparison and measured timings via GitHub Actions.
- [ ] Clean baseline, input-change regression and restored Quarto render. Render checks specifically cover subsection 11.1 and do not claim completion of 11.2 or 11.3.
- [ ] Author review; rolling horizon and good modelling practices follow separately; Binder remains deferred to final book-wide review.
