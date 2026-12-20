# Chapter 5 review: hydrothermal scheduling

## Source and scope

- Primary: Andrés Ramos, [Medium-Term Stochastic Hydrothermal Coordination
  Model](https://pascua.iit.comillas.edu/aramos/presentaciones/MOD_7_8.pdf),
  January 2026. Pinned edition in the source manifest; PDF page 3 references,
  pp. 8–11 operation and planning; p. 16 hydraulic constraints; pp. 33–48
  stochastic coordination and tree; p. 49 Iceland case; pp. 51–72 model and
  marginal water value; p. 85 numerical water-value exercise. Chapter 4's
  stochastic concepts are reused.
- Relevant references named in the lecture: de Queiroz (2016), Labadie
  (2004), Latorre et al. (2007), Gómez-Pérez et al. (2024), Cerisola et al.
  (2012) and Dueñas et al. (2018). Bibliographic records checked against
  publisher/author institution or DOI. They are cited for the supported
  scope, not as data sources for COMPASS. No lecture figures or external
  source code copied.
- Preserve the existing chapter page and Description/Formulation sections;
  complete and include the two previously unlinked Python/Julia example files.
  Figure and exercises are within the Julia example section. No chapter 1–4 content
  changes. No edits to raw/canonical or materialized ED/UC/STO case data.
- Author selected seven-day continuous dispatch plus a small tree and
  explicitly synthetic physical reservoir volumes/conversion. No hydraulic
  connectivity or measured volume is available. A one-reservoir equivalent
  is the implemented example; multireservoir/pumped physical modelling is
  discussed but not implemented.

## Study assumptions and data

All 22 assets and all 168 hours remain in the model. The deterministic reference
is WS029, selected for its substantial thermal generation requirement. All
thermal units are continuously dispatchable at zero minimum and up to available
power; no commitments, reserve constraints, ramp rates or network. All storage
assets retain rated power, bounds, efficiency and source interval MWh inflows;
charge and discharge use continuous within-interval utilisation fractions,
not exact binary exclusivity. Spillage is bounded by the interval natural
inflow. The unserved-energy penalty is EUR 3000/MWh.

The tree has a unique common WS029 day one. WS003, WS021 and WS029 from hour 25
to 168 have weights 0.5, 0.3, 0.2. Revelation occurs at the boundary between
day one and day two, not hour by hour. These are hybrid paths and assumed
conditional weights; no probability estimation is implied. The perfect
information case copies that exact common-input day for all paths and
permits independent decisions. The expected-input and incomplete mean
scenarios are excluded.

The synthetic physical reservoir has constant conversion 250 MWh/hm3,
initial and terminal 2.68 hm3, bounds 0–5 hm3. Each natural inflow volume is
the canonical StorageHydro MWh divided by 250; turbine output times duration
is conversion times released water volume. Conversion chosen as a round
teaching factor; not a site-specific head, efficiency, measured volume or
hydraulic characteristic. The physical case replaces, rather than duplicates,
the StorageHydro energy state. Other storage remains electrical-equivalent.
Only the physical-cyclic variation uses physical volumes; the tree uses the
equivalent MWh representation.

## Independent reference (SciPy 1.17.0 sparse LP)

| Case | Variables | Constraint rows | Objective (EUR) |
|:-----|----------:|----------------:|----------------:|
| cyclic | 5880 | 1348 | 17947070.554003 |
| free_hydro | 5880 | 1345 | 17662945.643823 |
| extra_initial | 5880 | 1348 | 17947043.554003 |
| tree | 15960 | 3660 | 11750222.726020 |
| perfect_info | 17640 | 4044 | 11733234.096766 |
| physical_cyclic | 5880 | 1516 | 17947070.554003 |

All cases have zero unserved energy in the independent solution. The model
contains no integrality constraints. Free hydro endpoints reduce the
deterministic objective by EUR 284124.910180, but compare different end
states. Initial inventory +1 MWh, fixed original target, reduces cost by
EUR 27 and matches the energy-equivalent balance dual (-27 EUR/MWh).
Physical volume balance dual is -6750 EUR/hm3; divide by the illustrative
conversion to compare energy-equivalent marginal costs. Matched tree minus
perfect information cost is EUR 16988.629255.

The objective fixture is small; reference affine rows are regenerated directly
from the mathematical formulation, not Pyomo/JuMP. The validator compares
actual variable domains, sparse constraint/objective coefficients, all primal
residuals, probability and topology inputs, objectives, shortages and two
actual LP duals. Alternative optimal dispatch and inventory allocations are
not required to coincide; both must be feasible and match the independent
optimal objective. The physical and electrical formulations must have
equivalent objective and marginal water value for the selected constant
conversion.

## Shared notation maintenance

Added eStoragePowerShare (dimensionless upper-bound row) and activated
the previously reserved physical-water vocabulary. The inherited dictionary
already contained two duplicated mathematical stems: line investment z
and storage mode z, and rolling-window w and objective weight w. Reserve
z^{line} for the future line-investment variable and w^{obj} for the
comparison-adapter weight, preserving the earlier chapter equations.
The existing e_c subset is explicitly allowed by the checker. Corrected
the Chapter 4 constraint-index metadata: the decision-family tag is
a comparison-table key, not a mathematical set; base sc;n;t applies
to the Chapter 4 thermal links, and later chapters can extend as needed.
No earlier chapter files were changed.

## Reproduce and review

```sh
python examples/data/compass_16g/build_hyd_case.py --check
uv run --locked python examples/python/hydrothermal.py hyd-python
julia --project=. examples/julia/hydrothermal.jl hyd-julia
python examples/validation/hyd_reference.py hyd-python hyd-julia
```

Regenerate the independently solved objective fixture with SciPy only after
an intentional reviewed change: python examples/validation/hyd_reference.py
--regenerate. No SciPy dependency added to the locked book environment.

- [x] Independent sparse LP solves, data regeneration and unit tests.
- [ ] Actual Pyomo/JuMP suite, dual and direct coefficient comparison in CI.
- [ ] Clean Quarto render and existing regressions.
- [ ] Author/student review; reviewer assignment open.
- [ ] Binder checks only in final book-wide review. Chapter 10 remains
  deferred until after Chapter 11 and supplementary research.
