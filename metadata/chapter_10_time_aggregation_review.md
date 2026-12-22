# Chapter 10.1 · Representative Periods · review record

**Scope (22 December 2026).** PR #23 completed Chapter 11. The authors requested one PR per Chapter 10 section and an indicative introduction, not a comprehensive literature review. This PR develops the Chapter 10 opening and subsection 10.1 only. The 10.2 and 10.3 placeholders, their underlying data and all accepted chapters are unchanged.

## Source-to-content audit

Physical PDF page numbers (not printed slide numbers). Author-attributed lecture ideas are supplemented independently by the specified software documentation and selected published research. No lecture artwork, source code or data tables were reproduced.

| Content | Evidence |
|---|---|
| Load duration curves, demand-ranked load blocks and monthly weekday/weekend groups | [Ramos, Generation Expansion Planning](https://pascua.iit.comillas.edu/aramos/presentaciones/MOD_11_12.pdf#page=34), pp. 34, 47–49, 61–62; [Ramos, Medium-term Hydrothermal Coordination](https://pascua.iit.comillas.edu/aramos/presentaciones/MOD_7_8.pdf#page=65), pp. 65–66 (repeated weekdays/weekends and commitment transitions). These are not modern clustering algorithms. Do not confuse stochastic inflow scenarios with time aggregation. |
| Consecutive-step grouping, weighting and simple aggregation comparison | [openTEPES Input Data](https://opentepes.readthedocs.io/en/latest/InputData.html), TimeStep parameter and averaging; [PyPSA example](https://docs.pypsa.org/latest/examples/time-series-aggregation/) and [design](https://docs.pypsa.org/latest/user-guide/design/#snapshot-weightings). |
| Cluster methods, representation, segmentation, critical periods | [tsam](https://tsam.readthedocs.io/en/latest/) documentation: clustering and representation are separate; contiguous segmentation; forced extreme periods. [TulipaClustering concepts](https://tulipaenergy.github.io/TulipaClustering.jl/stable/20-concepts/) and [tutorial](https://tulipaenergy.github.io/TulipaClustering.jl/stable/10-tutorial/). |
| Broader review and validation | Hoffmann et al., 2020, DOI [10.3390/en13030641](https://doi.org/10.3390/en13030641); Teichgraeber and Brandt, 2022, DOI [10.1016/j.rser.2021.111984](https://doi.org/10.1016/j.rser.2021.111984). |
| System states, transitions, inter-/intra-period storage and chronology | Wogrin et al., 2014, DOI [10.1109/TPWRS.2014.2300697](https://doi.org/10.1109/TPWRS.2014.2300697); Kotzur et al., 2018, DOI [10.1016/j.apenergy.2018.01.023](https://doi.org/10.1016/j.apenergy.2018.01.023); Tejada-Arango et al., 2018, DOI [10.1109/TPWRS.2018.2819578](https://doi.org/10.1109/TPWRS.2018.2819578). The lossless inventory relation and 4-hour illustration are original simplified derivations. |
| Recent and advanced methods | Optimisation-informed refinement: Teichgraeber and Brandt; Bahl et al., 2017, DOI [10.1016/B978-0-444-63965-3.50404-9](https://doi.org/10.1016/B978-0-444-63965-3.50404-9). Hull clustering and blended periods: [Neustroev et al., 2025 preprint v2](https://arxiv.org/abs/2508.21641) and TulipaClustering docs. Fully flexible resolution: Gao et al., 2025, DOI [10.1016/j.apenergy.2025.126267](https://doi.org/10.1016/j.apenergy.2025.126267). No universal optimality, speedup or peer-reviewed status is inferred for the preprint. |

All three author-requested repositories were consulted and are linked with their original documentation. These sources are indicative selections rather than a state-of-the-art claim.

## Illustration and reproducibility

[16G-AGG-T](../examples/data/compass_16g/variants/16G-AGG-T/manifest.json) reuses the accepted 16G-ADV-R WS003 168-hour week without modifying it. Source hashes are recorded, and the representative profiles, occurrence weights, durations, chronological mapping, reconstructed ramp indicator and original-timeline capacity replay are exported. The comparison uses coincident demand, maximum wind and maximum solar MW; no other fleet components or storage take part in the analytic firm-capacity example.

The synthetic positive costs (capacity 1,000 EUR/MW/week, firm energy 50 EUR/MWh and replay penalty 3,000 EUR/MWh) are not actual investment or operating data. The full-resolution reference and each reduced capacity are calculated in closed form, with perfect service imposed during planning and shortage explicitly penalised during fixed-capacity replay. No solver runtime, full UC/GEP performance or general adequacy conclusion is claimed. The storage discussion is separately illustrated by two four-hour paths requiring 1 and 2 MWh capacity; the comparison is not a storage optimisation benchmark. This depth is deliberate for the indicative chapter; there are no new executable Python/Julia solver examples.

From the repository root:

```sh
python examples/data/compass_16g/build_agg_t.py --check
python examples/data/compass_16g/plot_agg_t.py
```

The first is a standard-library independent analytic audit. It verifies source hashes, one-to-one original-hour coverage per method, represented hours, preservation of integrated power profiles for averaging methods, peak retention for the reference and forced extreme, and original replay served energy plus ENS. Its output is byte-compared with the committed CSVs and manifest. The second uses Matplotlib to regenerate the original residual-demand figure. Small seven-day partitions are exhaustively enumerated for transparent deterministic teaching, not offered as a scalable clustering implementation.

- [x] Source scope, citation keys, metadata and unchanged predecessor inputs checked.
- [x] 168 represented hours for all eight representations; replay energy balance checked; exact peak retained by forced scarcity day; rounded comparison table reconciled with the CSV; independent local SciPy/HiGHS LP solves for all eight representations and fixed-capacity replay agreed with the analytic capacity and cost.
- [x] Original figure inspected; no executable notebook or additional solver dependency.
- [ ] Standing regression and full Quarto render on PR.
- [ ] Author review and merge.

Chapter 10.2 and 10.3 remain separate PRs. The final book-wide review (including Binder validation) is unchanged.
