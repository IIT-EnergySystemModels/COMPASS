# Chapter 10.2 · Network Reduction · review record

**Scope (22 December 2026).** PR #24 was reviewed and merged, completing the Chapter 10 introduction and 10.1. The requested subsection 10.2 follows the same indicative basic-to-advanced progression, conceptual equations, small matched example, replay and practical guidance. 10.3 and the accepted chapter content remain unchanged.

## Source-to-content audit

Physical PDF page numbers (not printed slide numbers). The named software documentation and original research supplement the lectures. No lecture artwork, source code or third-party example data were reproduced.

| Content | Evidence |
|---|---|
| TEP reduction and candidate references | [Ramos, Transmission Expansion Planning](https://pascua.iit.comillas.edu/aramos/presentaciones/MOD_10b.pdf#page=6), p. 6; Ploussard, Olmos and Ramos, [2018 network reduction](https://doi.org/10.1109/TPWRS.2018.2842301) and [2020 candidate search-space refinement](https://doi.org/10.1109/TPWRS.2019.2930719). Distinguish partitioning/physical equivalencing from screening investments. |
| Historical e-Highway2050 reduce–expand–develop process | [Ramos, Transmission Expansion Planning in Practice](https://pascua.iit.comillas.edu/aramos/presentaciones/MOD_10b_RealCases.pdf#page=74), pp. 74–79; Lumbreras et al., [2017 zonal-to-nodal paper](https://doi.org/10.1049/iet-gtd.2016.1441). |
| Single-node and network representations, input mappings, directional ratings, PTDF and cycle formulation | [openTEPES inputs](https://opentepes.readthedocs.io/en/latest/InputData.html) (IndBinSingleNode, IndPTDF, IndCycleFlow, node-zone-area-region mappings, network data) and [mathematical formulation](https://opentepes.readthedocs.io/en/latest/MathematicalFormulation.html). No claim that the input mappings alone reduce the grid. |
| Bus mapping, geographic weighted k-means, adjacency/feature-based hierarchical clustering, greedy modularity and component grouping | [PyPSA network clustering guide](https://docs.pypsa.org/latest/user-guide/clustering/) and [linearised power flow](https://docs.pypsa.org/latest/user-guide/optimization/power-flow/). Distinguish spatial aggregation from alternative formulations of the same electrical topology. |
| Mathematical underpinning | Dörfler and Bullo, [2013 Kron reduction](https://doi.org/10.1109/TCSI.2012.2215780). Original simplified DC derivations of the Schur complement, canonical transfer limit and three-bus replay. |
| Modern workflow and hybrid spatial resolution | [ElectricityNetworkReduction.jl](https://github.com/TulipaEnergy/ElectricityNetworkReduction.jl) and [development documentation, introduction](https://tulipaenergy.github.io/ElectricityNetworkReduction.jl/dev/01-introduction/) (accessed 22 Dec 2026): AC/transformer admittance, retained nodes, canonical TTCs from PTDF, Kron, LP/QP/MILP thermal limit fit, DC contributions handled separately, high-resolution zones and exports. Distinguish exact fixed-DC electrical substitution from approximate injection mapping, virtual-line filtering and rating fitting; no universal accuracy or speedup claim. |

## Illustration and reproducibility

[16G-AGG-N](../examples/data/compass_16g/variants/16G-AGG-N/manifest.json) uses the unchanged accepted 16G-NET three-bus triangle and 16G-ED one-hour inputs. Bus and line parameters are synthetic teaching assumptions inherited from Chapter 8. All 18 generators retain their individual available capacities, costs and original bus assignments. Six reduced/reference representations are compared. The zonal calibration uses proportional B/C demand withdrawal (8/17 and 9/17) at zero base flows, and Kron calibration uses the canonical A–C transaction with zero injection at B. Neither is a simulation of the actual Tulipa package or a universal transfer limit. For Kron plus original monitored limits, the algebraic reconstruction recovers every original branch inequality; this is exact for the stated fixed lossless DC model without topology-changing decisions. The example is represented in original-injection coordinates for convenient exact enumeration; respective electrical bus and branch counts refer to the conceptual representations, not actual solver matrix dimensions.

The reduced dispatch is replayed without redistribution, including at eliminated buses. The full DC and exact Kron objectives are EUR 91,080.082427 with zero replay overload. The copperplate and limit-fitted Kron have EUR 73,312.368235 but overload AB by 336.025418 MW; summed and calibrated zonal limits give EUR 85,299.423980 and EUR 125,687.481844 with 245.336772 and 47.336772 MW overload. Costs from infeasible replay are not physically feasible operating costs. No N-1, AC, commitment, investment or storage result is claimed.

From the repository root:

```sh
python examples/data/compass_16g/build_agg_n.py --check
python examples/data/compass_16g/plot_agg_n.py
```

The standard-library audit checks accepted source hashes and exhaustively enumerates the intersections of bus merit-order breakpoints and linear network constraints in the two-dimensional balanced injection plane using exact rational arithmetic. It verifies balance, dispatch bounds, cost, DC angle/flow reconstruction and the exact Kron representation. The CSV outputs record dispatch, flow, injection mapping, equivalent coefficients, results and source hashes. The second command regenerates the utilisation plot with Matplotlib. Independent local SciPy/HiGHS LPs agreed on all six objectives and physical overloads to within 0.0001 EUR and MW, respectively. No new solver dependencies or paired Python/Julia models are added for this illustrative section.

- [x] Source and citation checks; original network and ED data remain unchanged.
- [x] Six exact reference/reduced dispatches; original full-grid constraint replay; independent local LP confirmation.
- [x] Original utilisation figure inspected; comparison numbers verified against the CSVs; render smoke checks extended.
- [ ] GitHub Actions standing regression and clean book render.
- [ ] Author review and merge.

Chapter 10.3 remains the next separate PR, followed by the book-wide review (including Binder checks).
