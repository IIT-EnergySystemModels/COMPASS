"""Generate unexecuted Binder notebooks from the existing Quarto example cells.

Optional execution uses an independent Jupyter kernel for each requested
language. The source of teaching code remains the QMD files.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from decimal import Decimal as D
from pathlib import Path

from render_smoke import read_metric, require, COST_TOL

ROOT = Path(__file__).resolve().parents[1]
ED = ROOT / "chapters/02-economic-dispatch"
OUTPUT = ROOT / "examples/notebooks"
DATA = ROOT / "examples/data/compass_16g/variants/16G-ED"
CONFIG = {
    "python": ("03-example-in-python.qmd", "compass-python", "Python (COMPASS)"),
    "julia": ("04-example-in-julia.qmd", "julia-1.12", "Julia 1.12"),
}


def cell(cell_type, content, ordinal):
    identifier = hashlib.sha256(f"{ordinal}:{content}".encode()).hexdigest()[:12]
    result = {"cell_type": cell_type, "id": identifier, "metadata": {},
              "source": content.splitlines(keepends=True)}
    if cell_type == "code":
        result.update(execution_count=None, outputs=[])
    return result


def generate(language):
    """Extract executable chunks and neighboring prose into an unexecuted notebook."""
    filename, kernel, display = CONFIG[language]
    source = (ED / filename).read_text(encoding="utf-8")
    # Only exact executable chunk headers, not illustrative fenced listings.
    chunks = re.split(r"^\x60\x60\x60\{" + language + r"\}\s*\n(.*?)^\x60\x60\x60\s*$", source,
                      flags=re.MULTILINE | re.DOTALL)
    require(len(chunks) >= 3, f"{language}: no executable examples")
    cells = []
    for ordinal, content in enumerate(chunks):
        content = content.strip() + "\n"
        if content.strip():
            cells.append(cell("code" if ordinal % 2 else "markdown", content, ordinal))
    notebook = {
        "cells": cells, "metadata": {
            "kernelspec": {"display_name": display, "language": language, "name": kernel},
            "language_info": {"name": language},
        }, "nbformat": 4, "nbformat_minor": 5,
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    path = OUTPUT / f"16G-ED-{language}.ipynb"
    path.write_text(json.dumps(notebook, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Generated {path.relative_to(ROOT)} ({sum(c['cell_type'] == 'code' for c in cells)} code cells)")
    return path


def execute(language, path):
    """Execute a fresh kernel in the notebook's directory and verify stdout."""
    import nbformat
    from nbclient import NotebookClient
    manifest = json.loads((DATA / "manifest.json").read_text())
    notebook = nbformat.read(path, as_version=4)
    client = NotebookClient(notebook, timeout=180, kernel_name=CONFIG[language][1],
                            resources={"metadata": {"path": str(path.parent)}}, allow_errors=False)
    result = client.execute()
    streams = [
        item["text"] for c in result.cells if c.cell_type == "code"
        for item in c.get("outputs", []) if item.output_type == "stream" and item.name == "stdout"
    ]
    output = "\n".join(streams)
    require("Status: optimal" in output and "Status with excess demand: infeasible" in output,
            f"{language}: missing expected statuses")
    cost = read_metric(output, r"Total cost: EUR ([\d,.]+)", language)
    require(abs(cost - D(manifest["hand_merit_order_cost_EUR"])) <= COST_TOL,
            f"{language}: unexpected cost {cost}")
    print(f"Fresh {language} kernel passed all notebook cells; cost EUR {cost}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language", choices=["python", "julia", "both"], default="both")
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    for language in CONFIG if args.language == "both" else [args.language]:
        path = generate(language)
        if args.execute:
            execute(language, path)
