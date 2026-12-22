# Step 3 — Attribution and bibliography

Baseline: COMPASS main commit `4339967e7faffdc1264a8c5624c67e79858ff483` after PR #4. Research date: 19 December 2026. Scope: Chapters 1–9 and 11; Chapter 10 is the last chapter development milestone. The book order remains unchanged.

**Book-wide review update (22 December 2026).** The following table records the historical Step 3 baseline, not the complete current bibliography. All 11 chapters are now developed. See the generated [live chapter reference map](book_reference_map.csv), [source inventory](book_source_inventory.csv) and [References chapter](../chapters/references.qmd). The original candidate register remains historical; uncited candidates are intentionally excluded from the rendered references.

## Deliverables and workflow

| File | Purpose |
| --- | --- |
| [COMPASS_consolidation_plan.md](COMPASS_consolidation_plan.md) | Revised development order and Step 3 boundary. |
| [editorial_scope.md](editorial_scope.md) | Record the author's scheduling decision and provisional reference corrections. The original Step 1 inventory remains the baseline. |
| [reference_register.csv](reference_register.csv) | 59 records: 56 selected entries and 3 intentionally deferred Chapter 10 candidates. Each selected entry has bibliographic evidence, lecture relationship, supported scope, limitations and a citation key. |
| [reference_candidates.csv](reference_candidates.csv) | 163 candidate records (106 DOI identifiers including selected external references, 57 named or linked references/credits). Preserve unselected candidates and DOI occurrences, including explicit deferrals. |
| [attribution_map.csv](attribution_map.csv) | 59 planned attribution records covering the 25 sections in Chapters 1–9 and 11, and 3 explicit Chapter 10 deferral records. Physical PDF pages, links, citation keys, case lineage, artifact types and review actions. |
| [references.bib](../references.bib) | 57 unique BibTeX entries: the existing Quarto entry, 15 lecture editions, 35 DOI publications, and 6 other source records (reports, textbook, model and documentation). Only cite works actually used in the chapter; no global `nocite: '*'`. |
| [UC formulation](../chapters/03-unit-commitment/02-formulation.qmd) | Citation-only migration of repeated manual references and explicit attribution to the SDUC lecture and openSDUC documentation. No equation, label, index, unit or model code was changed. |

Step 2 lecture locations and PDF hashes are preserved. DOI identifiers were scanned from extracted text of the retained teaching families relevant to this step, and named candidates were recorded from their relevant bibliography and model-link pages. Scanned equation slides can contain citations that text extraction misses, so the candidate register is an aid to review, not a guarantee of exhaustive transcription of all 35 PDFs. Citation metadata of the 35 selected DOI works was checked against Crossref, including title, authors, final issue date and container. A DOI record alone does not establish the result or any right to reproduce the work. Publisher abstracts, book contents, official/institutional records and accessible portions of original reports/papers were checked separately for the intended narrow use. The register differentiates these levels of evidence. Underlying claims not yet checked in full text remain limited to the verified abstract, overview or original lecture description; verify specific equation numbers, assumptions and results when needed.

### Attribution rules for future editing

- Link the lecture citation key and physical PDF locator from the map to the teaching explanation or formulation adapted from it. Cite original researchers separately for their identified contribution, not solely the lecture. For material only encountered in a lecture, label it as cited in that source until independently checked.
- Reserve exact equation attribution for a review of the original equation and its assumptions. The map distinguishes a related formulation/algorithm from a claim of mathematical identity.
- The cited work's practical case contextualizes COMPASS. All runnable examples, schedules, tables, and numerical results are to be derived from the versioned 16g variants and labeled as COMPASS results. Never claim an original paper or the lecture produced the COMPASS result.
- New diagrams and charts should be independently created from stated concepts or 16g data. If adapting an identifiable figure, record its original number, source, adaptation and permission/reuse terms. Do not include raw lecture slides, extracted text or external data assets by default.
- Use the existing Quarto bibliography configuration and citation keys. Do not force candidate works into the rendered references. Keep the direct lecture-page links in metadata (they remain edition-sensitive); direct citations to publication records resolve through DOI or official URLs.

## Corrected bibliographic evidence

| Source | Observed discrepancy or decision |
| --- | --- |
| R1 | [IEEE paper DOI](https://doi.org/10.1109/TPWRS.2019.2962024) resolves to *Which Unit-Commitment Formulation is Best? A Comparison Framework*. C and the existing UC draft use the alternate title *A Systematic Comparison*. The published title is used. |
| R4 | I-MOD p. 97 and I-MIP p. 43 place DOI 10.1109/TPWRS.2012.2222938 next to the thermal UC paper. That DOI is for the separate startup/shutdown ramping paper. C p. 80 and [the original institutional record](https://www.iit.comillas.edu/publicacion/revista/en/682/Tight_and_compact_MILP_formulation_for_the_thermal_unit_commitment_problem) establish DOI 10.1109/TPWRS.2013.2251373. |
| R6 | [IBM's original technical report RC23628](https://dominoweb.draco.res.ibm.com/reports/rc23628.pdf) replaces the secondary-host URL. The report notes independent development of key results by Malkin and Wolsey; avoid assigning exclusive origin to the report. |
| R10 and R11 | [Conejo et al. book](https://doi.org/10.1007/978-3-319-29501-5) and [Koltsaklis and Dagoumas review](https://doi.org/10.1016/j.apenergy.2018.08.087) resolved through publication records. |
| R14 | [Original Optima 84](https://www.mathprog.org/Optima-Issues/optima84.pdf#page=2), October 2010, pp. 2–5, confirms historical EDF operations practice. It must not be interpreted as current EDF practice. |
| R17 | [Publisher record](https://doi.org/10.1016/j.epsr.2017.04.020) confirms title *Optimal transmission network expansion planning in real-sized power systems with high renewable penetration*, authors Lumbreras, Ramos, Banez-Chicharro (in that order), volume 149, pp. 76–88. G and H have different author order and volume 49. |
| Ramos et al. decision support system | [Final book chapter](https://doi.org/10.1007/978-3-642-12686-4_11) in Handbook of Power Systems II, 2010, pp. 315–335, differs from the draft bibliographic information in E p. 3. |
| Binato et al. TEP | G p. 6 truncates the DOI. The registered publication is [10.1109/59.918292](https://doi.org/10.1109/59.918292), vol. 16(2), pp. 235–240. |
| Micheli et al. expansion | D p. 166 gives online date 2020. [Final issue](https://doi.org/10.1007/s12667-020-00404-w) is Energy Systems 14, pp. 663–705, 2023. Use the final issue year and retain online date in review notes. |

## Reuse and attribution boundaries

This PR introduces bibliographic facts, citations and original editorial mapping only. No papers, figures, screenshots, source code or external data have been reproduced. The local source collection is not a redistribution license. A p. 6 credits Javier García for original power-system material. Treat his credit separately from Ramos's lecture credit if adapting that material. This is not a determination of the rights status of individual portions of the lectures.

The [COMPASS license](https://github.com/IIT-EnergySystemModels/COMPASS/blob/main/LICENSE) is Apache-2.0. The [openSDUC GitHub repository](https://github.com/IIT-EnergySystemModels/openSDUC) reports AGPL-3.0. The draft UC formulation resembles its published documentation; the citation migration acknowledges that provenance but is not a license clearance or mathematical verification. Do not copy openSDUC or StarGenLite code or distinctive explanatory text into COMPASS until the authors review rights, licensing and attribution. Implement new Python and Julia examples from a separately documented mathematical model and shared inputs. Sources such as the IRENA report identify their own attribution terms and possible third-party exceptions. Check terms for each actual reused item before publication; no third-party permission is presumed. This step did not audit existing 16g data's external provenance; keep the existing repository data as the baseline and resolve lineage during the canonical data audit.

## Deferred Chapter 10

The author has directed Chapter 10 to be developed after Chapter 11, with supplementary research provided at that time. R15, R16 and R18 remain explicitly tracked but unverified and are not added to the bibliography in this PR. Related network/spatial aggregation and representative-state candidate citations encountered in G and H are retained as deferred records, not newly investigated. No aggregation method, network size or cluster definition is selected. Use the completed 16g time-series, network and individual-unit cases as comparison baselines when Chapter 10 begins.

## Remaining work and validation

- The original-to-lecture chain now supports the initial chapter-level decisions and planned artifacts. The full equation comparison, figure/data provenance review and permissions checks belong to the applicable chapter's technical review. In particular, verify UC ramp/reserve semantics and units, initial states and exact second-block denominators; EVPI/VSS policy feasibility and signs; water balance units and terminal value; valid candidate-line disjunctive bounds and reference-angle assumptions; and multi-year investment lifetime, carry-over and discount conventions.
- For each named section, the planned claim or artifact has a source location or explicit original-derivation/defer status. Illustrations, case numerical values, and exact formulas not yet authored cannot be finally verified at this stage. The reference register's evidence-level fields are substantive limitations.
- All 57 BibTeX entries parsed with Pandoc; all 8 citation keys used in the migrated UC page resolved in a Pandoc citeproc/MathJax HTML smoke test. No mathematical blocks or headings were changed. There is no standalone Quarto executable in the local editorial environment, so a complete Quarto book render was not run here. Review GitHub Actions or run the full build before merging if required.
- All reference keys, source IDs, physical page bounds, section and case IDs were checked against the prior registers. No duplicate selected DOI or citation key. Chapter 10 rows have no new citation keys.
- Review responsibilities remain unassigned.

Next: Step 4, agree the shared model vocabulary and notation. The existing Chapter 1 implementation convention remains authoritative; review and resolve units/index choices before developing examples. Development order is Chapters 1–9, 11, then 10, followed by book-wide review.
