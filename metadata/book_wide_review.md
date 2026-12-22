# Book-wide technical and editorial review

Baseline: [main at 4245361](https://github.com/IIT-EnergySystemModels/COMPASS/tree/424536102c54650148e0bde8ad2dcf253380a59c), merged PR #26, 22 December 2026. This PR is a cross-chapter consistency and reproducibility review, not a redesign of the accepted chapter models. Individual chapter review records remain the primary source of their numerical acceptance evidence.

## 1. Technical continuity

| Chapter | Cross-chapter checks and conclusion |
|---|---|
| 1. Introduction | Retain reference-system identity (22 assets, 168 intervals, 18 eligible ED generators). Clarify that the examples implement the naming conventions, with explicitly defined mathematical aliases. |
| 2. Economic Dispatch | Strict MW balance, fixed availability, conditional scenario, duration-weighted cost and distinction between objective sensitivity and EUR/MWh. Independent exact merit-order and duration perturbation evidence retained. |
| 3. Unit Commitment | Review thermal-only commitment, event versus hourly costs, initial state, duration-based up/down restrictions, reserve headroom/footroom, and inventory MWh. Confirm ineligible reserve variables denote zero and missing ramp values are not invented. |
| 4. Stochastic Optimisation | Distinguish a common first-stage thermal schedule from scenario-dependent operations; positive probabilities and expected-input comparator remain separate. Preserve WS ≤ RP ≤ EEV ordering only for comparable feasible policies. |
| 5. Hydrothermal Scheduling | Keep energy inflows integrated once, branch-wise stock balance, terminal targets, and the distinction between physical reservoir volume and electrical-equivalent storage. Preserve the continuous model, separate from UC. |
| 6. Generation Expansion Planning | Annualised candidate cost and 8,736 represented hours are explicit assumptions; scenarios and occurrence weights are separate. Add citation records for the pinned generation inputs and their input documentation, not new cost estimates. |
| 7. Decomposition Methods | Review Benders convex LP recourse, CG reduced-cost certificates, LR lower versus candidate upper bounds, exact branching extensions, and the degenerate SDDP construction against the relaxed—not integer—direct benchmark. Add the original SDDP.jl tutorial citation. |
| 8. Network-constrained Models | Positive-reactance DC Laplacian, orientation, reference bus, injection balance and LODF bridge limitation. Map the chapter's local symbols to Chapters 1–6; explicitly cite JuMP dual conventions. Retain normalized net price and finite-difference audits. |
| 9. Transmission Expansion Planning | Annual line-investment and operation cost; one investment portfolio across states; intact-grid DC and topology-dependent factors, bounded disjunction and independent design enumeration. Cite pinned sSEP/NG2030 cases and openTEPES implementation references. |
| 10. Aggregation Methods | Separate physical duration and occurrence weight; distinguish transport clustering, electrical equivalencing and full-grid replay; distinguish unit counts from executable individual ramp/commitment histories. Define the clustered UC hourly duration explicitly. Keep indicative scope and all three controlled comparisons. |
| 11. Advanced Topics | Match multi-year stock decisions with conditional operations, discounting and full-distribution policy replay; rolling horizon carries implemented storage and UC states, with the same physical boundary as full horizon and a cyclic input extension. Good practices remains conceptual. Cite the pinned annual case inputs. |

No accepted model coefficients, result tables, source data or solver settings are changed. The mathematical clarifications do not change the formulations. Terminology follows the existing book; external publication titles and software names retain their original spellings.

## 2. Editorial and reference changes

- The live [source inventory](book_source_inventory.csv) tracks the 14 content pages (including the landing page and separate ED language pages) and 46 included section files, rather than the historical 28-section plan.
- [References](../chapters/references.qmd) is generated from actual citations in the configured book, with a separate front-matter group followed by Chapters 1–11. 102 unique sources are cited, with 144 chapter/front-matter placements. Uncited candidates are retained in the BibTeX database but not listed. Multiple chapters may use the same original source.
- Seven previously link-only software/data sources are now formally cited (four pinned openTEPES case folders, openTEPES papers, JuMP constraints/duality, SDDP.jl first steps). Supplementary repository/landing-page links to already cited resources remain as navigation. Two percent-encoded lecture URLs are corrected for Pandoc output. Existing publication metadata and lecture citations are retained unless a concrete discrepancy is established; this is not a new exhaustive external verification of all source editions.
- The [chapter reference map](book_reference_map.csv) records the source file(s) using each citation. Maintain the canonical BibTeX database; edit chapter citations and run `python scripts/book_references.py` to regenerate the index/map. Quarto's native CSL formatting and hyperlinks are preserved; its documented [post-render project scripts](https://quarto.org/docs/projects/scripts.html) arrange full entries by chapter. The first entry for each citation retains the original anchor; repeats receive distinct IDs.
- The landing page now describes the completed book, its intended use and limitations. README paths, example coverage and publication instructions are reconciled. Historical attribution and teaching maps retain their planning evidence; the master plan and generated live inventory are current. The obsolete teaching-map validator no longer enforces the initial lesson/section count or deferred aggregation status.
- The original case scope test failed because it still expected 11 materialized variants and three deferred aggregation cases. It now checks the 16 materialized IDs and one superseded proposal and is included in CI. The canonical builder's historical status message remains unchanged because the builder is itself hashed in the base data manifest; no data hashes are migrated for an editorial message.

## 3. Evidence and gates

| Check | Outcome at review |
|---|---|
| Twelve chapter/canonical case builders with `--check` | Passed; raw data and materialized variants unchanged. |
| Canonical case test | 8 passed after updating the stale scope assertion. |
| Python unit-test discovery | 57 passed including independent analytical/enumeration references, cross-language comparison checker tests and the two bibliography tests. |
| Notation and teaching/source checks | 152 names, 579 chapter mappings, 7 unit checks; 60 current sources and 18 historical lesson IDs verified. |
| Citation inventory | 102 distinct sources / 144 placements; independent Pandoc Markdown AST comparison matched all per-file citation keys. |
| Reference HTML | Pandoc native CSL rendering grouped successfully, canonical anchors and repeated placements verified; repeat processing is idempotent. |
| Source cross-reference and local link audit | 55 distinct referenced equation/figure/table/section labels all present in the corresponding page sources; 10 relative local link/image paths exist in the baseline repository tree. |
| Full Quarto and paired Julia/Python solver validation | New CI run required; Quarto and Julia unavailable in the local review environment. The rendering smoke test now checks all rendered book pages and all grouped reference entries, including restored data render. |
| Hosted Binder and release walkthrough | Pending final acceptance, separately. |

The chapter-specific review and existing independent evidence are not substitutes for the new CI run. No claim of a full-scale solver benchmark, live link availability for every external URL, or complete visual inspection of a newly rendered book is made until the rendered output is available. Original COMPASS data lineage and dataset-specific reuse conditions still require author confirmation. The root repository licence alone is not evidence of the rights of upstream datasets. Review these items before final publication acceptance.

## 4. Post-merge acceptance (22 December 2026)

[PR #27](https://github.com/IIT-EnergySystemModels/COMPASS/pull/27) has been reviewed and merged. [PR CI](https://github.com/IIT-EnergySystemModels/COMPASS/actions/runs/51058078976) and [main CI / Pages deployment](https://github.com/IIT-EnergySystemModels/COMPASS/actions/runs/51084999479) passed. The main render verified both fresh language kernels, the 102-reference grouped bibliography and 278 resolved cross-reference links; the restored clean render took 329.490 s after environment setup. Diego confirmed manual Binder validation works. No separate Binder image workflow or detailed independent hosted-session log was verified. The original dataset provenance/reuse question remains open, and a formal release tag and independent complete visual/student walkthrough have not been recorded. See the [updated master plan](COMPASS_consolidation_plan.md) for first-version close-out and future improvements.
