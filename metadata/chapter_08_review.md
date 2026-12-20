# Chapter 8 review: network-constrained models

## Sources and adaptation

Main source: Andrés Ramos, [Transmission Expansion Planning](https://pascua.iit.comillas.edu/aramos/presentaciones/MOD_10b.pdf),
PDF pp. 2–6, 82, 89, 95–96 and 99 (G, SHA-256
44cec8442b12832235719bab1f1f77cc49d46a018ad88b176bc9e576aacced2e).
The transshipment formulation also uses the [MIP modeling lectures](https://pascua.iit.comillas.edu/aramos/simio/transpa/s_mod3_mcdm_ar.pdf),
PDF pp. 9–13 (I-MIPMOD, SHA-256
2167036dbacdb2be2011bedbdf24536ee322a75ceb683cf66b2a2fc92118feed).
Stott et al. (2009) complements the discussion of DC approximation; MATPOWER
8.1 manual section 4.5 complements the PTDF and LODF derivations; openTEPES
and openSDUC documentation provide implementation context. All figures,
equations as presented, code, and the network overlay are original
redrafts or derivations. No upstream code or case data were imported.

## Implementation decisions

- Synthetic 3-bus triangle; 18 original 16G-ED assets, WS003 n019 (one hour).
  Demand shares 15/40/45%; ratings AB/AC/BC 700/1200/800 MW, equal 0.1 p.u.
  reactances on 1000 MVA base. Reference A. No actual-grid assertion.
- Strict demand, no shortage, losses, storage, commitment or reactive
  power. Compare matched LPs and a controlled tightening of AB to 600 MW.
- Distinguish modeled transport flows from physical DC flows inferred
  at fixed injections. Explicitly check both LP dual conventions and
  the settlement identity; individual DC line rent may be negative.
  The first hosted JuMP check exposed the difference between equality
  relaxation sensitivity and signed RHS derivative: use `dual` for these
  minimization equality rows, not `shadow_price`; retain independent
  finite-difference checks.
- Preventive N-1 only for the three line outages, unchanged dispatch;
  normal ratings retained after outage, no emergency-rating assumption.
  Bridges are flagged; AC security, generator outage and corrective
  actions are outside scope. Fixed topology factors do not extend
  unchanged to line investment.
- Python/Pyomo and Julia/JuMP implementations have separate model build,
  solve, status/extraction and data loading functions. Optional local
  SciPy/HiGHS backend uses the same constraints.

## Independent local evidence

| Case | Cost EUR |
|:--|--:|
| Copperplate | 73,312.368235 |
| Transport | 85,299.423980 |
| DC angles | 91,080.082427 |
| DC PTDF | 91,080.082427 |
| Transport AB 600 | 93,841.527912 |
| DC AB 600 | 109,094.482008 |
| Preventive DC | 188,310.339707 |

Analytical injection-polygon cost reference and SciPy/HiGHS agree. At
the transport solution DC AB flow would be 945.337 MW, overloading it
by 245.337 MW. Normal DC AB/AC/BC flows 700/1200/500 MW satisfy the
cycle identity, but contingency of AC produces 1200 MW overload on AB.
All three overloads disappear with preventive dispatch. Base DC nodal
prices 0/86.925/50 EUR/MWh and settlement surplus 102385 EUR verified
with finite differences and flow-price identity. Baseline fixture and
five dedicated unit tests include independent transfer and bridge checks.
Paired Pyomo and JuMP execution and full Quarto render checks are
included in CI; local evidence is not a claim of passing hosted CI.
