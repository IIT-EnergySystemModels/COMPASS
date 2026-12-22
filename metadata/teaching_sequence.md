# COMPASS teaching sequence (Step 5)

## Purpose and scope

This guide defines a repeatable student experience for *The Energy Modeller's
Compass*. The audience is students learning to formulate and implement energy
and power system optimisation models. A reader should be able to identify a
decision, explain a model, predict a result, run either implementation, check
the result and identify limitations of the formulation.

Apply this sequence to the existing 11 numbered chapters. Preserve the
published order and separate Economic Dispatch language pages. Methods
chapters apply the sequence to each independent method or exercise.
This is the original Step 5 teaching plan: the authored book now includes
all three aggregation sections and the advanced topics. The original
28-section planning maps below preserve planning evidence. Use the generated
[book source inventory](book_source_inventory.csv) and [reference map](book_reference_map.csv)
for current source placement; use the master plan for current acceptance.

This is an editorial working agreement. It does not determine final dataset
variants, investment assumptions, a network size, numerical solutions or new
formulations. Use the existing `16g` case as the common reference, not a
16-bus system. The data audit (Step 6), dispatch pilot (Step 7), result
comparison (Step 8) and online rendering (Step 9) follow separately.

### Working documents

| Document | Function |
|---|---|
| [chapter_template.md](templates/chapter_template.md) | Copy-ready Quarto-compatible drafting blocks and paired implementation outline |
| [teaching_lesson_map.csv](teaching_lesson_map.csv) | Lesson-level plan: decision, predecessor, prediction, exercise, comparison and scaling question |
| [teaching_section_map.csv](teaching_section_map.csv) | Exact placement of the eight stages in the existing 28 included files |
| [teaching_review_checklist.md](teaching_review_checklist.md) | Reusable acceptance checklist for each chapter or independent topic PR |
| [notation.csv](notation.csv), [notation.md](notation.md) | Common names, index order, types, units and conventions |
| [lecture_section_map.csv](lecture_section_map.csv), [attribution_map.csv](attribution_map.csv), [reference_register.csv](reference_register.csv) | Verified lecture locations, planned attribution, reference evidence and limitations |
| [section_inventory.csv](section_inventory.csv) | Original chapter structure, section outcomes and scope baseline |

The companion lesson map proposes exercises and testable qualitative outcomes.
No computed values or solver results are represented as observations. During
chapter drafting, replace hypotheses with results and cite the exact sources
that support them. Carry the chapter's reference edition, PDF page, original
source acknowledgement and adaptation note from the source registers.

## The eight stages

| Stage | What the reader does | Required evidence in the draft |
|---|---|---|
| 1. Decision and relevance | Identify who decides, when, what is known and what can change | One practical decision with a decision horizon, stakeholder, objective, consequence, source and date; distinguish illustration from actual use case |
| 2. Connection and outcomes | Recognise the previous model and what changes | Named predecessor/variant; retained and changed assumptions; 2–3 observable outcomes |
| 3. Inspect and predict | Inspect small input tables and make a prediction by hand | One shared data source, selection/extension description, units, and a calculation or testable hypothesis before solving |
| 4. Formulate | Translate the decision into sets, parameters, variables, objective and constraints | Relevant notation dictionary subset, dimensions, physical interpretation, problem class, omissions and source attribution |
| 5. Implement | Read, validate, build, solve and report using either language | Matching Python/Pyomo and Julia/JuMP examples, same inputs and assumptions, solver status and named components |
| 6. Interpret and verify | Explain the result rather than just print it | Common output table or plot, comparison to prediction and independent check of costs, feasibility, residuals or bounds |
| 7. Explain scale | Identify how the computational burden changes | Relevant growth dimensions, bottleneck, at least one mitigation, fidelity/complexity trade-off and citations for quantitative claims |
| 8. Experiment and continue | Change one input or assumption, rerun, explain and connect to the next topic | A controlled change, prediction, reproducible instructions, expected invariant/range/answer with conditions, and next-topic link |

The sequence is semantic, not a mandatory set of eight new headings. Keep the
existing top-level section titles. Combine steps into clear subsections where
that is better for readability. For introductory concepts, introduce the
existing ED example instead of solving a duplicate model. For diagnostic
lessons, replace a new model with the inherited model and show how a
controlled failure is observed and repaired.

### Stage 1: decision and practical application

Begin with a short paragraph, not with a catalogue of model equations.
Specify the actor and decision (e.g., a day-ahead scheduler choosing thermal
commitment), the relevant horizon and what is known at that moment. State a
consequence of ignoring the new constraint or choosing a poor action.
Explain a real application on evidence. A lecture's historical example can
be used if dated and attributed. A constructed application must be called
illustrative. Do not imply the test case is a measured or current system,
that a real operator solves precisely the simplified formulation, or that
a market rule is current merely because it appeared in a lecture.

### Stages 2–3: build continuity and inspect the case

At the start of each lesson use a compact comparison:

| Model element | Inherited from predecessor | Added, removed or changed here |
|---|---|---|
| Generation assets | Reference asset IDs, relevant subset | Explicit selection or technology extension |
| Demand and time | Same original keys where possible | Document time-window/weight or scenario selection |
| Constraints / decisions | Physical relations carried forward | New decisions or information structure |
| Network / investment | Existing mappings where present | New topology or candidate data only when required |

Show a few actual records or a well-labeled summary generated from the
audited variant, not a separately typed teaching dataset. Include units
and stable IDs, and link the full shared input manifest when constructed.
Teach interval lengths, representative-state frequency, scenario
probabilities and annual accounting separately. If a demonstration omits
assets or constraints from the reference data, say which ones and why.
Ask for one useful calculation before the solve: a capacity feasibility
bound, a cost coefficient, expected cost, flow balance, state update,
or objective bound, as appropriate.

### Stage 4: mathematical formulation

- Order sets with their subsets, parameters, decision variables, objective
  and constraints. Show only symbols the lesson needs. Distinguish reused
  definitions and newly introduced or extended indices.
- Use the exact identifiers in the common notation dictionary in both
  languages, alongside readable mathematical symbols.
- Use MW, MWh, h and euros for electrical and monetary quantities. A power
  balance is in MW; costs and inventory integration use physical duration.
  Event costs occur once. Physical water-volume or network base units need
  explicit conversions where introduced.
- Introduce binary commitment only over the thermal subset `t`; nonthermal
  assets have their own operating constraints. Use explicit eligible reserve
  subsets where relevant. Check all terms' units and indices.
- Explain the objective's accounting boundary and each family of constraints,
  not just their algebra. State what is omitted and why. Distinguish the
  full conceptual formulation from a more limited runnable subset; the
  latter must be labeled as such.
- LP, MILP and decomposition bounds depend on the actual implemented
  formulation. Do not call a model a MILP if the runnable exercise relaxes
  the binaries, or claim integer recourse is handled by ordinary LP dual cuts.
- Cite the specific Ramos lecture and original source where evidence warrants.
  Preserve the existing UC audit; correct those issues in Chapter 3 with tests.
  Use globally unique equation/table/figure labels, retaining the shared
  code identifier. Use the same equations for both implementations.

### Stage 5: one lesson, two equivalent implementations

Use the same sequence in the two implementations:

1. Read the identical materialised variant inputs (stable IDs, same case
   version and transformation), with one selected perturbation for an exercise.
2. Validate keys, units, domains, capacities, time support, scenario totals
   or other data requirements relevant to the example.
3. Build the model in blocks using the same component names: sets, inputs,
   variables, objective, constraints. Show the parts relevant to this lesson.
4. Solve; report solver identity, relevant options, and termination status.
   Do not read a solution unless the chosen solver status permits it.
5. Report a shared output contract: case/variant and sensitivity, objective
   and unit, comparable physical decisions and derived checks. Preserve
   data keys rather than relying on row order.
6. Independently reconstruct cost and check constraints/relations. Compare
   the implementations with documented absolute and relative tolerances,
   and explain alternate optima, tolerances or incomplete solves as necessary.

Quarto placement follows the current layout. Economic Dispatch retains
its separate Python and Julia pages. Other chapters retain their existing
included sections; present matching code excerpts and links to reproducible
scripts in the same lesson. The precise execution strategy for a combined
Quarto page is reserved for Step 9; do not assume two executable languages
will work in one document. Static language-marked code excerpts with
paired scripts tested by CI and a shared verified result are an acceptable
design to evaluate. They must not be represented as executed Quarto chunks.
Do not create duplicated variant data or hard-coded output for the book.
Reuse common code where it clarifies the method; keep key model equations
visible. Teach either language independently, with the same interpretation.

### Stage 6: interpret and verify

Use a compact result table or a purposeful original plot generated from
the shared solved outputs. Keep axes, labels, units and conditions explicit.
Start with solver status, then the physical result, cost and its explanation.
Use a hand calculation or an independent benchmark rather than only comparing
two implementations (the same mistake could occur in both). Where multiple
optima exist, require equal objective within tolerance and feasible solutions;
only compare individual dispatch decisions exactly when an appropriate
tie-breaking policy or unique solution is established. Do not compare
economic duals of a MILP as if they were LP shadow prices. Where an LP dual
is interpreted, document sign, scaling and duration.

Useful evidence includes a balance residual in MW, storage conservation in
MWh, objective reconstruction in EUR, expected cost from scenario probabilities,
investment cost reconciliation, and valid lower/upper bounds from a direct
benchmark. Distinguish numerical tolerances from model approximation error.

### Stage 7: from teaching case to scale

State which dimensions multiply variable and constraint counts (assets,
intervals, scenarios, buses, lines, years, candidate decisions or cuts).
Explain what becomes difficult: continuous LP size, combinatorial commitment,
nonanticipativity, long storage memory, discrete investment, model bounds,
numerical conditioning or data validation, as appropriate. Discuss one
relevant remedy and its cost in complexity, assumptions or fidelity.
An algorithm's optimality guarantees require the corresponding assumptions;
a small example cannot establish superiority or runtime at real-system scale.
Support performance claims with cited studies and their experimental
conditions; otherwise give a qualified conceptual explanation.

### Stage 8: controlled exercise

One short guided exercise per independent lesson is the proposed minimum.
Ask students to predict, change a named input or assumption, rerun either
implementation and explain. Hold other inputs fixed. Provide a checkable
invariant or short answer after the question, preferably as a collapsible
answer or clearly labeled solution note in the published material; do not
hide required terms in the solution. If monotonicity is conditional, state
conditions rather than promising a change in the solution. The final
chapter development order differs from reading order: after Chapter 9,
the printed book leads to Chapter 10, but work on Chapter 10 waits until
Chapter 11 is complete. Use only verified navigation links at publication.

## Placement without changing the book structure

- Introduction: context and decisions in 01.01, prediction and LP reasoning
  in 01.02, coding conventions, comparison and a diagnostic in 01.03.
  Link to ED as the first complete paired solve.
- Standard description/formulation split (Chapters 2, 3, 4, 5, 6 and 9):
  context, predecessor, data and prediction in Description; formulation,
  results, scale and exercise in Formulation or the existing examples.
  For ED, stages 5–8 belong to each of the two independently usable language
  pages rather than requiring the reader to run both.
- Chapter 7: Benders and Lagrangian Relaxation each receive a full sequence,
  using their own benchmark and checks. Do not imply they have the same
  convergence guarantee.
- Chapter 8: common description/data, transport formulation and result,
  then DC extension and side-by-side comparison using the same network
  inputs. Common exercise and scale discussion conclude the DC section.
- Chapter 11: each of multi-year investment, rolling horizon and good
  optimisation modelling practices receives a full sequence, adapting
  implementation and verification to the topic. No dependency on unfinished
  Chapter 10 methods.
- Chapter 10: keep all existing file destinations and case IDs, but defer
  lesson questions, methods, equations, experiments and verification
  criteria until the supplementary research is provided. It receives the
  same general template at its final development milestone.

The [section map](teaching_section_map.csv) is the detailed placement
authority. Where a future chapter needs subheadings, apply the reusable
[template](templates/chapter_template.md); do not mechanically add repeated
headings or boilerplate. Verify each chapter against the
[review checklist](teaching_review_checklist.md).

## Validation

Run `python metadata/validate_teaching_map.py` at the repository root.
The standard-library-only validator checks coverage of the existing Quarto
includes, the 16 planned lesson units, their stage placement, source
section IDs, case labels and Chapter 10 deferral. It checks metadata
structure, not the truth of future results or completeness of current
chapter content. Source, model, code, data and render validation remain
gates for subsequent milestones.
