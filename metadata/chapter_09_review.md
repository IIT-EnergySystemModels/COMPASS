# Chapter 9 technical and source review

## Scope and source evidence

- Main lecture: Andrés Ramos, *Transmission Expansion Planning* (January
  2026), source G, PDF SHA-256
  `44cec8442b12832235719bab1f1f77cc49d46a018ad88b176bc9e576aacced2e`.
  Physical PDF pages 2–6, 50, 55–56, 63–71 support motivation, coordination,
  static/dynamic planning and multicriteria context. Pages 73–87, 89, 95–99
  support the annualized investment/operation trade-off and the disjunctive
  candidate-circuit formulation. Lecture H (2019) supplies practical context.
  Figures and worked examples here are original.
- Complementary studies: Binato et al. (2001), Lumbreras and Ramos (2016),
  Lumbreras et al. (2017), Conejo et al. (2016), Ploussard et al. (2020,
  DOI 10.1109/TPWRS.2019.2930719), Ramos et al. (2022,
  DOI 10.1016/j.softx.2022.101070). The last two were checked against the
  IIT publication record and SoftwareX article; the openTEPES research list
  and mathematical, input and solution documentation were consulted.
- openTEPES source revision:
  [7bc695ef0db117594638d0d9b4c0916c0f18a0d3](https://github.com/IIT-EnergySystemModels/openTEPES/tree/7bc695ef0db117594638d0d9b4c0916c0f18a0d3).
  `openTEPES/cases/NG2030/oT_Data_Network_NG2030.csv` blob
  `f791914b53b81e7462e62735769a52777a6f85d3`: 163 records,
  83 positive-cost AC candidates with annual charge rate 0.107.
  The three selected source records are identified by from/to and circuit
  in `transmission_assumptions.json`, including their original TTC,
  security factor and reactance to make the nontransferred fields explicit.
  Their overnight costs are 233.75, 335 and 175 million EUR; annual
  charges 25.01125, 35.845 and 18.725 million EUR. These are cost-only
  proxies selected for teaching, with no engineering or cost-year equivalence.
- `openTEPES/cases/sSEP/oT_Data_Network_sSEP.csv` blob
  `225b8eeceaa7b2c00274d6452e6f2c9b77717eed`: 28 circuits, six
  positive-cost AC lines (and four other positive-cost lines), 600 MW TTC,
  security factor 0.67, charge rate 0.075; AC overnight costs 10–50
  million EUR. Bilbao–Valladolid cac1 has 30 million EUR cost. Used for
  complementary context, not imported.
- Pinned global option files NG2030 `f2cc01a211e8c8db53c507f7c83b3ff24c80505f`
  and sSEP `c16f87418e2c9b8c6a087f539309b9592e05179e` both have
  `IndBinNetInvest=0`. NG2030 also has `IndBinSingleNode=1`. These input
  settings and the per-circuit flags are not evidence of a discrete
  network-model run. No openTEPES numerical result is claimed.
- openTEPES input docs: annual charge = fixed overnight investment cost
  times fixed charge rate; TTC times security factor = NTC. We do not
  transfer the source security factors or ratings. Explicit security
  validation and AC studies remain outside the teaching problem.

## Validation

The 16G-TEP overlay is generated from the unchanged GEP and NET predecessors
and records their SHA-256 values. The generation portfolio is fixed to the
Chapter 6 base result, with fixed annual charge 130,909,090.90909 EUR
reported separately; all states and weighting match GEP (504 states,
8,736 hours). Existing connected-network path bounds independently imply
candidate residual bounds 700, 1200 and 800 MW. No candidate may constrain
the angles when not built. The specialized stdlib enumeration covers
eight portfolios twice (transport and DC); in each state it enumerates
the vertices of linear merit-order cost regions over a feasible injection
polygon. This benchmark does not rely on the Pyomo or JuMP algebraic models.

Six independently assembled sparse SciPy/HiGHS solves passed the primal
audit (status, complete domains, capacity, balance, reference angle,
conditional residual, investments, weighted cost and unserved power)
and enumeration. The binary objectives and portfolios and the LP
objective fixture are in `examples/validation/tep_reference_objectives.json`.
Comparison uses 0.10 EUR objective tolerance, 1e-5 MW feasibility tolerance;
alternative optimal dispatches need not be identical. Local Python unit
tests (44) and base data builder tests (8) passed. Pyomo, JuMP and
full Quarto rendering are exercised by the repository CI, rather than
claimed as locally executed. No change to the dependency lockfiles.

Main mathematical limitation: static intact DC, continuous independent
dispatch, synthetic AC triangle, fixed generation investments and
cost-only proxies. Unequal-reactance or islanded graphs need a different
independent benchmark and/or M bounds. The relaxation has fractional
nonphysical investments; evaluating transport-selected topology in
DC is required for meaningful comparison. All six cases have zero ENS,
so avoided redispatch, not improved security, explains the benefit.
