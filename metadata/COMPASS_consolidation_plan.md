# COMPASS | Consolidation plan for Andrés Ramos’s lectures

**The Energy Modeller’s Compass** · Andrés Ramos and Diego Tejada · Planning baseline, 19 December 2026 · Updated reference case: COMPASS-16G

**Start with one complete learning sequence.** A student predicts which generator will run, solves the same dispatch problem in Python and Julia, and explains why a start-up cost can overturn that prediction in the next chapter. Use this sequence to settle notation, citations, data and testing before extending the same reference system across the book.

This document proposes work for future pull requests. The source review sampled linked lectures and checked the book structure. The complete scrape, editorial work, implementation and build tests belong to the plan.

## 1. Freeze the editorial scope and record the baseline

1. Start from [COMPASS at 4691703](https://github.com/IIT-EnergySystemModels/COMPASS/tree/4691703c6112feda99bb6e298cdf0f0ba1dc63d7). Refresh this inventory against the current default branch when implementation begins.
2. Read [the Quarto configuration](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/_quarto.yml) and follow the includes in each chapter index. Preserve all 11 numbered chapters, their order, existing section topics, the introductory page, both unnumbered dispatch example pages and the references page. Keep the title [Aggregation Methods](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/10-trade-off-modelling/index.qmd) and the directory `10-trade-off-modelling`. Use the rendered title for editorial decisions.
3. Record one row per included section with path, teaching objective, dependency, Ramos source, original references, new symbols, case ID, reviewer and status. At the reviewed revision, 24 of 28 included section files contain TODOs. The four with content are the implementation conventions, the two dispatch examples and the unit commitment formulation. Review those four before reusing them.
4. Preserve existing section boundaries. Put the opening motivation in the chapter introduction when there is no description file. Link paired examples from the relevant topic using unnumbered pages or existing sections. Check that the numbered table of contents is unchanged after rendering.
5. Classify material with no destination as outside this edition. For example, a lecture on market equilibrium can supply a motivating example inside the existing scope. It does not justify another chapter.

**Completion check.** Each of the 28 section rows has a destination and a learning objective. Any new supporting material has a named parent section and references a COMPASS-16G variant. See [editorial_scope.md](editorial_scope.md) and [section_inventory.csv](section_inventory.csv).

## 2. Collect and identify the latest relevant lecture PDFs

Use [Ramos’s homepage](https://pascua.iit.comillas.edu/aramos/) as the starting point. Follow [Open Models](https://pascua.iit.comillas.edu/aramos/openmodels.htm), [teaching materials](https://pascua.iit.comillas.edu/aramos/intro_simio.htm), [Optimization Techniques](https://pascua.iit.comillas.edu/aramos/OT.htm) and [Stochastic Optimization](https://pascua.iit.comillas.edu/aramos/OE.htm). Use the index below to seed discovery. It is a sample of the material inspected, with locators to check again when the files are collected.

| Key | Linked lecture and observed edition | First material to extract | Chapters |
|---|---|---|---|
| A | [Electricity Markets and Power Systems Optimization](https://pascua.iit.comillas.edu/aramos/presentaciones/s_PowerSystemsOptimizationElectricityMarkets.pdf) · Feb 2018 | Planning horizons, dispatch and scheduling context, PDF pp. 42 and 60. Refresh any dated market facts. | 1–3 |
| B | [Good Optimization Modeling Practices with Pyomo](https://pascua.iit.comillas.edu/aramos/simio/transpa/s_GoodOptimizationModelingPracticesPyomo.pdf) · May 2026 | Code conventions on PDF p. 16, organisation of models and checks. Apply the principles in both languages. | 1, 11 and all code |
| C | [Short-term generation planning and stochastic daily UC](https://pascua.iit.comillas.edu/aramos/presentaciones/SDUC.pdf) · Jan 2026 | The openSDUC formulation, indices, reserves and fixed-commitment dispatch. Separate deterministic decisions from scenario-dependent ones. | 2–4, 10 |
| D | [Stochastic Optimization](https://pascua.iit.comillas.edu/aramos/simio/transpa/s_sp_ar.pdf) · Aug 2025 edition observed | Information structure, recourse, Benders and Lagrangian relaxation. Recheck the live edition before assigning pages. | 4, 6, 7 |
| E | [Medium-term stochastic hydrothermal coordination](https://pascua.iit.comillas.edu/aramos/presentaciones/MOD_7_8.pdf) · Jan 2026 | References on PDF p. 3, reservoir decisions, inflows and rolling horizon on p. 37. | 4, 5, 11 |
| F | [Generation Expansion Planning](https://pascua.iit.comillas.edu/aramos/presentaciones/MOD_11_12.pdf) · Jan 2024 | References on PDF p. 4, investment versus operation, screening and planning assumptions. | 6, 7, 11 |
| G | [Transmission Expansion Planning](https://pascua.iit.comillas.edu/aramos/presentaciones/MOD_10b.pdf) · Jan 2026 | Network reduction and aggregation references on PDF pp. 5–6, reactance, angle and flow constraints on pp. 82, 87 and 96. | 8–11 |
| H | [Transmission expansion real cases](https://pascua.iit.comillas.edu/aramos/presentaciones/MOD_10b_RealCases.pdf) | Select one historical decision, identify the original study and preserve its study year. | 8, 9 |

### Collection procedure

1. Enumerate links on the relevant course pages, including Spanish and English versions. Resolve relative paths, strip page fragments for deduplication and retain the referring page and surrounding date. Exclude unrelated courses, binaries and external websites from the automated crawl.
2. Retrieve candidate PDFs once to a local, ignored cache during editorial preparation. Check status, final URL, PDF signature, page count and readability. Use modest request rates, conditional requests where available, and a failure log. Keep the book build independent of the website.
3. Record a source ID, title, authors, language, URL, index date, printed revision, retrieval date, file hash, page count and any superseded version. An identical hash indicates a duplicate. A changed hash at the same URL triggers review, even if the index date is unchanged.
4. Compare the title page, footer, revision notes and actual content. Select the newest applicable edition per lecture family. A concrete example is source B. The Open Models index says December 2025 while the linked PDF says May 2026. Record both. Retain an older example only when it adds something absent from the new edition and label its vintage.
5. Extract text by page, then inspect the rendered pages for equations, diagrams, tables, superscripts, minus signs and references split over slides. Record physical PDF page and printed slide number separately. Flag unresolved editions, missing pages or unreadable formulas for review.
6. Commit the source register, bibliographic metadata and original teaching material. Keep full lecture files outside the public tree unless redistribution has been cleared. Review changes before updating a source used in the book.

**Completion check.** Every section has a verified lecture location, a documented derivation from a lecture, or a specific evidence gap. Every candidate edition has an explicit keep, supersede, exclude or revisit decision.

## 3. Preserve attribution from the lecture to the original work

1. Read the relevant slides and their captions, footnotes and reference lists together. Create one mapping per borrowed idea, equation, figure, dataset or case with the section path, lecture ID and page, original citation key, adaptation and verification status.
2. Resolve original works through DOI, publisher or institutional records. Check the actual claim, assumptions and publication version. Keep the references used by the chapter and a short further-reading selection. Preserve all extracted candidates in the working register to avoid losing attribution during editing.
3. Add each selected work once to [references.bib](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/references.bib), which contained only the Quarto entry at the Step 1 baseline. Migrate the repeated manual UC references to citation keys. Cite Ramos where the teaching sequence or formulation is adapted and the original authors at the result they supplied. Use the existing [references page](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/references.qmd).
4. If only the lecture was consulted, explicitly attribute the claim to the lecture and mark the underlying paper as cited there. Verify the paper before relying on it for a stronger claim. Label author-created simplifications and synthetic data. Check reuse terms for copied figures and data, and credit the source of redrawn material.

| Destination | Example of a reference chain to verify | Editorial use |
|---|---|---|
| 3 · UC | C, openSDUC formulation → [Tejada-Arango et al. (2020)](https://doi.org/10.1109/TPWRS.2019.2962024) | Explain the choice of formulation. Identify which constraints the small case omits. |
| 5 · Hydrothermal | E, PDF p. 3 → [Latorre, Cerisola and Ramos (2007)](https://doi.org/10.1016/j.ejor.2005.11.045) | Distinguish generating an inflow tree from solving a model with a supplied tree. |
| 7 · Benders | D, Benders section → [Rahmaniani et al. (2017)](https://doi.org/10.1016/j.ejor.2016.12.005) | Use the review for algorithm variants and trace historical attribution to the original paper. |
| 10 · Networks (deferred) | G, PDF p. 6 → [Ploussard, Olmos and Ramos (2018)](https://doi.org/10.1109/TPWRS.2018.2842301) | Preserve as a candidate; verify only when Chapter 10 is developed with supplementary research from the authors. |

**Completion check.** A reviewer can trace one equation, one practical case and one figure or table in each applicable chapter to their sources or to a documented original derivation. All citation keys resolve. For Step 3, complete the initial attribution map and bibliography for Chapters 1–9 and 11; record Chapter 10 as deliberately deferred. Final equation, case and figure attribution checks are required when the actual artifacts are developed and reviewed, including Chapter 10.

## 4. Agree on the model vocabulary before drafting chapters

Treat [03-computer-implementation.qmd](../chapters/01-introduction/03-computer-implementation.qmd) as the authority. Cross-check it against source B. Keep the same concept under one name in equations, tables, Pyomo and JuMP. Keep short mathematical symbols readable and show the corresponding code identifier beside them.

1. Maintain [notation.csv](notation.csv) as the single dictionary. Record concept, kind, mathematical symbol, code identifier, index order, domain, unit, sign convention, first use and source aliases. Generate chapter-specific subsets from it.
2. Group sets with their subsets, then parameters, variables, objective and constraints. Use one- or two-letter set names, `pParameterName`, `vVariableName` and `eEquationName`. Lay out long constraints consistently with the right-hand side indented on the following line.
3. Reserve `n` for load level, `g` for generator, `t` for thermal unit and `e` for storage, following the existing UC draft. Reserve `b` for bus, `l` for line and `sc` for scenario. Use year, scenario, interval then asset/network element when those axes are needed. Check for conflicts before adding names. A new index may extend a concept, but a new physical meaning needs a new definition.
4. Start each chapter with only the symbols students need. Mark additions and changed index domains. Distinguish the common code name from the globally unique Quarto label, for example `eBalance` and `eq-ed-balance`. Use unique anchors across the book.

| Concept | Mathematical notation | Common identifier | Status or decision |
|---|---|---|---|
| Demand | $D_n$ | `pDemand` | Common book mapping, MW |
| Duration | $DUR_n$ | `pDuration` | Common, hours per interval |
| Generator output | $gp_{ng}$ | `vOutput` | Common, MW. Distinguish total output from output above minimum. |
| Power balance | $\sum_g gp_{ng}=D_n$ | `eBalance` | Existing UC name. Show how the dispatch equation gains extra terms. |
| Downward reserve requirement | $DR_n$ | `pOperReserveDw` | Existing naming example, MW |
| Downward reserve provision | $dr_{n,g}$ (eligible $g$) | `vReserveDown` | Existing naming example, MW |
| Downward reserve constraint | $\sum_{g\in gd} dr_{ng}\geq DR_n$ | `eOperReserveDw` | Existing naming example, MW |

**Resolve units before extending the UC draft.** Dispatch reports MW. The [current UC section](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/03-unit-commitment/02-formulation.qmd) combines GW, GWh, MW/h, €/MWh, €/h and M€. The authors confirmed MW, MWh, h and € on 19 December 2026, with documented conversions when reproducing lecture data. Thermal-only binary commitment was also confirmed: use `t` for commitment, startup and shutdown; storage and renewable assets have their own constraints. Raw 16g units and efficiency conventions require verification before conversion. Distinguish rates from event costs. Multiply power by interval duration to obtain energy. Apply start-up cost once per event. Keep representative-period counts and probabilities separate from durations.

Audit the UC indices before copying equations. For instance, commitment is defined for thermal units but some expressions sum over all generators. Check the storage summation against its running index, verify whether inflow is energy or power, specify initial and final conditions, and remove divisions that are undefined at zero minimum output. Use a half-hour case to expose missing duration factors.

**Step 4 delivery.** The naming section in Chapter 1, [dictionary and guidance](notation.md), [chapter map](notation_chapter_map.csv), [migration register](notation_migration.csv), [UC dimensional review](uc_dimensional_review.csv) and [validator](validate_notation.py) establish the vocabulary. The map distinguishes core from proposed later-chapter names; Chapter 10 remains deferred until after Chapter 11. The validator checks the registry, map, migration references and simple unit examples without Julia or Pyomo.

**Completion check.** At Step 4, trace each existing implementation and UC concept to the canonical name and flag ambiguities. At Steps 6–8, verify input units and migrate the actual implementations, including the half-hour tests; every term in each balance must have compatible units and every cost term reduce to its stated accounting unit. No current model, equations or raw inputs are silently changed in the notation PR.

## 5. Give every chapter the same teaching sequence

Use this sequence inside the existing files. For a methods chapter, open with the decision that becomes difficult and show how the method changes the calculation.

1. **Start with the decision.** Identify who decides, when, what is known, what can change later and the cost of a poor choice. Give a concrete operational or planning use case with a source and a date.
2. **Connect to the previous model.** Identify the COMPASS-16G predecessor variant and show the retained data, any extensions or selections, and the formulation change. State two or three outcomes students can demonstrate.
3. **Show the data first.** Provide a small table from the shared variant inputs, a description of the delta from the reference case, the units and a prediction question. Ask the reader to compute one useful bound or result before solving.
4. **Build the formulation.** State assumptions and omissions. Introduce sets and variables only as needed. Give the objective, constraints, physical interpretation and implementation names. Explain why the formulation is an LP, a MILP or another relevant model class.
5. **Run both implementations.** Present matching stages for reading, validating, constructing, solving and reporting. Link the same data and expose the key equations in code. Let students work through either language independently.
6. **Interpret the answer.** Explain a binding constraint, a marginal change or a trade-off. Compare against the prediction. Identify which claims the simplified example supports.
7. **Explain scale.** Identify the dimensions that multiply the model size, the resulting computational problem, one remedy and what the remedy sacrifices. Cite computational studies for performance claims. A toy solve establishes correctness only.
8. **End with an experiment.** Change one input, predict the effect, rerun and explain. Supply an expected range, invariant or short answer and link to the next chapter.

## 6. Plan the cases chapter by chapter

### Shared reference system: COMPASS-16G

Use the existing [`16g` inputs](https://github.com/IIT-EnergySystemModels/COMPASS/tree/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/03-unit-commitment/data) as the canonical starting point for the entire book. The user confirmed the case refers to this dataset. Its name is a case label. The baseline generation table contains 22 asset rows, including thermal and renewable generation, run-of-river, reservoir and pumped hydro, and a battery. The repository has 11 case CSVs. Demand and time-dependent inputs have 168 load levels for each of three positive-probability scenarios (WS003, WS021 and WS029 with probabilities 0.5, 0.3 and 0.2), plus a zero-probability `mean` record set. No bus or circuit topology is present. The network size and topology will be chosen during Chapter 8 development.

1. Before the dispatch pilot, audit all existing CSVs for origin, permissions, units, index uniqueness, missing values and initial conditions. In particular, the duration file repeats rows and contains blank time entries. Determine the intended keys and remove duplicates only after validation. Several optional time-dependent tables have index columns but no asset columns. Treat the zero-probability mean series as a separately defined deterministic input, and check whether it matches the weighted scenario values. Do not silently infer default units, missing parameters or cost conventions.
2. Preserve source files and document a reproducible transformation to a single canonical case directory under `examples/data/compass_16g/`. Give each asset and original load level a stable identifier. Retain existing IDs where possible. Record period, scenario, time-zone and duration conventions, costs, capacities, technology, availability, demand, reserves, inflows, storage and initial states in common schemas.
3. Store each chapter variant as a declarative selection or extension referencing the same base version and hashes. A manifest should record the variant ID, purpose, active asset set, retained time levels, scenarios and probability treatment, parameters overridden, constraints enabled, derived-file lineage, and linked predecessor. Do not manually duplicate the underlying fleet or load tables. Both languages load identical materialised variant inputs. Use a named synthetic extension only when an input required for a concept is absent from the base case. Document sources, assumptions, mappings and units, including candidate investments, annual profile weights and future periods.
4. Add network data in Chapter 8. Decide the number of buses and circuits based on teaching clarity, sufficient loop flows and runtime. Map every relevant asset to a bus and distribute demand and reservoirs consistently, reconciling nodal totals to the existing aggregate case at each retained time and scenario. Document reactance, flow limits, units, reference bus and topology provenance. The 16g suffix does not determine the number of buses.
5. Maintain a common full-data benchmark within the case's supported horizon and compact tutorial variants. For online rendering, select fewer *original* load levels, scenarios or documented model features where needed. Use a contiguous window and carry valid initial/end states for intertemporal cases. For planning illustrations, define explicit annual or multi-year assumptions rather than treating a single week as a verified annual distribution. Later aggregation exercises compare reduced variants against the corresponding original representation under identical data and objective assumptions.

The small-case objective is now achieved through controlled variations of COMPASS-16G. Existing three-generator dispatch code may remain a labelled regression test or short introductory derivation. The main teaching example and its sensitivities use COMPASS-16G. Numerical results and final variant sizes will be established with the audited inputs during implementation.


### Chapters 1–5 · From one dispatch decision to decisions under uncertainty

| Chapter and sources | Decision and practical purpose | Small exercise and evidence of learning | What becomes difficult at scale |
|---|---|---|---|
| **1. Introduction** · A, B, D | A modeller translates an operator’s question into data, decisions and constraints. Cover energy models, optimisation and implementation. | 16G-ED. Inspect the reference fleet and one original load level. Check available capacity against demand, then write the balance by hand. | More detail increases data requirements and opportunities for unit errors. Show one input check that prevents a bad model. |
| **2. Economic Dispatch** · A, C, existing code | An operator meets a known load at least cost with available units. Derive the single-period LP from fixed availability. | 16G-ED. Aggregate the reference system to one node and select one hour and scenario. Verify the merit order, cost, marginal unit and demand-above-available-capacity infeasibility. | More periods and system constraints limit simple merit-order reasoning. Explain why a sparse LP helps. |
| **3. Unit Commitment** · C and current draft | A day-ahead scheduler decides whether starting a thermal unit is worth the cost. | 16G-UC. Select a contiguous reference-case window, initially 24 hours if suitable, and add commitment, ramps, reserves and storage as appropriate. Respect initial states and residual up/down obligations. Compare with fixed-status dispatch. | Binary decisions link hours. Explain relaxation quality, initial states and the cost of extra detail. Distinguish the runnable subset from the full formulation. |
| **4. Stochastic Optimisation** · D, C | A scheduler commits before knowing wind production and redispatches after observing it. | 16G-STO. Use the same UC window and all three positive-probability scenarios. Share decisions before uncertainty is revealed. Compare stochastic cost, perfect information and the separately defined mean-data policy evaluated across the scenarios. | Scenarios multiply recourse decisions. Show which decisions must remain identical before information arrives. |
| **5. Hydrothermal Scheduling** · E, D | A hydro operator chooses between releasing water today and avoiding expensive generation later. | 16G-HYD. Focus on the existing reservoir, run-of-river, pumped hydro and thermal assets with their inflows and common demand across selected stages and paths. Compare terminal targets and verify inventory/water conservation. | Long memory and branching inflows grow the state space. Explain the effect of terminal assumptions and scenario reduction. |

### Chapters 6–9 · Investment, solution methods and networks

| Chapter and sources | Decision and practical purpose | Small exercise and evidence of learning | What becomes difficult at scale |
|---|---|---|---|
| **6. Generation Expansion Planning** · F, D | A planner compares investment today with future fuel and shortage costs. | 16G-GEP. Keep the existing fleet and use weighted reference operating states. Add documented candidate technologies/costs and explicit annual-weight assumptions. Reconcile investment and operating costs, then change peak weight. | Multiple weather years and investment choices expand the operating model. Discuss what load blocks omit. |
| **7. Decomposition Methods** · D, F | A planner separates investment from operation or relaxes a constraint linking units. Keep both Benders and Lagrangian relaxation. | 16G-BND and 16G-LGR. Use 16G-GEP with continuous dispatch recourse for Benders; use 16G-ED/16G-UC for demand-balance relaxation. Verify feasible solutions, bounds and convergence against direct solves. | Cuts can be weak and multipliers slow to converge. Check bound directions, feasible recovery and stopping criteria. Do not assume a zero integer duality gap. |
| **8. Network-constrained Models** · G, A | An operator asks whether cheap generation can reach the load. Compare transport and DC power flow. | 16G-NET. Choose a small meshed topology in Chapter 8, map the reference asset fleet and demand to buses and specify line capacities/reactances. Hold inputs fixed across copperplate, transport and DC comparisons. | Network constraints multiply across time and contingencies. Explain the lost physics of the transport approximation and limits of DC flow. |
| **9. Transmission Expansion Planning** · G, H | A network planner weighs a new circuit against recurring redispatch costs. | 16G-TEP. Add one or a few documented candidate circuits to 16G-NET and use weighted reference operating states. Enumerate build and no-build outcomes for a small candidate set; check zero flow and absence of forced angle equality on unbuilt circuits. | Discrete topology and operating conditions interact. Explain the impact of weak bounds in conditional flow equations. |

### Chapters 10–11 · What simplifications cost and how to use the models

| Existing topic | Source and practical question | Paired exercise and scale discussion |
|---|---|---|
| **10. Representative Periods** | F and E for representative load levels. Preliminary candidate: [Tejada-Arango et al. (2018)](https://doi.org/10.1109/TPWRS.2018.2819578) for chronological storage effects. Which days can a planner omit? | 16G-AGG-T. Reduce the reference 168-hour chronology or a documented window to selected representative periods with explicit mappings and weights. Compare total hours, peaks, cost and storage feasibility against the original chronology. |
| **10. Network Reduction** | G/H and the Ploussard et al. candidate paper for the deferred Chapter 10 review. Which congestion patterns must the reduced network preserve? | 16G-AGG-N. Reduce the topology chosen in 16G-NET. Document bus and line mappings and compare transfers, costs and congestion under matched load patterns against the original network. |
| **10. Clustered Unit Commitment** | C for individual UC. Preliminary candidate: [Morales-España and Tejada (2019)](https://doi.org/10.1109/TPWRS.2019.2908051). Can a fleet be represented by a unit count? | 16G-AGG-U. Cluster technically comparable generators from the audited reference fleet. If exact homogeneity is needed, document a controlled homogeneous variant. Test whether aggregate commitment, ramp and reserve schedules can be disaggregated. |
| **11. Multi-year Investment** | F and G for investment decisions. Verify the source for the specific discount and carry-over convention. When should a planner build? | 16G-ADV-I. Extend the existing GEP/TEP candidate data across two or more documented planning years. Check capacity carry-over, timing and present value; explain model growth with vintages and retirement. |
| **11. Rolling Horizon** | E, PDF p. 37. How should an operator update a schedule as forecasts change? | 16G-ADV-R. Choose a contiguous window of the reference chronological inputs and a short look-ahead/advance. Carry forward commitment, output, residual obligations and storage. Count implemented costs once and compare with the matching full-horizon benchmark. |
| **11. Good Optimisation Modelling Practices** | B and Chapter 1. How can a modeller detect a credible-looking error before delivering advice? | 16G-ADV-Q. Inject controlled faults into copies of prior variants, such as a duplicated time key, incorrect unit or missing initial state. Diagnose with validation, residuals and reconstructed costs. Keep the canonical inputs unchanged. |

**Source boundary.** Chapter 10 is developed last, after Chapter 11. The supplements listed here are preliminary candidates, not selected or verified references. The authors will provide supplementary research when Chapter 10 begins. Confirm evidence and provenance then, before citing them as works used by Ramos or selecting methods. Describe author-derived examples as such. Never equate clustering inflow scenarios with selecting representative time periods.

## 7. Prove the approach with the dispatch pilot

**First complete chapter to deliver — Economic Dispatch.** Keep the existing [Python page](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/02-economic-dispatch/03-example-in-python.qmd) and [Julia page](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/chapters/02-economic-dispatch/04-example-in-julia.qmd). They currently repeat the fleet and demand values. The [Pyomo script](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/examples/python/dispatch_model.py) and [JuMP script](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/examples/julia/dispatch_model.jl) also contain demonstration inputs.

1. Fill the description and formulation. Explain the copperplate, price-taking cost assumptions, fixed availability, continuous outputs and hard demand balance. Ask which unit supplies the next MW.
2. Complete the initial reference-data audit and create the canonical COMPASS-16G input files and the 16G-ED manifest. Select one real load level and documented scenario from the existing data. Keep all eligible reference assets, identify the fixed availability and audited marginal costs, and state which storage and UC features are temporarily disabled. Both scripts and pages read the same materialised files. Generate the data table from those files.
3. Compute an independent reference dispatch, total cost and marginal-unit result by sorting the eligible generator costs subject to available capacities and the stated simplified assumptions. Include tied-cost and boundary cases. Specify a demand sensitivity greater than total available capacity under a hard balance, and confirm infeasibility without reading a solution.
4. Add a half-hour variant with the same available power and demand. With no intertemporal or event costs, MW outputs should remain feasible and optimal cost should be half of the one-hour cost. Link this test to the duration convention. Retain the previous three-generator case only as a separate labelled regression check if useful. Do not use its historical €1,575 result as the reference-case answer.
5. Show results side by side and ask students to reproduce them in either language without prior session state. Introduce the original reference fleet's commitment constraints in Chapter 3. Record the 16G-ED inputs, outputs and hand-calculated acceptance values after the data audit.

## 8. Make one-to-one implementation comparisons routine

| Item | Proposed implementation | Review test |
|---|---|---|
| Case data | One versioned canonical COMPASS-16G dataset, with deterministic variant manifests and shared materialised UTF-8 CSVs where needed. Preserve asset/time IDs, units, probabilities, initial states and expected status. Store generated scenarios and extensions once. | Compare base-version and variant hashes, selection/override lineage and normalised input records. Both languages must interpret rows, defaults and missing values identically. |
| Model | Use Pyomo and JuMP with HiGHS as in the repository. Keep the same order of concepts and expose the same named equations. Put reusable logic in `examples/python/` and `examples/julia/`. | For a small instance compare indexed domains, bounds, integrality, objective terms and constraint families before solving. Compare formulation coefficients for the pilot where practical. |
| Results | Export status, objective and cost components, named variables by index, units and residuals. Include zeros. Sort by identifiers and compare unrounded values. | Match feasible status, reconstruct the objective from inputs and decisions, and validate each solution independently. |
| Numerical comparison | Start with absolute tolerance of $10^{-6}$ in the stated physical unit and relative tolerance of $10^{-6}$ for cost. Document adjustments by case. Set compatible solver gaps and require an appropriate termination status. | Compare unique decisions directly. For multiple optima check feasibility, objective and invariant totals. Use a documented secondary solve if an identical teaching schedule is essential. |
| Interpretation | Keep plots, table rows, rounding and sensitivity definitions consistent. Only compare marginal prices for well-defined LP cases with matched dual signs, units and weights. | A fixed-commitment LP price must be labelled as conditional on that commitment. Never require matching solver logs or iteration paths. |

**Minimum independent checks.** Each case needs one hand result, analytical bound, enumeration or simpler reference model, plus one perturbation that exercises the new concept. For cost minimisation with comparable feasible policies, check that perfect information costs no more than the stochastic optimum, which costs no more than the expected-data policy evaluated under uncertainty. For classical Benders use continuous convex recourse with valid cuts. For aggregation report the loss against the unreduced case and test the decision on the original system.

## 9. Keep online rendering small and reproducible

1. Extend [test-examples.yml](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/.github/workflows/test-examples.yml). The two existing jobs run dispatch separately. Have both jobs read the same list of cases and upload normalised results. Add one comparison job that fails on missing cases, incompatible inputs, erroneous statuses or numerical discrepancies. Print the case, identifier, expected value and discrepancy on failure.
2. Keep the book examples local, deterministic and licence-free to run. Use one solver thread where practical, fixed inputs, bounded iterations and concise outputs. Reuse loaded environments across cases when possible. Separate dependency installation and Julia compilation from model construction and optimisation in the timing report.
3. **Proposed initial targets, to calibrate on the pilot.** Aim for at most five seconds per ordinary case and language after warm-up, and 15 seconds for a complete iterative example. Aim for a clean HTML render within 15 minutes after environment setup on the project runner. Record actual timings before enforcing thresholds. Reduce a slow variant's time window, scenario count or model detail while preserving its COMPASS-16G lineage and the decision it teaches. Keep a larger benchmark optional.
4. Extend [render-book.yml](https://github.com/IIT-EnergySystemModels/COMPASS/blob/4691703c6112feda99bb6e298cdf0f0ba1dc63d7/.github/workflows/render-book.yml) to test a clean execution without frozen outputs or cached calculations for shared-data, model or environment changes and before release. The current configuration enables caching and automatic freezing. Change one input in a temporary test and verify that both rendered outputs change. Restore it and verify the reference result.
5. Check that Python and Julia execute under their intended kernels, paths resolve from a clean checkout, bibliography and equation links resolve, and no unfinished placeholders remain in completed chapters. Confirm both example pages are navigable from the chapter. Test an independent Binder session for each language and a full HTML render in GitHub Actions.
6. Require both the comparison and render checks to succeed before publication. Keep the current GitHub Pages destination. If the checks remain in separate workflows, ensure a successful render alone cannot publish failed examples.

## 10. Sequence the work as reviewable pull requests

The order below is the implementation sequence. Readers retain the current chapter order. Keep each chapter’s prose, formulas, sources, data, both implementations and tests together for review.

**Development order (decision, 19 December 2026).** Update Chapters 1–9, then Chapter 11, then Chapter 10. Chapter 10 (Aggregation Methods) remains in its current published position and retains all three topics. Its supplementary literature investigation, source verification, formulations, examples, data variants and tests are deferred until the authors provide the additional research during Chapter 10 development. Preserve the Step 2 source locations and evidence gaps; do not expand the scope or choose aggregation algorithms before that review.

| Milestone | Work to propose | Exit condition |
|---|---|---|
| 1 · Source register | Inventory the 28 includes, collect and compare lecture editions, record source locations and bibliography keys. | Each section has a source or explicit gap; reviewer assignments remain open until authors agree. |
| 2 · Common conventions | Refine Chapter 1, reconcile the UC notation, choose units, audit existing 16g data, define the canonical case and variant/output schemas, agree the chapter teaching sequence. | Trace demand, duration, output, balance and reserves from math to both languages and to the canonical data. |
| 3 · Dispatch pilot | Complete Chapter 2 using 16G-ED, shared files, result comparison and clean Quarto execution. | Both languages pass the hand checks, including infeasibility and the half-hour case. A student can explain the marginal unit. |
| 4 · Operations and uncertainty | Complete Chapters 3, 4 and 5 in separate reviews. Add commitment before recourse and then water-value decisions. | Verify transitions, decisions before uncertainty is revealed and conservation of water. |
| 5 · Planning and methods | Complete Chapter 6, then use that direct solve and the dispatch example in Chapter 7. | Reconcile investment and operation cost. Verify algorithmic bounds against direct solves. |
| 6 · Networks | Select the network size and document asset/nodal mappings in Chapter 8 before adding candidate circuits in Chapter 9. | Reproduce the transport versus DC difference and verify the investment by enumeration. |
| 7 · Advanced topics | Complete Chapter 11 (multi-year investment, rolling horizon and good modelling practices), before Chapter 10. | Verify inter-year and inter-window state transfer, cost timing and diagnostic examples without depending on unfinished aggregation material. |
| 8 · Aggregation methods (last chapter update) | Complete Chapter 10 after receiving the authors’ supplementary research on representative periods, network reduction and clustered UC. Retain the reference 16g case and its earlier network and individual-unit baselines. | Verify underlying sources, mapping fidelity, preservation of constraints and quantified approximation errors against the completed full models. |
| 9 · Book-wide review | Recheck source versions, terminology, units, cross-references, paired results, accessibility and runtime. Align the landing page and README with the finished book. | Clean build, complete citation trail and successful student walkthrough in each language. |

**Suggested review roles.** The lecture reviewer checks fidelity to Ramos’s treatment and credit to original authors. The technical reviewer independently reconstructs a result and checks units, domains and both implementations. A student reviewer follows one language from a clean session and explains the result without help. Alternate languages across reviewers.

### Definition of done for each chapter

- [ ] The chapter retains its current title, position and topics. Its opening names a decision-maker, a real use, why it matters and what changes at scale.
- [ ] The source register identifies lecture edition and page, original works used, author additions, simplifications and any reuse conditions.
- [ ] The notation matches Chapter 1. Every new concept, domain and unit is defined. Each constraint has an interpretation and a corresponding implementation name where implemented.
- [ ] The example is small, runnable from a clean session and explicit about omitted features. Both languages read the same COMPASS-16G variant files, preserve base-data provenance and pass the same reference and sensitivity checks.
- [ ] The reader can predict an outcome, explain the result and identify one limitation. The next chapter builds on that result where appropriate.
- [ ] A fresh HTML render passes, links and citations work, timing is recorded and the reviewed section contains no unresolved TODOs.

### Keep future editions current

Before each new edition, repeat the scoped collection and compare hashes with the accepted register. For changed lectures, inspect the affected pages, identify chapters and citations through the mapping, and rerun dependent cases. Preserve stable terminology unless a documented technical reason requires a coordinated change. Keep the last verified edition identifiable when a URL disappears.
