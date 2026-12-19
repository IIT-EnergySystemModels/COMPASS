# Teaching review checklist

Copy the relevant checklist into each chapter or independent lesson PR.
The reviewer remains unassigned until the authors decide. Mark an item
not applicable with an explicit reason, not by silently dropping it.
This checklist complements the consolidation plan's chapter definition of
done. It is not evidence that the current placeholders or examples pass.

## Scope and continuity

- [ ] Existing chapter/section paths, published order and headings retained.
- [ ] Reference case ID and predecessor documented; actual data version,
  selection and extension assumptions are traceable.
- [ ] Relevant stages from the teaching section map are covered in their
  specified files; no unnecessary duplicate content.
- [ ] Chapter 10 is deferred until after Chapter 11 and receipt of author
  research; no later-chapter dependencies introduced into Chapter 11.

## 1–3. Decision, outcomes and data

- [ ] Concrete decision-maker, decision horizon, known information and
  consequences are described; a practical application is dated and sourced
  or explicitly labeled an illustrative case.
- [ ] Two or three measurable learning outcomes explain what the reader can
  formulate, calculate, interpret or verify.
- [ ] Previous formulation and changes are explained with a relevant
  reference-case variant comparison.
- [ ] Small input table/plot is generated from the actual shared inputs,
  with units, IDs and source. Missing quantities and synthetic extensions
  are distinguished from observed or original data.
- [ ] A prediction or hand-check question precedes the solver result.

## 4. Formulation and attribution

- [ ] Sets/subsets, parameters, variables, objective, constraints and
  domains use the common dictionary and consistent signs and units.
- [ ] Each equation has meaning and, where appropriate, a globally unique
  Quarto label and common code name; labels and links resolve.
- [ ] Model class, assumptions, information timing, boundary conditions
  and exclusions match the actual runnable model.
- [ ] Duration, event costs, probabilities, weights and cost timing are
  distinguished where relevant; any new notation is registered.
- [ ] Relevant Ramos lecture cited with exact edition/PDF locator in
  attribution evidence; original cited sources acknowledged and verified
  for their actual claim. Direct reuse assessed separately.
- [ ] Existing UC dimensional audit resolved where it applies; no hidden
  changes to the selected mathematical meaning.

## 5–6. Implementation and results

- [ ] Pyomo and JuMP use the same materialised input, case version,
  assumptions, objective/constraints and sensitivity.
- [ ] Both languages can be run independently. Excerpts match the tested
  scripts; named components and inputs are traceable to the formulation.
- [ ] Both report solver status, output units and case identity; solution
  reading is conditioned on appropriate status.
- [ ] Independent check verifies feasibility, objective reconstruction,
  balances, state conservation, costs or algorithmic bounds as applicable.
- [ ] Numerical comparison tolerances and alternate optimal solutions
  are handled explicitly; differing decisions are explained, not hidden.
- [ ] Result interpretation answers the opening decision and prediction,
  using a labeled shared table or plot. No invented results.
- [ ] Any optional or simplified runnable formulation is clearly identified.

For Introduction, a link to the first paired ED example satisfies the
paired-run placement; for Good Optimisation Modelling Practices, paired
diagnostic checks on copies of the inherited model satisfy this section.

## 7–8. Scale, exercise and review

- [ ] Identify the dimensions, bottleneck and mitigation with a specific
  trade-off. Cite computational evidence for quantitative performance claims.
- [ ] At least one controlled exercise asks for a prediction, rerun and
  explanation; expected invariant/range/solution is verified and stated
  with conditions.
- [ ] Link to the next appropriate existing topic; no unverified results or
  missing/deferred content presented as complete.
- [ ] English prose, terminology, accessible figure/table labels, citation
  links, formula references and code are reviewed.
- [ ] Online rendering and example runtime are tested at the implementation
  milestone. Full book execution is not inferred from an isolated script.
- [ ] Outstanding assumptions, evidence gaps and approval decisions are
  documented in the PR.
