# Chapter 11.3 · Good optimisation modelling practices · review record

**Scope (author decision, 21 December 2026).** PR #22 (rolling horizon) is reviewed and merged. This subsection completes Chapter 11 as a concise, language-independent synthesis of recommendations. The previously planned 16G-ADV-Q controlled-fault exercise is superseded: no new case, scripts, data, notebooks, plots or solver benchmark. The existing reference variants and earlier subsections are unchanged. Chapter 10 remains deferred pending the authors' supplementary research.

## Source-to-content audit

Page numbers below refer to physical PDF pages, not the printed slide numbers. The text is an original synthesis; no lecture figures, code or tables have been reused.

| Source (consulted 21 December 2026) | Content used |
|---|---|
| [Ramos, Good Optimization Modeling Practices with Pyomo](https://pascua.iit.comillas.edu/aramos/simio/transpa/s_GoodOptimizationModelingPracticesPyomo.pdf), May 2026, pp. 2–5 | Distinguish formulation, modelling language and computational environment; simplicity, documentation, compactness and tightness; numerical magnitude guidance as heuristics, not guarantees. |
| Ramos, pp. 13, 16–22, 26–31 | Consistent notation, units and sets; mathematical/code correspondence; sparse indexing, bounded or fixed variables, readable exports, solver and result inspection. |
| Ramos, pp. 30–41, 56–69 | Measure construction and solution phases; repeated solutions, solver interfaces, presolve and diagnosis; modular separation of energy-system model data, variables, constraints and output. Solver-specific capabilities are not generalised. |
| [JuMP, Design patterns for larger models](https://jump.dev/JuMP.jl/stable/tutorials/getting_started/design_patterns_for_larger_models/) | Explicit inputs and result interfaces, validated data, meaningful data structures, configuration, functional decomposition, solver independence, result checks and tests. |
| [JuMP, Performance tips](https://jump.dev/JuMP.jl/stable/tutorials/getting_started/performance_tips/) | Expression construction and avoiding unnecessary allocations/work. |
| [Pyomo, Sets](https://pyomo.readthedocs.io/en/stable/explanation/modeling/math_programming/sets.html) and [Parameters](https://pyomo.readthedocs.io/en/stable/explanation/modeling/math_programming/parameters.html) | Sparse network and incidence indexing; fixed-value versus mutable parameter trade-off. |
| [Pyomo, Model Scaling Transformation](https://pyomo.readthedocs.io/en/stable/explanation/modeling_utils/scaling.html) | Separate numerical scaling from the mathematical formulation; interpret the unscaled result. |
| [Pyomo, Persistent Solvers](https://pyomo.readthedocs.io/en/stable/explanation/solvers/persistent.html) | Incremental changes can avoid repeated transfer; users of manual persistent interfaces must synchronise both representations. |
| [Pyomo, Infeasibility Diagnostics](https://pyomo.readthedocs.io/en/stable/explanation/analysis/iis.html) | Solver-dependent infeasibility diagnostics and the limits of interpreting a conflicting subsystem. |

Ramos's primary deck provides the presolve and diagnosis guidance. The earlier companion ModelAnalyzer source was not accessible in this review; no claims or exercise from that companion deck are presented as independently verified.

## Acceptance checks

- [x] Primary source and direct official documentation links consulted and paraphrased; new bibliography keys resolve in the source.
- [x] Original section heading and published order preserved; no executable example or data changes.
- [x] Active master-plan and teaching records reflect the author-approved scope; the historical ADV-Q case identifier is retained only as a superseded proposal.
- [ ] Standing paired model regression and clean-render checks on the PR; render smoke verifies the completed subsection and bibliography references.
- [ ] Author review and merge.

No performance improvement is claimed without a benchmark. Chapter 11 is complete upon acceptance of this prose-only subsection; Chapter 10 and final book-wide review remain open.
