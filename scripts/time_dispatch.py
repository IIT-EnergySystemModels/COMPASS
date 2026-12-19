"""Measure the ED pilot after imports and one explicit warm-up solve."""
import time

started = time.perf_counter()
import argparse
import csv
import importlib.metadata
import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples/python"))
from dispatch_model import build_model, load_case, solve_model, suite

import_seconds = time.perf_counter() - started


def timed(case):
    start = time.perf_counter()
    model = build_model(case)
    built = time.perf_counter()
    result = solve_model(case, model)
    done = time.perf_counter()
    return built - start, done - built, result.status


def main(output):
    cases = suite(load_case())
    print(f"Python {platform.python_version()}, Pyomo {importlib.metadata.version('pyomo')}, "
          f"highspy {importlib.metadata.version('highspy')}; import/setup {import_seconds:.3f}s")
    rows = []
    build, solve, status = timed(cases["base"])
    rows.append(("python", "warmup", "base", build, solve, build + solve, status))
    for label, case in cases.items():
        build, solve, status = timed(case)
        rows.append(("python", "warmed", label, build, solve, build + solve, status))
        if build + solve > 5:
            print(f"ADVISORY: {label} took {build + solve:.3f}s (5s ordinary-case target)")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["language", "phase", "case_id", "build_s", "solve_extract_s", "total_s", "status"])
        writer.writerows(rows)
    print(f"Python warm-up: {rows[0][5]:.3f}s; maximum warmed case: {max(r[5] for r in rows[1:]):.3f}s")
    print(f"Timing results: {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)
