"""Check and report stochastic decision metrics from one or both validated bundles."""
from __future__ import annotations

import argparse
from math import isclose
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
from sto_data import summarize


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories", nargs="+", type=Path)
    args = parser.parse_args()
    summaries = [summarize(directory) for directory in args.directories]
    for directory, summary in zip(args.directories, summaries):
        print(directory, summary)
    for other in summaries[1:]:
        for key in ("WS", "EV", "RP", "EEV", "EVPI", "VSS"):
            if not isclose(other[key], summaries[0][key], abs_tol=0.01, rel_tol=1e-8):
                raise ValueError(f"Stochastic metric {key} differs: {summaries[0][key]} != {other[key]}")
    print("Expected-cost reconstruction, policy consistency and stochastic metrics passed.")
