# Chapter 7 review: decomposition methods

## Sources and scope

Primary: Andrés Ramos, *Stochastic Optimization*, August 2025 cover / October
2024 slide footer, source D, SHA-256
4002e0d5363a0608347557373c79d81eaf4e815a5aef32b619a09f11f29f4ca2.
Physical PDF pages 106–116 (partition and coordination), 117–171
(Benders), 172–182 (nested Benders), 183–194 (Dantzig–Wolfe), 195–209
(Lagrangian relaxation). [Slides](https://pascua.iit.comillas.edu/aramos/simio/transpa/s_sp_ar.pdf).

Supplement: Ramos, January 2012, *Stochastic Dual Dynamic Programming*,
L-SDDP, SHA-256
59f5cb9dc9a4945db9e91c29b28bd87a91be6ade5090eeb688f62a6277c37445,
physical PDF pages 39–49 (nested, mono/multi), 51–57 (improvements),
60–68 (sampling and SDDP). [Slides](https://pascua.iit.comillas.edu/aramos/presentaciones/Stochastic%20Dual%20Dynamic%20Programming.pdf).
The previous editorial scope treated this supplement as outside the original
fixed chapter; Chapter 7 now includes it at Diego's request. Additional
verified literature includes Dantzig and Wolfe (1960); Birge and Louveaux
(1988); Barnhart et al. (1998); and Pereira and Pinto (1991). Original
sources plus solver and project documentation are registered in the
bibliography and reference register. No slide visuals or upstream source
code were copied.

Practical scope: openTEPES's documented stage Benders assumes fixed
stage-end storage inventory and limits candidate DC lines; openSDUC
can retain binary operating choices. Neither feature is silently imported.
All case variants reuse the existing 16G-GEP data, including the investment
costs sourced and documented in Chapter 6; no new input files or
modifications of the canonical data.

## Implementation decisions and limitations

- Project the independent hourly ED LP into the investment domain
  analytically by dual price envelopes. Verify the objective against
  independent merit dispatch. Master/pricing LPs are genuine optimization
  solves in HiGHS; the projection is specific to the simplified GEP, not
  a replacement for general network/chronological subproblem solvers.
- Compare Benders mono/multi in both the binary and continuous regimes.
  DW/CG and LR use the same continuous scenario-copy formulation (with
  probability-prorated investment). Its dual equals the DW relaxation,
  not the integer hull. Discuss stronger local MIP formulations but retain
  the continuous split for the matched experiment.
- Exact extensions branch on the original build decision in both cases.
  Solve CG pricing at each node and use certified LR lower bounds after
  a finite multiplier budget; enumerate only if fully fixed. The independent
  audit, not the optimizers, enumerates the eight portfolios.
- SDDP is deliberately degenerate: first-stage divisible investment,
  then reveal a scenario and divide that path into 84+84 states. No new
  uncertainty, chronology or decision stages. Full backward enumeration,
  exact evaluation of the three-path policy; forward sampled costs are not
  deterministic upper bounds. This graph's root cut is monocut LP Benders.
- Algorithms rebuild small solver models, and work counts are not timing
  comparisons. Solver options, persistent updates and safe parallelism are
  discussed. Original 16G-GEP still lacks storage, UC and network details.

## Local independent evidence

SciPy/HiGHS backend, validated against the direct independent fixture:
MILP EUR 772,400,281.643661 (1200 MW wind, 0 solar, 1000 MW gas);
LP EUR 754,944,501.065131 (wind 1200, solar 0, gas 565.964922 MW).

| Method | LB (million EUR) | UB (million EUR) | Rounds | Nodes |
|---|---:|---:|---:|---:|
| Benders monocut binary | 772.400 | 772.400 | 3 | — |
| Benders multicut binary | 772.400 | 772.400 | 3 | — |
| Benders monocut LP | 754.945 | 754.945 | 9 | — |
| Benders multicut LP | 754.945 | 754.945 | 6 | — |
| CG LP | 754.945 | 754.945 | 7 | — |
| CG repair | 754.945 | 772.400 | 7 | — |
| LR and repair | 753.732 | 772.400 | 30 | — |
| Branch-and-price | 772.400 | 772.400 | 11 | 3 |
| LR branch-and-bound | 772.400 | 772.400 | 32 | 3 |
| SDDP LP | 754.945 | 754.945 | 9 | — |

Local validation: 36 unit tests, 8 base builder tests, canonical data
and GEP builder checks, notation check, and the decomposition independent
audit passed. The local environment does not contain Pyomo, Julia or
Quarto. GitHub Actions must independently execute the paired Pyomo/JuMP
implementations and clean render before merge. Counts may differ with
dual degeneracy and solver versions; the chapter renders actual CI results.

No direct changes to previous chapters, dependencies, original model
formulations or underlying numerical inputs. New algorithm variant IDs
point to the existing data directory; only the registry and its manifest
hash change.
