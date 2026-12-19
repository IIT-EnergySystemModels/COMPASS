# COMPASS reusable chapter drafting template

This is an editorial template, not a new published page. Copy the relevant
blocks into the existing included section(s) listed in
[teaching_section_map.csv](../teaching_section_map.csv). Replace all bracketed
prompts with verified content, or remove them. Do not change the existing
section heading. Use one sequence per independent method or lesson. Existing
Description, Formulation and example files may share the sequence. See
[teaching_sequence.md](../teaching_sequence.md) for placement and constraints.

## 1. Decision and relevance

[In two or three short paragraphs: identify the decision-maker, decision
horizon, information available, adjustable and fixed decisions, relevant
practical application and consequences of an inadequate model.]

[Add a dated citation to the relevant Ramos lecture and independently
attributed source as needed. Mark constructed examples as illustrative.
Do not claim a current operational rule without verification.]

## 2. From the previous model

[Name the predecessor, shared case version and this lesson variant. Introduce
the change in model scope and which earlier assumptions remain in effect.]

| Element | Retained | Changed in this lesson |
|---|---|---|
| Assets / demand | [IDs and source] | [selection or extension] |
| Time / scenarios | [original keys] | [window or probabilities] |
| Decisions / constraints | [prior model] | [new decisions or relations] |

After this lesson, the reader can:

- [observable outcome: formulate or compute]
- [observable outcome: interpret or compare]
- [optional outcome: validate or diagnose]

## 3. Reference-case inputs and prediction

[Link the materialised COMPASS-16G variant, transformation provenance and
shared data used by both languages. Show a small generated excerpt, not a
second manually transcribed dataset.]

| Input or identifier | Value / selected records | Unit | Meaning |
|---|---|---|---|
| [parameter] | [verified value] | [canonical unit] | [role] |

**Before solving:** [prediction question or hand calculation, with enough
data to answer; avoid revealing the answer here.]

## 4. Formulation

[Summarise boundary, physical assumptions, time/decision information and
omissions. Name the actual runnable model class and distinguish any optional
or full lecture formulation.]

### Sets and subsets

| Symbol | Code identifier | Meaning |
|---|---|---|
| [symbol] | [identifier] | [new/reused/extended set] |

### Parameters and variables

| Symbol | Code identifier | Index/domain | Unit | Meaning |
|---|---|---|---|---|
| [symbol] | [identifier] | [indices] | [unit] | [definition or extension] |

### Objective

[Provide objective with sign, unit and accounting interval. Name and explain
each material term and its duration, probability or weight factors.]

### Constraints

[Provide one equation family at a time, its physical meaning, indices and
units. Use the common eEquationName and unique Quarto label such as
eq-ed-balance, not a repeated eq-balance. Cite the verified source. State
what a binding constraint means. Use thermal subset t for base thermal UC.]

Example of the intended Quarto syntax, using the introductory ED balance
only as a formatting illustration (choose a unique label for your chapter):

```markdown
The balance (`eBalance`) in the single-node model is

$$
\sum_g gp_{ng} = D_n \qquad \forall n.
$$ {#eq-ed-balance}

Here, each term is in MW; the equation is enforced for every interval.
```

## 5. Implementation in Python and Julia

[Explain the common run contract: exact same case version and sensitivity,
solver and relevant options, input validation and output definitions. Link
each runnable script and any environment or run instructions once verified.
For Economic Dispatch use the two existing example pages. In other lessons
use adjacent code excerpts and executable scripts; Step 9 will establish
the rendering mechanism. Do not use untested mixed executable chunks.]

| Stage | Python / Pyomo | Julia / JuMP |
|---|---|---|
| Read and validate | [shared case path, validation] | [same path, same validation] |
| Construct model | [key named variables/constraints] | [equivalent model components] |
| Solve | [solver, accepted statuses] | [solver, accepted statuses] |
| Report and check | [common output schema] | [same schema and checks] |

[Show equivalent language-marked code excerpts or link the verified runnable
examples. Explicitly explain any intentional representation difference.
Do not paste unverified solver output.]

## 6. Results and verification

[Report actual output after testing. Include case ID, scenario/time extent,
solver status, objective unit, input version and other conditions that affect
interpretation.]

| Check or result | Unit | Python | Julia | Independent reference / tolerance |
|---|---|---|---|---|
| [status] | — | [actual] | [actual] | [expected status] |
| [objective] | [unit] | [actual] | [actual] | [hand calculation/benchmark] |
| [physical or algorithmic check] | [unit] | [actual] | [actual] | [residual/bound/invariant] |

[Insert a result plot only where it explains the decision: match axes, units,
scenario, weights and case across languages.]

[Explain a binding constraint, marginal response, decision trade-off or
algorithmic bound; compare to the prediction. State limitations and whether
alternate optimal solutions are possible. Where applicable, reconstruct cost
and check power/energy/water conservation, information consistency or bounds.]

## 7. Computational challenges at scale

[Estimate relevant model dimensions from the actual formulation. Explain
the cause of computational difficulty, one possible remedy, and what the
remedy changes or sacrifices. Support quantitative performance or method
comparisons with verified citations. Do not extrapolate toy-case runtime.]

## 8. Experiment and next lesson

[Name one controlled perturbation, the unchanged inputs, prediction,
rerun procedure in either language and the comparison students should make.
State conditions, including alternative optima where relevant.]

Use a solution/check that the reader can reveal after attempting the exercise.
For example, the following is a Quarto drafting pattern, not a tested result.

```markdown
::: {.callout-tip collapse="true"}
## Check your answer

[Expected range, invariant, derivation or short verified solution.
Explain what a different feasible result might mean.]
:::
```

[Link to the next existing section or chapter and explain which assumption
or decision it adds. If the next content is still deferred, do not include
unverified material. Complete Chapter 10 after Chapter 11 development while
keeping the published book order.]

## Specialisations

- Introduction: reuse the ED variant, small hand calculations and coding
  conventions. Link to the full paired ED example; do not create a redundant
  solver example.
- Benders / Lagrangian relaxation: insert algorithm pseudocode, bound
  directions, independent direct solve, stop criterion and feasible recovery
  as applicable. Do not conflate relaxed objectives and feasible cost.
- Transport / DC: same topology and operating records, show what the DC
  relation adds, then compare results under matched assumptions.
- Diagnostic practices: inherit an earlier validated model, perturb a copy,
  identify the observable failure, repair the copy, and verify the baseline.
- Aggregation Methods: use only after Chapter 11 and the authors'
  supplementary research; select methods and acceptance criteria then.
