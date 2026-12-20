# Chapter 11.2 review: rolling horizon

## Scope and sources

- Baseline main `0ce79414949207a0706d9e2d656d39e34659dd30`, merged PR #21. Only the second included subsection is developed; Chapter 11.1, Chapter 11.3, Chapter 10, earlier chapter prose, original input data and environment lockfiles are unchanged. The only changes to existing executable Chapter 3 models are optional terminal interval arguments with their original default preserved (Julia also accepts the original default optimizer as an argument).
- Primary example reference: [JuMP, Rolling horizon problems](https://jump.dev/JuMP.jl/stable/tutorials/algorithms/rolling_horizon/), documentation generated 23 July 2026, explicitly credits Diego Tejada as the original contributor; reviewed 20 December 2026. Follow its input-window shading, 48-hour horizon, 24-hour advance, per-window stacked dispatch and stitched weekly dispatch. Original code, case data and plots here; the tutorial's small battery LP is not copied. ParametricOptInterface is explained as an alternative, not added to the locked environments. The UC model is inherited from accepted Chapter 3, PR #13.
- Independent full/rolling solves use the original contiguous WS003 hourly keys n001–n168, source period 2027 (13–19 January). The first 24 hours' demand, reserves, availability and inflow fields are checked against the Chapter 3 overlay. All 22 assets, costs and physical limits are inherited except explicit illustrative minimum up/down times for gas: 4/3 hours for CCGT, 2/2 for OCGT; initially off age matches the minimum down time. Nuclear minimum up/down times (168/168 hours) are unchanged. Applied equally to full and rolling models; not empirical gas operating parameters.

## Boundary and comparison conventions

Seven 48-hour rolling solves, always implement hours 1–24 of the local window. Last solve optimizes hours 145–192, with source hours 1–24 mapped to 169–192 for look-ahead only. Copy each asset's actual end-of-implemented-period inventory, thermal status/output, and consecutive on/off age. Reconstruct residual obligations at each window; the independent audit derives them from previously implemented history, not discarded decisions. Hour-168 cyclic storage inventory target is original week-start inventory, enforced in full and every rolling window containing hour 168 (6 and 7); not at 192. No weekly thermal periodicity is imposed, as returning to original gas-off status could conflict with reserve. Final look-ahead uses continuous thermal and storage states, then is discarded. Full benchmark covers physical 168 hours only, so its bound is valid for the implemented feasible rolling schedule; the extra forecast may influence the rolling objective and its decisions, but is not included in the weekly cost.

All solves request relative gap 0.001, single HiGHS thread, seed zero, 120 seconds. If solver reports time limit, a feasible incumbent and finite bound are mandatory, and verifier rejects gap >0.005. Compare objective intervals rather than requiring identical near-optimal rolling trajectories from different solver interfaces. Each window and global stitched schedule must pass every independent affine row, variable bound, integrality and cost check to 1e-5 physical units (EUR 0.05 objective evaluation). Reconcile planned versus implemented costs; the full-week objective bound is not the sum of window bounds.

## Independent evidence (local SciPy/HiGHS sparse MILP)

| Metric | Full | Rolling |
|---|---:|---:|
| Weekly feasible objective EUR | 9,905,685.175 | 13,616,418.624 |
| Global full lower bound EUR | 9,895,844.627 | same comparator |
| Variable generation cost EUR | 9,648,826.588 | 13,247,967.968 |
| No-load cost EUR | 26,858.587 | 48,450.656 |
| Startup cost EUR | 230,000 | 320,000 |
| ENS MWh | 0 | 0 |
| Nuclear MWh | 79,948.445 | 0 |
| Wind/solar curtailment MWh | 19,245.404 | 6,700.534 |
| Starts | 4 | 6 |
| Peak variables | 16,800 | 4,800 |
| Peak binaries | 6,048 | 1,728 |
| Peak rows | 22,684 | 6,580 |
| Max solver relative gap | 0.09934% | 0.09988% |
| Max audited violation | 2.7e-12 | 4.3e-11 |

The full-horizon certificate brackets the rolling excess between 37.46% and 37.60%. Nuclear shuts down in the early rolling window and its inherited long down time prevents restart within the week. In the full solution both units remain committed. Rolling has lower renewable curtailment but a substantially higher operating cost. These are illustrative outcomes of a specific data set and near-optimal MILP schedules. Size is reduced per solve (71.4% fewer variables); total model assembly and runtime are separate quantities. The local reference run took approximately 20 s in the single full solve and 14 s across rolling solves, not a claim of speed on other hardware or with other solver versions. The book reports actual build/solve times from locked-language executions. The optional independent solve can be reproduced with SciPy via `python examples/validation/adv_r_scipy.py /tmp/adv-r-reference`; SciPy is not needed for the normal CI/Quarto checker.

## Acceptance

- [x] Original week/first-day input and predecessor manifest verification; four boundary regression tests including carried two-hour CCGT residual and nuclear 168-hour down time, cyclic profiles and target location.
- [x] Independent full and rolling sparse MILP result, all window primals and stitched full-week primal/cost audit; visual inspection of six plots.
- [x] Notation register and chapter map, source citation and executable Python cell syntax, workflow/manifest parse.
- [ ] Actual locked Pyomo/JuMP CI, previous Chapter 3 coefficient/solution regression, paired rolling and full-bound comparison.
- [ ] Clean baseline and restored Quarto render with live results and anchors.
- [ ] Author review. Chapter 11.3 remains a separate PR, followed by deferred Chapter 10.
