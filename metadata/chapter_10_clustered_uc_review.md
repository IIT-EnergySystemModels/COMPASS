# Chapter 10.3 · Clustered Unit Commitment · review record

**Scope (22 December 2026).** PR #25 was reviewed and merged, completing 10.2. Develop only 10.3 using the same indicative structure as 10.1 and 10.2. All previously accepted chapter text and source inputs remain unchanged. This is the final chapter-specific drafting PR. The full book review and Binder checks remain outstanding.

## Source-to-content audit

Physical PDF page numbers (not printed slide numbers). The published IEEE article is the bibliographic reference; the author supplied its equivalent arXiv preprint for reading. No third-party figure, full formulation transcription, source code or data table was reproduced.

| Content | Evidence |
|---|---|
| Individual UC baseline and terminology | Accepted Chapter 3 source attribution: Ramos, [short-term generation planning lecture](https://pascua.iit.comillas.edu/aramos/presentaciones/SDUC.pdf#page=82), COMPASS source C, PDF pp. 82–100, 108–110. The earlier lecture attribution is retained; the PDF could not be re-opened in this turn. |
| Individual commitment, start/stop logic, ramp/reserve, minimum-time inputs and constraints | [openTEPES inputs](https://opentepes.readthedocs.io/en/latest/InputData.html) and [mathematical formulation](https://opentepes.readthedocs.io/en/latest/MathematicalFormulation.html), including IndBinGenOperat, BinaryCommitment, NoOperatingReserve, individual event logic and the second-block ramp bounds with reserves. No claim that merely grouping technology names implements CUC. |
| Binary status and transition/ramp constraints; module-count status with discrete capacity decisions | [PyPSA UC guide](https://docs.pypsa.org/latest/user-guide/optimization/unit-commitment/), [modular and committable components](https://docs.pypsa.org/latest/user-guide/optimization/capacity-limits/#modular-and-committable-components), accessed 22 Dec 2026. Do not infer the full strengthened formulation from modular status. |
| Classical CUC, hidden ramp/reserve and start/shutdown limits, ordered individual statuses and allocations, partial and complete enhanced formulations | Germán Morales-España and Diego A. Tejada-Arango (2019), *Modeling the Hidden Flexibility of Clustered Unit Commitment*, IEEE Transactions on Power Systems 34(4), 3294–3296, DOI [10.1109/TPWRS.2019.2908051](https://doi.org/10.1109/TPWRS.2019.2908051). Bibliographic metadata verified against [IIT publication record](https://www.iit.comillas.edu/publicacion/revista/en/1399/Modeling_the_hidden_flexibility_of_clustered_unit_commitment); Sections II–III and Table I reviewed from [the author-provided equivalent preprint](https://arxiv.org/pdf/1811.02622). The citation is the published IEEE version. Cost and runtime observations apply to the paper's scaled homogeneous test cases only. |
| Count identities, summed bounds, 200/80 MW ramp and 160/120 MW shutdown stress examples, state-aware four-hour comparison | Original simplified derivations using Chapter 3 cost conventions and controlled 16G-AGG-U inputs. The state-aware enumeration is an exact quotient of its small discretised individual-state problem, not an implementation or proof of the full published MILP. |

## Illustration and reproducibility

[16G-AGG-U](../examples/data/compass_16g/variants/16G-AGG-U/manifest.json) uses CCGT_1/2's 200 MW rating, 80 MW minimum, EUR 40,000 start-up and zero shutdown cost, and the arithmetic means of their variable and fixed costs. The 40 MW/h ramp, 100 MW startup/shutdown limit, two-hour minimum times, initially on asymmetric outputs and four residual demand/up/down reserve conditions are explicitly synthetic; the accepted 16G-UC CSVs are not changed. The backup has OCGT_1 capacity and marginal cost only and no commitment costs, with synthetic backup reserve procurement price and available headroom/footroom. No activated reserve history, actual sub-hourly trajectory, storage, network, investment or reserve shortage is modelled.

Three matched representations: individual UC, classic integer count with necessary summed ramp/event bounds, and symmetry-aware enumeration of unordered individual output and elapsed-status states. All use the same 20 MW grid; a 10 MW refinement recovers the same objectives. For each method, the audit also replays the selected totals, event counts and reserve awards from the original individual states. Classic CUC costs EUR 96,945.6375 but is infeasible at the first hour (340 MW plus 20 MW of upward reserve versus a maximum reachable 320 MW). Individual and state-aware UC cost EUR 97,621.6375 with feasible replay. The difference is EUR 676. The separate shutdown stress test shows why an aggregate capacity bound can pass when neither unit can actually stop. Reachable states are search state counts, not measured runtime or MILP dimensions.

From repository root:

```sh
python examples/data/compass_16g/build_agg_u.py --check
python examples/data/compass_16g/plot_agg_u.py
```

The standard-library script verifies the accepted 16G-UC source hashes, enumerates all grid states and eligible transitions, checks energy and reserve balance, reconstructs each individual allocation and compares generated CSVs and manifest byte-for-byte. For the independent local continuous-output comparison, binary status histories were enumerated separately; LPs were solved with SciPy/HiGHS (16 feasible individual and 21 feasible classic status/event schedules). Minimum objectives of EUR 97,621.6375 and EUR 96,945.6375 agreed with the grid enumeration to within EUR 0.00001. State-aware enumeration recovers the individual reference by preserving individual state transitions up to a permutation. No SciPy dependency or paired Python/Julia MILP is added to the repo. The plot is generated using Matplotlib.

- [x] Source-to-content and bibliography audit; unchanged predecessor source hashes.
- [x] Three matched representations, two independent stress cases, 10 MW grid sensitivity, local continuous LP checks and fixed-decisions replay.
- [x] Figure inspected; comparison values checked; smoke checks extended to include all three Chapter 10 subsections.
- [ ] Standing GitHub Actions regression and clean Quarto render.
- [ ] Author review and merge.

After author review of this PR, all 11 numbered chapters will be drafted and accepted. The book-wide review, including reconciliation of historical metadata and the manual Binder-compatible build and hosted sessions, is still required.
