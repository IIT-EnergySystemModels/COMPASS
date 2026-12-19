# COmputational Models for Planning And Supporting energy Systems

**The Energy Modeller’s Compass: Decision-support modelling for energy systems**

This repository is structured as a Quarto book for bilingual Python and Julia examples in energy-system decision-support modelling.

You can read the book and follow the examples online at [COMPASS](https://iit-energysystemmodels.github.io/COMPASS/).

The source code is available in this repository, and you can run the examples locally or in Binder.

[![Static Badge](https://img.shields.io/badge/Book-stable-blue?style=flat&logo=quarto&logoSize=auto)](https://iit-energysystemmodels.github.io/COMPASS/)
[![Validate and render Quarto book](https://github.com/IIT-EnergySystemModels/COMPASS/actions/workflows/render-book.yml/badge.svg)](https://github.com/IIT-EnergySystemModels/COMPASS/actions/workflows/render-book.yml)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/IIT-EnergySystemModels/COMPASS/HEAD)

## Repository layout

```text
.
├─ _quarto.yml
├─ index.qmd
├─ chapters/
│  ├─ 01-chapter/
│  │  ├─ index.qmd
│  │  └─ 01-description.qmd
│  ├─ 02-chapter/
│  │  ├─ index.qmd
│  │  └─ 01-description.qmd
│  ├─ ...
│  ├─ 10-chapter/
│  │  ├─ index.qmd
│  │  └─ 01-description.qmd
│  └─ references.qmd
├─ examples/
│  ├─ data/
│  ├─ python/
│  └─ julia/
├─ binder/
│  ├─ environment.yml
│  ├─ postBuild
│  └─ start
├─ pyproject.toml
├─ uv.lock
├─ Project.toml
└─ .github/workflows/
   ├─ render-book.yml
   └─ test-examples.yml
```

## Local development

Chapters are organised as folders. Each chapter folder has an `index.qmd` file that defines the chapter and includes one numbered `.qmd` file per subchapter.

Install Quarto and uv, then install the Python and Julia environments:

```bash
uv sync --locked
uv run python -m ipykernel install --user --name compass-python --display-name "Python (COMPASS uv)"
julia --project=. -e 'using Pkg; Pkg.instantiate()'
julia --project=. -e 'using IJulia; IJulia.installkernel("julia", "--project=@.")'
```

Render the HTML book:

```bash
uv run --locked quarto render --to html --execute --no-cache --execute-daemon-restart
```

Run the example checks:

```bash
uv run python examples/python/dispatch_model.py
julia --project=. examples/julia/dispatch_model.jl
```

## Publishing and execution

GitHub Actions runs the reusable Python–Julia validation workflow and the clean Quarto rendering workflow in the same run. GitHub Pages deploys only from a push to `main` after both succeed. The clean render tests a temporary change to the shared ED demand and restores the input before producing publishable HTML.

Binder builds its bootstrap environment from `binder/environment.yml`. The `binder/postBuild` script installs the locked Python and Julia environments, registers both kernels and generates unexecuted notebooks from the Quarto examples. After build, open either notebook in JupyterLab and run it independently:

- [Economic Dispatch in Python (Binder)](https://mybinder.org/v2/gh/IIT-EnergySystemModels/COMPASS/HEAD?urlpath=lab/tree/examples/notebooks/16G-ED-python.ipynb)
- [Economic Dispatch in Julia (Binder)](https://mybinder.org/v2/gh/IIT-EnergySystemModels/COMPASS/HEAD?urlpath=lab/tree/examples/notebooks/16G-ED-julia.ipynb)

A first public Binder launch may take several minutes or be unavailable due to shared service limits. The separate Binder-compatible image test uses repo2docker to check fresh Python and Julia containers. For the workflow, acceptance targets, timing method and reproducibility limitations, see [Step 9: online execution and publication](metadata/render_reproducibility.md).
