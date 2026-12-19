# Step 2 — Lecture source collection and edition register

Collection date: 19 December 2026 (UTC). Baseline: COMPASS main commit `ac4fd2f8a73792651afb91a5a4c53ecafe40ccc7` following PR #3.

## Scope and outcome

The existing 11 chapters and 28 included sections remain the scope. This step collects and identifies Andrés Ramos's relevant lecture editions, without rewriting chapter content, changing data, verifying underlying research papers, or implementing models.

- 299 unique PDF links enumerated from eight reachable course/material indexes plus the homepage. The additional historical `IO.htm` index returned HTTP 503; the linked 2024–25 Operations Research index was reachable instead.
- 35 selected candidate PDFs retrieved with HTTP 200 and a valid PDF signature, totaling 109,814,655 bytes. All 35 byte hashes were independently checked against the register. The PDF parser read 33 files (2,578 pages, 2,571 with extractable text). Two files are password-protected and their page counts and contents could not be confirmed.
- 12 primary and 11 supplemental sources retained, 9 older references superseded for core content, 1 outside scope and 2 pending access review. The remaining 264 discovered links were screened at link/index level only and not downloaded.
- 46 source-to-section mapping records cover all 28 included sections. 25 sections have direct lecture evidence or an explicit derivation from a lecture; three aggregation sections have partial evidence and an explicit outstanding gap. The source map identifies intended adaptations, not yet validated COMPASS formulations.

The selected candidates are the newest **applicable linked editions identified** on the reachable indexes and as observed in their actual documents, not a claim to have located unpublished or unlinked versions. Dates of old slide decks do not establish current market rules or current software behavior.

## Review files

| File | Purpose |
| --- | --- |
| [lecture_sources.csv](lecture_sources.csv) | Stable source IDs, credited authors, language, link and referring indexes, edition evidence, retrieval and validation, SHA-256, page counts, decisions and reasons. |
| [lecture_discovery.csv](lecture_discovery.csv) | Deduplicated index-level catalogue including excluded and alternate candidates. Link labels are index text, not confirmed titles for uncollected PDFs. |
| [lecture_section_map.csv](lecture_section_map.csv) | Normalized source locations keyed to the 28 section IDs and case IDs from the Step 1 [inventory](section_inventory.csv). |
| [collect_lecture_sources.py](collect_lecture_sources.py) | Re-fetch or check the registered files, pin exact byte hashes, save changed editions separately and require human review. |

The Step 1 inventory remains a frozen baseline, with its provisional source candidates and review status unchanged. Use the Step 2 map for actual lecture locations. Reviewer assignments remain open.

## Source indexes reviewed

- [Andrés Ramos's homepage](https://pascua.iit.comillas.edu/aramos/)
- [Open Models](https://pascua.iit.comillas.edu/aramos/openmodels.htm)
- [Teaching materials (Spanish and English)](https://pascua.iit.comillas.edu/aramos/intro_simio.htm)
- [Optimization Techniques](https://pascua.iit.comillas.edu/aramos/OT.htm)
- [Stochastic Optimization](https://pascua.iit.comillas.edu/aramos/OE.htm)
- [O](https://pascua.iit.comillas.edu/aramos/O.htm), [AO](https://pascua.iit.comillas.edu/aramos/AO.htm), [Operations Research 2024–25](https://pascua.iit.comillas.edu/aramos/IO2425.htm), [TOS](https://pascua.iit.comillas.edu/aramos/TOS.htm).

The candidate register records the index edition or course schedule separately from the date physically printed in the PDF. Metadata creation/modification timestamps and HTTP Last-Modified are supplementary signals, never substitutes for a printed edition. Where an older historical or full-length deck remains useful despite a more recent variant, the reason is explicit.

| Source | Edition decision |
| --- | --- |
| B, Pyomo practices | May 2026 in the PDF, December 2025 on Open Models and September 2024 on OE. Select the actual May 2026 edition. |
| C, SDUC | January 2026 in the PDF and index. |
| D, stochastic optimization | August 2025 cover, October 2024 slide footer, September 2025 PDF modification. Retain the linked version and document the discrepancy. |
| E, hydrothermal scheduling | January 2026. |
| F, generation expansion | January 2024. Latest applicable linked version identified; no newer edition was observed on the scoped indexes. |
| G, transmission expansion | January 2026 cover/index, May 2026 PDF modification. Do not infer a May printed edition. |
| H, transmission case studies | January 2019 cover, January 2020 index, August 2020 PDF modification. Preserve historic context. |
| I-LP / I-LPS | Full August 2025 modified deck is primary; shorter October 2024 modified version remains supplemental. Neither has a dated cover. |
| I-MIPMOD / I-MOD | Newer abbreviated version covers transport and basic UC; retain the older full version for stronger and intertemporal formulations. |
| J-ANALYZER | November 2025 cover, December 2025 index, May 2026 PDF modification. |

## How to read the source map

Physical PDF pages are one-based and are the authoritative locators; links open the first listed physical page. The printed slide endpoints assist human review. Endpoints were taken from visible/extracted page labels where identifiable, not calculated by offset; omitted slide numbers and section-divider numbering can differ. They are not an assertion that intermediate printed slide numbers are consecutive. Page-aligned text was reviewed and representative core covers and formula/diagram pages were rendered for visual inspection, including UC, hydro, DC flow, investment and decomposition. A full mathematical sign, dimension and original-reference audit is deferred to the chapter and attribution reviews.

- `direct`: the lecture covers the mapped topic, although the book example may simplify it.
- `derived`: a specific COMPASS formulation or code example will be derived from identified lecture material. Do not attribute the new example verbatim to the lecture.
- `partial`: related materials were found but the precise teaching method still needs an original reference or original derivation.

## Evidence gaps and editorial actions

| Section | Available evidence | Outstanding work |
| --- | --- | --- |
| 10.01 Representative periods | F pp. 34, 47–49, 61–62; E pp. 54, 65–66 demonstrate load levels and repeated weekdays/weekends. | Obtain original representative-period selection and validation methods (R15 from the plan). Inflow scenario clustering is not representative-period clustering. |
| 10.02 Network reduction | H pp. 74–79 show a historical spatial reduction/refinement workflow, and G p. 6 points to related work. | Trace the original studies, choose the reduction procedure and validate the effects on flow, congestion and investment (R16). |
| 10.03 Clustered unit commitment | C pp. 82–100, 108–110 establish individual-unit UC only. | No direct clustered-unit formulation was located in the readable scoped corpus. Obtain primary research (R18); compare aggregated integer counts to the disaggregated UC baseline. |
| 11.01 Multi-year investment | F pp. 29, 35, 46–49, 57, 66–68 support multi-year capacity decisions and NPV; G p. 97 explicitly relates line installations in consecutive years. | Author a consistent capacity accumulation/retirement and discounting convention; do not misread generation capacity limits as a carry-over equation. |
| K-LPNOTES / K-MIPNOTES | PDF bytes were retrieved and hashed, but password protection prevents reading. | Revisit only if access is authorized and a gap warrants it. Readable I-LP/I-MIP/I-MIPMOD already support the planned core. |

The references cited within the selected decks remain to be traced and verified in Step 3. For example, A p. 6 credits Javier García, C pp. 109–110 cite UC formulation research, and H p. 74 cites the e-Highway2050 studies. Author credit and reuse permissions must be assessed before any existing figure, equation layout, dataset or extensive text is reproduced.

## Common case and implementation constraints

The baseline is the existing **16g** case, not a 16-bus network. The stochastic comparison exercise in C physical p. 125 (printed slide 213) explicitly calls for three scenario-specific deterministic solutions, a deterministic mean solution and a stochastic solution. This is particularly well aligned with the existing 16g scenario design. The same source input data will drive both Python and Julia; chapter variations will be derived from the baseline with recorded assumptions. The mean is not an additional positive-probability scenario.

Choose a small network in Chapter 8 and carry that network into Chapters 9 and 10. No size or bus/line allocation is decided here. The source references describe example concepts; they do not justify replacing the common COMPASS data with different lecture datasets. Keep examples small enough for automated Quarto rendering. The book's existing chapter-1 implementation conventions remain authoritative.

## Private source cache and reproducibility

Full PDFs and page-level extracted text are kept in the editorial working cache only, outside the Git tree. The public repository contains URLs, factual bibliographic metadata, hashes, and original concise mapping notes, not the lecture files, screenshots or copied slide text. The initial working cache is temporary; the source register and script permit refetching the same bytes when the public URL still serves them. A hash alone cannot recover an edition that has disappeared from the upstream site. If long-term private archiving is needed, the authors should retain an authorized cache of the accepted editions.

From the repository root, with Python 3.10+ and curl available:

```sh
python metadata/collect_lecture_sources.py
python metadata/collect_lecture_sources.py --check-only
python metadata/collect_lecture_sources.py --refresh --id B
```

The cache defaults to `~/.cache/compass/lectures`. The script validates the PDF signature and SHA-256, including the two known password-protected files (byte verification does not unlock them). It skips known matching cached files, performs sequential requests for missing files, and records mismatching downloads under their actual hashes without overwriting the pinned edition or modifying the register. A mismatch or failed retrieval returns a nonzero status. For a changed edition, inspect dates, pages, and content before deliberately updating the register/map in another PR. Page-count and text extraction were separately verified using PyMuPDF for the 33 readable editions; the optional maintenance script does not repeat extraction. The Quarto build must never invoke the collector.

## Step 2 acceptance

- [x] All 28 Step 1 section IDs have at least one verified physical PDF locator or an explicit gap.
- [x] Each of the 35 retrieved candidate editions has byte identity and a disposition; each discovered PDF link has a screening decision.
- [x] No raw lecture PDFs or extracted text in this pull request.
- [x] The common 16g case and current chapter scope are preserved.
- [ ] Reviewers assigned and source-map decisions approved by authors.
- [ ] Step 3 underlying-reference and reuse checks complete (next step, not part of this PR).
