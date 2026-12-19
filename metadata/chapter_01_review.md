# Chapter 1 | Technical and editorial review record

Date: 19 December 2026. Step 10, initial chapter review.
Status: **draft for author and student review**, not accepted.
Reviewer assignments remain open. Baseline: main at `82627bced505a51c0a4d6bab5b4c194b7eeefae0`.

## Scope and source traceability

Retain the three original section headings and the numbered chapter order.
The new prose and figure are original adaptations for COMPASS, not copied
slides, third-party illustrations or teaching code. The previously agreed
notation in section 01.03 remains authoritative. The full paired dispatch
implementation is already in Chapter 2. Chapter 1 introduces the mathematics
and a hand calculation rather than a second solver implementation.

All page locators below denote physical PDF pages in the Step 2 cache.
The following selected source files were checked against the recorded
SHA-256 and the relevant pages revisited before drafting.

| Section / claim | Lecture source and locator | Original or supplementary reference | Application in this chapter |
|:--|:--|:--|:--|
| 01.01, physical electricity system and system boundary | A, February 2018, pp. 6, 14–18 | Javier García credit on p. 6 preserved | Balance, storage conversion and network assumptions; no reproduction of historical market figures. |
| 01.01, decision horizons and relationships | A pp. 38–42; F, January 2024, pp. 7–14 | Ramos, Cerisola and Latorre (2010), cited in E p. 3; Koltsaklis and Dagoumas (2018), cited in F p. 4 | Illustrative decisions and stakeholders, not present market rules. |
| 01.01, modelling approaches | A pp. 44, 77 | Ventosa et al. (2005), cited on p. 77 | Distinguish forecasts, simulation and optimisation. |
| 01.02, formulation, geometry and sensitivity | I-LP, undated cover, August 2025 PDF metadata; pp. 4–19, 99–111, 120–125 | Ramos, Sánchez and Wogrin credited as coauthors | Original two-unit example using reference data; only the balance-constrained segment is feasible. |
| 01.02, discrete decisions and bounds | I-MIP, undated cover, August 2025 PDF metadata; pp. 3–6, 14–17, 29–31 | Klotz and Newman (2013), cited on p. 68 | LP relaxation bounds and introductory branch-and-bound. |
| 01.03, common naming, separation, sparsity | B, May 2026, pp. 16–22, 26–31, 56–68 | Hoffmann et al. (2024), cited on p. 12 | Preserve COMPASS convention and add actual implementation mapping, workflow and diagnosis. |
| 01.03, language implementations | C, January 2026, pp. 120–124; B pp. 16–22 | Bynum et al. (2021), Lubin et al. (2023), Huangfu and Hall (2018) as software references | Actual current model builders checked; no assertion about performance of all solver algorithms. |
| 01.01/02, data case | COMPASS 16G-ED variant, `WS003/n019` | openSDUC documentation for field conventions, not source values | Baseline available capacity and demand; CCGT_5 and CCGT_1 limits/costs used without alteration. |

Full source versions, URLs and hashes are in [lecture_sources.csv](lecture_sources.csv);
bibliographic evidence remains in [reference_register.csv](reference_register.csv).
All cited keys existed before this change. The Step 3 attribution map is the
planning baseline; this chapter-specific record documents the actual use.
The original geometry figure is constructed from the two asset bounds and
350 MW balance, rather than tracing lecture imagery.

## Case, notation and independent check

No canonical data were changed. The original 16G-ED has 18 eligible assets,
one hour and demand 3918.958365 MW. Sum of available generation limits:
5827.878243096 MW; difference 1908.919878096 MW. This is a copperplate
capacity check, not operating reserve, resource adequacy or network feasibility.

The hand example isolates CCGT_5 (300 MW, EUR 84.90/MWh) and CCGT_1
(200 MW, EUR 85.35/MWh) and introduces an illustrative 350 MW demand for
one hour. The 350 MW is chosen for teaching; it is not an observed or original
16G-ED demand or a new registered solver variant. The endpoint allocations
are (150, 200) and (300, 50) MW. Their total costs are EUR 29805 and
29737.50 respectively, so the latter is optimal. A 1 MW increase costs
EUR 85.35. A 501 MW load is infeasible. At 0.5 hours the same optimal
dispatch supplies 175 MWh for EUR 14868.75. With equal marginal costs both
endpoints would be optimal.

The existing common names `n`, `g`, `pDemand`, `pDuration`,
`pMaxOutput`, `pVariableCost`, `vOutput`, `eBalance`,
`eMaxOutput` and `eTotalCost` are retained. The code excerpts reflect
the existing Python and Julia balance components, not a second executable
model. The lecture on practices defines conventions; current COMPASS
implementations are authoritative for language-specific API details.

## Chapter definition of done

| Requirement | Status in this PR |
|:--|:--|
| Existing headings, order and topics | Preserved |
| Practical decision, use, relevance and scale challenges | Drafted |
| Source locators, original works and author adaptations | Recorded above; authors to review |
| Shared notation, units and case lineage | Preserved |
| Independent hand calculation | Decimal checks in `examples/tests/test_intro.py` |
| Paired executable example | Reuse existing Chapter 2; run both languages in standard CI |
| Controlled exercises and solution reasoning | Included |
| Clean render, citations, equation links, navigation | CI smoke check extended; confirm results before acceptance |
| Student walkthrough and author approval | Pending |

The Step 5 lesson and section maps remain the frozen design baseline,
not a completion tracker. The chapter does not introduce separate
computational requirements, source changes or a new case. The student
should now read the full Economic Dispatch chapter and reproduce the
paired examples, after which Chapter 3 develops the thermal commitment
and chronological restrictions.

## Deferred review

The separate Binder-compatible image check is manual-only during chapter
development. Test the image and independent hosted Python/Julia sessions
during the final book-wide review, after Chapter 11 and the last chapter
update (Chapter 10). Keep the normal fresh-kernel and clean HTML checks
active on every chapter pull request. Source and data reuse terms remain
an author review item from the existing plan.
