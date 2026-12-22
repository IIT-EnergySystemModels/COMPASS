# COMPASS editorial scope and repository baseline

**Historical planning baseline.** For the current, complete chapter and citation inventory, see [book_source_inventory.csv](book_source_inventory.csv), [book_reference_map.csv](book_reference_map.csv) and the [master plan](COMPASS_consolidation_plan.md).

Step 1 of the consolidation plan · 19 December 2026 · Reference case confirmed

**Scope:** Preserve the existing book structure. This register describes the intended content of each current section so that subsequent source collection, writing, implementation and review have explicit destinations.

**Repository baseline:** [`4691703`](https://github.com/IIT-EnergySystemModels/COMPASS/tree/4691703c6112feda99bb6e298cdf0f0ba1dc63d7) on `main`. The [Quarto configuration](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/_quarto.yml), the 15 page entries it lists and all 28 included section files were inspected at that commit. The baseline counts refer to included files, so a section with multiple Markdown subheadings counts once.

**Companion inventory:** [section_inventory.csv](section_inventory.csv) contains exactly one row per included file, in Quarto order. The rows identify the destination path and parent page, learning objective, prerequisite section IDs, lecture and reference candidates, notation concepts, case ID, implementation scope, reviewer, verification status and exact Git blob SHA. The source and notation fields are proposals for the next steps. Reviewers are intentionally unassigned.

## 1. Scope to preserve

| Page as configured | Current repository path | Included sections | Placeholders | Existing drafts |
|---|---|---:|---:|---:|
| Landing page | [`index.qmd`](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/index.qmd) | 0 | 0 | 0 |
| Introduction | [`chapters/01-introduction/index.qmd`](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/01-introduction/index.qmd) | 3 | 2 | 1 |
| Economic Dispatch | [`chapters/02-economic-dispatch/index.qmd`](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/02-economic-dispatch/index.qmd) | 2 | 2 | 0 |
| Economic Dispatch - Examples in Python | [`chapters/02-economic-dispatch/index-examples-in-python.qmd`](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/02-economic-dispatch/index-examples-in-python.qmd) | 1 | 0 | 1 |
| Economic Dispatch - Examples in Julia | [`chapters/02-economic-dispatch/index-examples-in-julia.qmd`](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/02-economic-dispatch/index-examples-in-julia.qmd) | 1 | 0 | 1 |
| Unit Commitment | [`chapters/03-unit-commitment/index.qmd`](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/03-unit-commitment/index.qmd) | 2 | 1 | 1 |
| Stochastic Optimisation | [`chapters/04-stochastic-optimisation/index.qmd`](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/04-stochastic-optimisation/index.qmd) | 2 | 2 | 0 |
| Hydrothermal Scheduling | [`chapters/05-hydrothermal-scheduling/index.qmd`](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/05-hydrothermal-scheduling/index.qmd) | 2 | 2 | 0 |
| Generation Expansion Planning | [`chapters/06-generation-expansion-planning/index.qmd`](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/06-generation-expansion-planning/index.qmd) | 2 | 2 | 0 |
| Decomposition Methods | [`chapters/07-decomposition-methods/index.qmd`](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/07-decomposition-methods/index.qmd) | 2 | 2 | 0 |
| Network-constrained Models | [`chapters/08-network-constrained/index.qmd`](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/08-network-constrained/index.qmd) | 3 | 3 | 0 |
| Transmission Expansion Planning | [`chapters/09-transmission-expansion-planning/index.qmd`](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/09-transmission-expansion-planning/index.qmd) | 2 | 2 | 0 |
| Aggregation Methods | [`chapters/10-trade-off-modelling/index.qmd`](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/10-trade-off-modelling/index.qmd) | 3 | 3 | 0 |
| Advanced Topics | [`chapters/11-advanced-topics/index.qmd`](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/11-advanced-topics/index.qmd) | 3 | 3 | 0 |
| References | [`chapters/references.qmd`](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/references.qmd) | 0 | 0 | 0 |
| **Total** | **15 configured pages** | **28** | **24** | **4** |

The eleven numbered chapters are fixed. The landing page, the two unnumbered dispatch example pages and References are also retained. Chapter 10 is **Aggregation Methods** and its existing directory is `10-trade-off-modelling`. The folder and the title stay as they are. The development order is Chapters 1–9, 11, then 10 (author decision, 19 December 2026). Chapter 10 will receive supplementary research at that final chapter-development milestone. Its Step 2 sources and gaps remain recorded; do not verify Chapter 10-only references or choose aggregation methods in Step 3. The published chapter order and all topics remain unchanged.

- Preserve each current section topic. Existing detailed content remains subject to technical review, correction and attribution.
- Add motivations, use cases, challenges, exercises, symbols and supporting examples within these topics. Chapters 7, 10 and 11 introduce their purpose in the chapter introduction and within each existing topic.
- In later steps, preserve the numbered table of contents when adding any supporting example pages. Every addition has an existing numbered chapter or subsection as parent.
- Keep both language implementations equivalent in mathematical problem, inputs and reported quantities. Preserve Pyomo, JuMP and HiGHS as the current toolchain unless a later technical decision changes it. Every teaching example uses a documented variation of COMPASS-16G.
- Any real-world facts, performance claims or original formulations require source verification. The reference dataset is confirmed. Specific variants, selections, network size and new parameters remain design proposals until the data and formulations are audited.

## 2. Chapter learning sequence and case allocation

The example case IDs in the inventory identify controlled variations of the single COMPASS-16G reference dataset. When two rows share a variant ID, they describe different learning tasks using that variant. Exact mathematical symbols, code identifiers and units will be decided in the notation step; the inventory lists candidate concepts and identifiers following Chapter 1.

### Shared reference system: COMPASS-16G

Use the existing [`16g` inputs](https://github.com/IIT-EnergySystemModels/COMPASS/tree/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/03-unit-commitment/data) as the canonical starting point for the entire book. The user confirmed the case refers to this dataset. Its name is a case label. The baseline generation table contains 22 asset rows, including thermal and renewable generation, run-of-river, reservoir and pumped hydro, and a battery. The repository has 11 case CSVs. Demand and time-dependent inputs have 168 load levels for each of three positive-probability scenarios (WS003, WS021 and WS029 with probabilities 0.5, 0.3 and 0.2), plus a zero-probability `mean` record set. No bus or circuit topology is present. The network size and topology will be chosen during Chapter 8 development.

1. Before the dispatch pilot, audit all existing CSVs for origin, permissions, units, index uniqueness, missing values and initial conditions. In particular, the duration file repeats rows and contains blank time entries. Determine the intended keys and remove duplicates only after validation. Several optional time-dependent tables have index columns but no asset columns. Treat the zero-probability mean series as a separately defined deterministic input, and check whether it matches the weighted scenario values. Do not silently infer default units, missing parameters or cost conventions.
2. Preserve source files and document a reproducible transformation to a single canonical case directory under `examples/data/compass_16g/`. Give each asset and original load level a stable identifier. Retain existing IDs where possible. Record period, scenario, time-zone and duration conventions, costs, capacities, technology, availability, demand, reserves, inflows, storage and initial states in common schemas.
3. Store each chapter variant as a declarative selection or extension referencing the same base version and hashes. A manifest should record the variant ID, purpose, active asset set, retained time levels, scenarios and probability treatment, parameters overridden, constraints enabled, derived-file lineage, and linked predecessor. Do not manually duplicate the underlying fleet or load tables. Both languages load identical materialised variant inputs. Use a named synthetic extension only when an input required for a concept is absent from the base case. Document sources, assumptions, mappings and units, including candidate investments, annual profile weights and future periods.
4. Add network data in Chapter 8. Decide the number of buses and circuits based on teaching clarity, sufficient loop flows and runtime. Map every relevant asset to a bus and distribute demand and reservoirs consistently, reconciling nodal totals to the existing aggregate case at each retained time and scenario. Document reactance, flow limits, units, reference bus and topology provenance. The 16g suffix does not determine the number of buses.
5. Maintain a common full-data benchmark within the case's supported horizon and compact tutorial variants. For online rendering, select fewer *original* load levels, scenarios or documented model features where needed. Use a contiguous window and carry valid initial/end states for intertemporal cases. For planning illustrations, define explicit annual or multi-year assumptions rather than treating a single week as a verified annual distribution. Later aggregation exercises compare reduced variants against the corresponding original representation under identical data and objective assumptions.

The small-case objective is now achieved through controlled variations of COMPASS-16G. Existing three-generator dispatch code may remain a labelled regression test or short introductory derivation. The main teaching example and its sensitivities use COMPASS-16G. Numerical results and final variant sizes will be established with the audited inputs during implementation.

| Chapter | COMPASS-16G variant ID | Learning progression and proposed scope |
|---|---|---|
| 1. Introduction | 16G-ED | Use the existing case's fleet and a selected original load level to distinguish capacity, available generation, demand, decisions, data and constraints. |
| 2. Economic Dispatch | 16G-ED | Aggregate to a single node, select one hour from a documented scenario, fix availability, solve the continuous merit-order LP, and vary demand/duration. |
| 3. Unit Commitment | 16G-UC | Use the same fleet and scenario over a contiguous teaching window, initially 24 hours if suitable. Activate commitment, ramps, minimum up/down times, reserves and storage as needed. Validate initial obligations and compare with fixed-commitment dispatch. |
| 4. Stochastic Optimisation | 16G-STO | Use the same time window with the three positive-probability scenarios. Use mean as a separate deterministic comparator after checking its definition. Compare nonanticipative commitment, recourse and perfect information. |
| 5. Hydrothermal Scheduling | 16G-HYD | Focus on the existing storage, pumped hydro and run-of-river assets and their inflows with the same thermal fleet and demand. Use a contiguous multi-stage window, compare terminal policies and verify conservation; document any conversion assumptions. |
| 6. Generation Expansion Planning | 16G-GEP | Use the same existing fleet and load shapes, add documented candidate technologies and investment costs, and select weighted operating states. Reconcile duration/weights and investment/operation cost. |
| 7. Decomposition Methods | 16G-BND; 16G-LGR | Reuse 16G-GEP with continuous operating recourse and a direct-solve benchmark for Benders. Reuse 16G-ED/16G-UC for Lagrangian relaxation and validate bounds and feasibility. |
| 8. Network-constrained Models | 16G-NET | Choose a network size in Chapter 8, add documented buses, lines, reactances and asset-to-bus/load mappings to the same system. Compare copperplate, transport and DC cases on matched time levels and totals. |
| 9. Transmission Expansion Planning | 16G-TEP | Extend 16G-NET with documented candidate circuits and investment data. Use matched weighted states, check build/no-build choices and conditional-flow feasibility. |
| 10. Aggregation Methods | 16G-AGG-T; 16G-AGG-N; 16G-AGG-U | Aggregate original time periods, reduce the Chapter 8 network, and cluster comparable units using the audited fleet. Record all mappings and weights; compare costs, feasibility, transfers and operational flexibility with the corresponding unreduced variant. |
| 11. Advanced Topics | 16G-ADV-I; 16G-ADV-R; 16G-ADV-Q | Extend 16G-GEP/16G-TEP across planning periods with documented costs and vintages; run rolling windows of 16G-UC/16G-HYD; introduce deliberate data or formulation errors in prior variants. |

### Material outside this edition

A source topic without a destination will be logged as excluded during source collection.

| Lecture material or topic | Scope disposition |
|---|---|
| Standalone generation or composite reliability assessment | No additional chapter. Relevant adequacy and shortage concepts may support the motivation of Chapters 3 and 6. |
| Standalone market-equilibrium, strategic bidding or game theory models | No additional chapter. Electricity markets can motivate dispatch, scheduling and expansion decisions. |
| Dantzig-Wolfe, column generation and stochastic dual dynamic programming as full independent tutorials | No additional section in Chapter 7. Brief context is appropriate in existing sections where it clarifies Benders, Lagrangian relaxation or hydrothermal scheduling. |
| Full AC optimal power flow, transient stability, protection and detailed distribution networks | Outside the current Chapter 8 transport and DC scope. Explain approximation limits. |
| Broader mathematical optimisation methods unrelated to the selected energy problems | Include only the prerequisites or comparisons that serve the current chapters. |
| Very large benchmark cases | Keep optional material under its parent topic. The online examples must remain small enough for Quarto rendering. |

## 3. Preliminary Ramos lecture-source register

The primary starting point is the [personal homepage](https://pascua.iit.comillas.edu/aramos/), especially [Open Models](https://pascua.iit.comillas.edu/aramos/openmodels.htm) and the [teaching materials index](https://pascua.iit.comillas.edu/aramos/intro_simio.htm). The letters in the CSV refer to these candidates from the preceding consolidation-plan review. This is not the final verified collection. Step 2 must retrieve the latest relevant PDFs, check printed dates and contents against the index, record hashes and map precise PDF pages. Step 3 checks the original references.

| ID | Candidate lecture or source page | Edition observed in planning review | Intended coverage |
|---|---|---|---|
| A | [Electricity Markets and Power Systems Optimization](https://pascua.iit.comillas.edu/aramos/presentaciones/s_PowerSystemsOptimizationElectricityMarkets.pdf) | Feb 2018 | Planning and operating context. |
| B | [Good Optimization Modeling Practices with Pyomo](https://pascua.iit.comillas.edu/aramos/simio/transpa/s_GoodOptimizationModelingPracticesPyomo.pdf) | May 2026 PDF; index differs | Code conventions and diagnostic practices. |
| C | [Short-term generation planning and stochastic daily UC](https://pascua.iit.comillas.edu/aramos/presentaciones/SDUC.pdf) | Jan 2026 | ED, UC and stochastic scheduling. |
| D | [Stochastic Optimization](https://pascua.iit.comillas.edu/aramos/simio/transpa/s_sp_ar.pdf) | Aug 2025 | Stochastic modelling, Benders and Lagrangian relaxation. |
| E | [Medium-term stochastic hydrothermal coordination](https://pascua.iit.comillas.edu/aramos/presentaciones/MOD_7_8.pdf) | Jan 2026 | Hydrothermal scheduling, scenario trees and rolling horizon. |
| F | [Generation Expansion Planning](https://pascua.iit.comillas.edu/aramos/presentaciones/MOD_11_12.pdf) | Jan 2024 | Capacity planning and operating model. |
| G | [Transmission Expansion Planning](https://pascua.iit.comillas.edu/aramos/presentaciones/MOD_10b.pdf) | Jan 2026 | Network equations, expansion and network reduction. |
| H | [Transmission expansion real cases](https://pascua.iit.comillas.edu/aramos/presentaciones/MOD_10b_RealCases.pdf) | Index Jan 2020; verify PDF revision | Cases and original study references. |
| I | [Deterministic Optimization and Optimization Techniques](https://pascua.iit.comillas.edu/aramos/O.htm) | Course page; select current PDFs | LP/MILP background; also consult [Optimization Techniques](https://pascua.iit.comillas.edu/aramos/OT.htm). |

**Coverage gaps to resolve explicitly:** No dedicated representative-period, clustered-UC or multi-year investment lecture was confirmed during planning. The individual UC, hydrothermal and expansion lectures provide context, but cannot establish the specific methods on their own. Check all current teaching sources in Step 2. If necessary, develop an attributed derivation or use a verified supplementary original publication within the fixed section boundary. The transport/DC formulation attribution also needs precise source locations. The source register does not label candidates as verified chapter content.

## 4. Reference candidates

IDs R1–R18 in the inventory are temporary tracking IDs. They are not final BibTeX keys. Records below were identified in the current UC text, the preceding plan's sampled lectures or the proposed supplemental reading. Validate publication metadata and the underlying result in Step 3 for Chapters 1–9 and 11. R15, R16 and R18 are retained as provisional Chapter 10 candidates, deferred until the authors provide supplementary research. Additional references marked pending in the frozen Step 1 CSV require discovery in subsequent steps; use the Step 3 attribution and reference registers for actual verification status.

| ID | Cited or candidate work | Where identified |
|---|---|---|
| R1 | [Tejada-Arango et al. (2020), Which Unit-Commitment Formulation is Best? A Comparison Framework](https://doi.org/10.1109/TPWRS.2019.2962024) | Current UC draft and C |
| R2 | [Gentile et al. (2017), A tight MIP formulation of the unit commitment problem with start-up and shut-down constraints](https://doi.org/10.1007/s13675-016-0066-y) | Current UC draft |
| R3 | [Morales-España et al. (2014), An MIP Formulation for Joint Market-Clearing of Energy and Reserves Based on Ramp Scheduling](https://doi.org/10.1109/TPWRS.2013.2259601) | Current UC draft |
| R4 | [Morales-España et al. (2013), Tight and Compact MILP Formulation for the Thermal Unit Commitment Problem](https://doi.org/10.1109/TPWRS.2013.2251373) | Current UC draft |
| R5 | [Damcı-Kurt et al. (2016), A polyhedral study of production ramping](https://doi.org/10.1007/s10107-015-0919-9) | Current UC draft |
| R6 | [Rajan and Takriti (2005), Minimum up/down polytopes of the unit commitment problem with start-up costs](https://pdfs.semanticscholar.org/b886/42e36b414d5929fed48593d0ac46ae3e2070.pdf) | Current UC draft; locate original institutional record |
| R7 | [Birge and Louveaux (2011), Introduction to Stochastic Programming](https://doi.org/10.1007/978-1-4614-0237-4) | D; bibliographic details to verify |
| R8 | Ntaimo (2024), Computational Stochastic Programming Models, Algorithms, and Implementation | D; bibliographic details to verify |
| R9 | [Latorre et al. (2007), Clustering Algorithms for Scenario Tree Generation. Application to Natural Hydro Inflows](https://doi.org/10.1016/j.ejor.2005.11.045) | E |
| R10 | Conejo et al. (2016), Investment in Electricity Generation and Transmission. Decision Making under Uncertainty | F; bibliographic details to verify |
| R11 | Koltsaklis and Dagoumas (2018), State-of-the-art generation expansion planning: A review | F; resolve bibliographic record |
| R12 | [Rahmaniani et al. (2017), The Benders decomposition algorithm: A literature review](https://doi.org/10.1016/j.ejor.2016.12.005) | D |
| R13 | [Lumbreras and Ramos (2016), How to Solve the Transmission Expansion Planning (TEP) Problem Faster: Acceleration Techniques Applied to Benders Decomposition](https://doi.org/10.1049/iet-gtd.2015.1075) | G |
| R14 | Hechme-Doukopoulos et al. (2010), The short-term electricity production management problem at EDF | [Stochastic Optimization course page](https://pascua.iit.comillas.edu/aramos/OE.htm); locate original Optima issue |
| R15 | [Tejada-Arango et al. (2018), Enhanced Representative Days and System States Modeling for Energy Storage Investment Analysis](https://doi.org/10.1109/TPWRS.2018.2819578) | Proposed supplemental paper; lecture citation relationship unverified |
| R16 | [Ploussard et al. (2018), An efficient network reduction method for transmission expansion planning using multicut problem and Kron reduction](https://doi.org/10.1109/TPWRS.2018.2842301) | G |
| R17 | [Lumbreras et al. (2017), Optimal Transmission Network Expansion Planning in Real-Sized Power Systems with High Renewable Penetration](https://doi.org/10.1016/j.epsr.2017.04.020) | G |
| R18 | [Morales-España and Tejada (2019), Modeling the Hidden Flexibility of Clustered Unit Commitment](https://doi.org/10.1109/TPWRS.2019.2908051) | Proposed supplemental paper; lecture citation relationship unverified |

## 5. Existing draft review queue

| Existing content | Preserve | Technical or editorial work for later steps |
|---|---|---|
| Chapter 1, computer implementation | Short set identifiers, p/v/e prefixes, common meaning, units and equation layout. | Formalise a common notation dictionary and align code vocabulary. |
| Chapter 2, Python example | Pyomo + HiGHS, existing implementation pattern and infeasibility illustration. | Build 16G-ED from the audited canonical inputs, define time/cost units and compare outputs. Keep the legacy three-generator example only as an optional labelled regression test. |
| Chapter 2, Julia example | JuMP + HiGHS, equivalent example and learning outcome. | Use the identical 16G-ED input variant, align variable/constraint concepts and verify paths and independent starts. |
| Chapter 3, formulation | Commitment theory, reserves, storage, ramping, constraints and existing references. | Review mixed GW/MW and currency units, generator vs thermal index domain, storage summation and inflow units, time boundaries and zero denominators. Review reserve eligibility criteria and supply an explicit reduced teaching formulation if necessary. |

At the baseline, the bibliography contains one Quarto citation. Existing UC references are embedded in prose. The example CI workflow invokes the dispatch scripts independently. The Quarto configuration enables caching and automatic freezing. These observations guide later steps; Step 1 does not alter or execute these files.

**Existing dataset audit for planning:** all 11 files under [`chapters/03-unit-commitment/data/`](https://github.com/IIT-EnergySystemModels/COMPASS/tree/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/03-unit-commitment/data) were inspected. The available inputs cover demand, duration, energy inflows, generation, maximum/minimum generation, maximum/minimum storage, reserves, parameters and scenarios. The 22 asset rows, three positive-probability 168-hour scenarios and separate mean series establish the common starting point, but lack a network and candidate investment data. Duration records and empty optional time-dependent columns need review. The formal data audit and canonical dataset build occur before the dispatch pilot. Preserve the source files unchanged.

## 6. Editorial decisions

| Decision | Status |
|---|---|
| Review responsibility | Author preference recorded: leave reviewer assignments open for now. |
| Common case | Confirmed by the author: use the existing `16g` dataset as COMPASS-16G across all chapters. Use documented variants for the chapter topics. |
| Network size | Confirmed by the author: decide during Chapter 8 development; the current case has no bus or line data. |
| Example page layout | Open for author decision. Proposed: follow Chapter 2 with separate unnumbered Python and Julia pages, with the current numbered structure kept intact. |
| Canonical symbols and unit system | Defer to shared notation step. Candidate identifiers in the CSV are not yet canonical. |
| Final lecture edition, PDF page and original-work attribution | Verify during Steps 2 and 3. |
| Timing target for online examples | Calibrate on dispatch and UC pilots before enforcing a limit. |

## 7. Acceptance checks

- [x] Current main revision identified.
- [x] All 15 configured pages inspected at the pinned revision.
- [x] All 28 included files mapped to their parent page, with distinct section IDs and learning objectives.
- [x] Existing draft versus placeholder status recorded (4 and 24 respectively).
- [x] Every section has candidate sources and an explicit COMPASS-16G variant relationship, with gaps explicitly marked.
- [x] Existing numbered chapter order, titles and subsection scope preserved.
- [x] Out-of-scope topics classified and supporting topics assigned to existing parents.
- [ ] Author review of the scope and later implementation choices. Draft-level inventory and reference candidates remain open to revision.

No chapter source, Quarto configuration, model, data or workflow is changed by Step 1. A Quarto render and solver execution are not required to establish this inventory; compare the numbered table of contents when examples and chapter content are added in subsequent steps.
