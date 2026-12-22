# Step 9: online execution and publication

## Scope and runtime policy

The existing book chapter list and GitHub Pages URL remain unchanged.
All 11 chapters and the book-wide review are developed and merged through PR #27. The original ED
pilot has been extended with paired Python/Julia validation for UC,
stochastic UC, hydrothermal scheduling, GEP, decomposition, network models,
TEP, multi-year investment and rolling horizon. Chapter 10 uses independent
controlled reduction/replay checks rather than a new paired solver suite;
11.3 is an overview. The final book-wide review passed CI and the author confirmed manual hosted Binder validation on 22 December 2026; see the [master plan](COMPASS_consolidation_plan.md) for remaining release housekeeping and the limits of the evidence.
The ED-specific procedure below remains the input-change regression.

The shared acceptance case selections and synthetic fixtures now live in
`examples/data/compass_16g/acceptance/`. Both language loaders and the
independent Decimal reference read the same list. The materialized 16G-ED
base data and the Step 6 build manifest are unmodified. The new test files
are hashed in the Step 8 comparison bundle.

Use the locked Python and Julia environments (`uv.lock`,
`Manifest.toml`, and their project files). CI pins Quarto 1.11.9, uv 0.14.0,
CPython 3.12.16 and Julia 1.12.6 (the version written in the Julia manifest).
Binder pins Quarto and uv to the same versions and installs the
checksum-verified Julia 1.12.6 distribution. Binder's conda bootstrap
specifies Python 3.12, not an exact patch; `uv sync --locked` ensures
identical compatible Python dependencies. The conda/Jupyter server
bootstrap and GitHub Actions runner image are not fully byte-locked.
HiGHS defaults in both teaching implementations are one solver thread,
random seed zero, 30 s solve limit and 100,000 simplex iterations. The
limits are safety caps, not correctness criteria; nonoptimal
terminations fail closed. Future MIP teaching examples must also
explicitly define appropriate MIP gap/node/time policies.

## Measurement and provisional acceptance targets

| Measurement | Target | Method |
|---|---:|---|
| Ordinary case after warm-up | 5 s per language | Actual model build plus solve/extract time, separately reported |
| Complete iterative example | 15 s | End-to-end after warm-up; future chapter must measure |
| Single clean HTML render | 15 min after environment setup | Time each complete render; capture evidence |
| Cold installation and first compilation | Report separately | Time package installation/precompilation; record first model build/solve separately |

The GitHub workflow captures per-case timing CSVs from a single loaded
process per language, plus import/setup and first warm-up in the logs.
The rendered book is not benchmarked by solver log timings. These are
initial design targets, not regression failure thresholds. The per-solve
and CI job safety limits bound hangs after calibration. The 20-minute
individual render subprocess safety timeout is deliberately distinct
from the lower 15-minute design target. Runner provisioning, package
downloads and first Julia precompilation are excluded from the clean
render timer. The timing script includes the model-build call and
solver initialization/solve/result extraction; it does not isolate solver
native optimization time. Data loading, report writing and independent
validation are separate from these model timings. First-call
compilation can still appear in warmed cases with a new code path; do
not interpret these figures as solver-performance rankings.

For later chapters reduce the chronological window, scenarios or active
features before raising the target. Preserve case lineage and the
concept being taught. Larger research benchmarks should remain optional,
separate from default Quarto execution.

## Clean render and input invalidation

`_quarto.yml` disables automatic freezing and computational caching.
The workflow calls Quarto with explicit execution, no cache and a
fresh daemon. Project-root execution is declared in the project
configuration. This is necessary because a changed shared CSV or imported
model source may not invalidate a QMD source-keyed frozen result.

The disposable checkout runs three full HTML builds:

1. Original 16G-ED input. Verify both pages' *executed stdout*
   reports demand 3918.958365 MW and cost EUR 73312.368235
   (rounded display).
2. Increase demand by 1 MW, retaining other inputs. Neither QMD changes.
   Verify both show 3919.958365 MW and cost EUR 73397.268235.
   This is the independent EUR 84.90/MWh marginal unit times 1 MWh.
3. Restore the original CSV bytes in a `finally` block, render again,
   verify the exact displayed baseline and confirm no tracked data diff.
   Only this final HTML is eligible for publication.

The smoke check also verifies optimal/infeasible statuses, ED chapter
navigation, bibliography/equation reference anchors in completed ED pages,
and absence of unfinished placeholder comments in ED source. The full
Quarto render covers all 11 complete chapters, including the chapter-organised bibliography and book-wide cross-reference checks. The script writes
`render-evidence.json` to the GitHub run. The source-input change is
temporary, is not committed, and must be run in a disposable checkout.

## Publication gate

`render-book.yml` calls the existing `test-examples.yml` workflow as a
reusable job. It also runs the entire clean render independently. The
Pages deployment requires **both** jobs to succeed, on a push to main
only. A pull request or manual validation never publishes. The existing
example workflow remains manually runnable but does not duplicate
automatic runs. If branch protection names the previous standalone job
checks, review the new reusable-workflow job names before merging; no
repository rules or protections were changed.

## Binder and local execution

**Step 10 decision (19 December 2026):** defer the Binder-compatible image
check and independent hosted Binder sessions to the final book-wide review.
The Binder workflow remains manually dispatched. The standard fresh
Jupyter kernel, solver comparison and clean Quarto render checks continue
for every PR.

**First-version close-out (22 December 2026):** PR #27 and its post-merge
main validation passed, including Pages deployment. The [main render job](https://github.com/IIT-EnergySystemModels/COMPASS/actions/runs/51084999479/job/157739759577)
confirmed both fresh notebook kernels, 102 cited sources and 278 resolved
cross-reference links. The restored clean render took 329.490 s after
environment setup. Diego reported that manual Binder validation works.
This is author-confirmed hosted functional acceptance, not a record of a
separate repo2docker smoke run or a detailed per-language hosted-session log.
The independent Binder container check remains available for additional assurance.

The old environment installed the Python package named `julia`, which
does not install a Julia runtime. `binder/environment.yml` specifies only the Binder bootstrap. Keeping all
Binder configuration in `binder/` prevents repo2docker from selecting the
root Julia/Python project files as its own buildpack configuration.
`binder/postBuild` installs the Python lock, registers
`compass-python`, downloads the pinned Julia release and validates its
official SHA-256 checksum, instantiates the Julia manifest, registers
`julia-1.12` and generates two unexecuted notebooks. `binder/start` ensures
the Julia binary is on the session PATH. The notebooks are generated
from the actual QMD code cells; no duplicate teaching code is maintained.
The CI render job executes them in fresh kernels from the notebook
directory, using the same root-search logic students use. The separate
Binder-compatible image workflow constructs the repo2docker image and
executes Python and Julia notebooks in two distinct fresh containers.
Its cold build is intentionally not part of the Pages render budget;
public mybinder.org queue/resource availability is not under repository
control. A container check is not proof of a public hosted Binder
session. Confirm hosted launch separately when the service is available.

To try locally after installing the locked environments and kernels:

```sh
uv run --locked python scripts/notebook_smoke.py
uv run --locked python scripts/notebook_smoke.py --language python --execute
uv run --locked python scripts/notebook_smoke.py --language julia --execute
uv run --locked jupyter lab examples/notebooks
uv run --locked quarto render --to html --execute --no-cache --execute-daemon-restart
```

To reproduce CI timings:

```sh
uv run --locked python scripts/time_dispatch.py ed-python/timing.csv
julia --project=. scripts/time_dispatch.jl ed-julia/timing.csv
```

The existing 19 checker tests are retained. Three additional stdlib tests
check HTML output parsing, stale-output rejection and input mutation.
Independent reference checks remain separate from the render and timing
checks.

## Technical references

- [Quarto: Managing Execution](https://quarto.org/docs/projects/code-execution.html)
- [Quarto: render command options](https://quarto.org/docs/cli/render.html)
- [GitHub Actions: reusable workflows](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)
- [HiGHS: option definitions](https://ergo-code.github.io/HiGHS/stable/options/definitions/)
- [repo2docker: configuration files](https://repo2docker.readthedocs.io/en/latest/configuration/)
- [repo2docker: post-build actions](https://repo2docker.readthedocs.io/en/latest/configuration/actions/)
- [Julia release archives and checksums](https://julialang.org/downloads/oldreleases/)
