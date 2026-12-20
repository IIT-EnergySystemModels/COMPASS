"""Validate the COMPASS vocabulary and regenerate its chapter map (stdlib only)."""

from __future__ import annotations

import argparse
import csv
import io
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHAPTERS = ("01", "02", "03", "04", "05", "06", "07", "08", "09", "11")
CONTEXT = {
    "01": "Naming examples; operating interval, generator",
    "02": "Deterministic single-node ED; retain n",
    "03": "Chronological UC; thermal t, storage e, eligible gu/gd as applicable",
    "04": "Add sc only to scenario-dependent decisions or data",
    "05": "Add sc if stochastic; use r for physical water model if selected",
    "06": "Candidate assets and weighted operating states; sc only if stochastic",
    "07": "Use direct-model axes; k for cuts and algorithm iteration",
    "08": "Add b to nodal demand/balance; l for line flow",
    "09": "Add candidate circuits ln; weighted states and optional sc",
    "11": "Add y and h for planning years and information nodes; w for rolling-window algorithm",
}
PREFIX = {"parameter": "p", "variable": "v", "objective": "e", "constraint": "e"}
UNITS = {
    "1", "MW", "MWh", "h", "EUR", "EUR/MWh", "EUR/h", "EUR/event", "MW/h",
    "hm3", "MWh/hm3", "EUR/MW/year", "EUR/MW", "EUR/circuit/year",
    "EUR/circuit", "p.u.", "MVA", "rad", "year", "variable-dependent", "cut-dependent",
}
FIELDS = (
    "identifier", "kind", "symbol", "indices", "domain", "unit", "meaning",
    "convention", "first_chapter", "chapters", "source_alias", "status",
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def read_rows(name: str) -> list[dict[str, str]]:
    with (ROOT / name).open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        rows = list(reader)
        require(bool(rows), f"{name}: empty file")
        for index, row in enumerate(rows, start=2):
            require(None not in row and all(row.values()), f"{name}:{index}: missing/extra value")
        return rows


def validate(rows: list[dict[str, str]]) -> None:
    known: dict[str, dict[str, str]] = {}
    symbols: set[str] = set()
    for row in rows:
        name, kind = row["identifier"], row["kind"]
        require(tuple(row) == FIELDS, "Unexpected dictionary schema")
        require(name not in known, f"Duplicate identifier: {name}")
        known[name] = row
        if kind in ("set", "subset"):
            require(name == "e_c" or bool(re.fullmatch(r"[a-z]{1,2}", name)), f"Invalid set name: {name}")
        else:
            require(kind in PREFIX, f"{name}: unknown kind")
            require(bool(re.fullmatch(PREFIX[kind] + r"[A-Z][A-Za-z0-9]*", name)), f"{name}: invalid prefix")
        if kind not in ("objective", "constraint"):
            require(row["symbol"] not in symbols, f"Duplicate mathematical stem: {row['symbol']}")
            symbols.add(row["symbol"])
        require(row["unit"] in UNITS, f"{name}: unexpected unit")
        chapters = row["chapters"].split(";")
        require(all(ch in CHAPTERS for ch in chapters), f"{name}: invalid or deferred chapter")
        require(chapters == sorted(set(chapters)), f"{name}: chapters must be unique and ordered")
        require(chapters[0] == row["first_chapter"], f"{name}: inconsistent first chapter")
        require(row["status"] in ("core", "proposed"), f"{name}: invalid status")

    # Physical/model context axes precede asset axes; k/w are algorithm axes.
    context_axes = {"y": 0, "h": 0, "sc": 1, "n": 2}
    for name, row in known.items():
        indices = [] if row["indices"] == "-" else row["indices"].split(";")
        require(len(indices) == len(set(indices)), f"{name}: repeated base axis")
        if row["kind"] == "set":
            require(not indices, f"{name}: independent set has indices")
        if row["kind"] == "subset":
            require(len(indices) == 1, f"{name}: subset must declare parent")
        for axis in indices:
            require(axis in known and known[axis]["kind"] in ("set", "subset"), f"{name}: unknown axis {axis}")
            require(set(row["chapters"].split(";")) <= set(known[axis]["chapters"].split(";")), f"{name}: axis {axis} absent from a planned chapter")
        if row["kind"] not in ("set", "subset"):
            ranks = [context_axes.get(axis, 3) for axis in indices]
            require(ranks == sorted(ranks), f"{name}: noncanonical index order")

    # Explicit cross-chapter invariants for the units and UC choices.
    invariants = {
        "pDemand": ("MW", "n"),
        "pDuration": ("h", "n"),
        "vOutput": ("MW", "n;g"),
        "vOutputAboveMin": ("MW", "n;t"),
        "vUnservedPower": ("MW", "n"),
        "pOperReserveDw": ("MW", "n"),
        "vReserveDown": ("MW", "n;gd"),
        "eOperReserveDw": ("MW", "n"),
        "eBalance": ("MW", "n"),
        "vCommitment": ("1", "n;t"),
        "vStartup": ("1", "n;t"),
        "vShutdown": ("1", "n;t"),
        "pStartupCost": ("EUR/event", "t"),
        "pShutdownCost": ("EUR/event", "t"),
        "vStorage": ("MWh", "n;e"),
        "pEnergyInflow": ("MWh", "n;e"),
        "pVariableCost": ("EUR/MWh", "g"),
        "pScenarioProbability": ("1", "sc"),
        "pTimeWeight": ("1", "n"),
        "eTotalCost": ("EUR", "-"),
    }
    for name, (unit, axes) in invariants.items():
        require(name in known and (known[name]["unit"], known[name]["indices"]) == (unit, axes), f"{name}: violated core invariant")
    for row in read_rows("notation_migration.csv"):
        for target in row["canonical_identifiers"].split(";"):
            require(target in known, f"Unknown migration target: {target}")
    audit = read_rows("uc_dimensional_review.csv")
    require(len({row["id"] for row in audit}) == len(audit), "Duplicate audit ID")
    require(all(row["status"] in ("open", "resolved") for row in audit), "Unknown audit status")


def chapter_map(rows: list[dict[str, str]], chapters: tuple[str, ...]) -> str:
    buffer = io.StringIO(newline="")
    fields = ["chapter", "identifier", "kind", "symbol", "base_indices", "unit",
              "introduction", "status", "chapter_context"]
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for ch in chapters:
        for row in rows:
            if ch in row["chapters"].split(";"):
                writer.writerow({
                    "chapter": ch, "identifier": row["identifier"], "kind": row["kind"],
                    "symbol": row["symbol"], "base_indices": row["indices"],
                    "unit": row["unit"], "introduction": "new" if ch == row["first_chapter"] else "reused",
                    "status": row["status"], "chapter_context": CONTEXT[ch],
                })
    return buffer.getvalue()


def unit_checks() -> None:
    examples = (
        (100 * 0.5 * 50, 2500),
        (100 * 1 * 50, 5000),
        (20 * 0.5, 10),
        (300 * 1, 300),
        (10 * 0.5 * 0.9, 4.5),
        (50 * 0.5 * 3, 75),
        (50 * 0.5 * 3 * 0.4, 30),
    )
    for actual, expected in examples:
        require(math.isclose(actual, expected), f"Unit check failed: {actual} != {expected}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-map", action="store_true")
    parser.add_argument("--chapter", choices=CHAPTERS)
    args = parser.parse_args()
    rows = read_rows("notation.csv")
    validate(rows)
    unit_checks()
    content = chapter_map(rows, CHAPTERS)
    path = ROOT / "notation_chapter_map.csv"
    if args.write_map:
        path.write_text(content, encoding="utf-8")
    require(path.exists() and path.read_text(encoding="utf-8") == content,
            "Chapter map stale: run --write-map")
    if args.chapter:
        print(chapter_map(rows, (args.chapter,)), end="")
    else:
        print(f"Validated {len(rows)} names; {len(content.splitlines()) - 1} chapter mappings; 7 unit checks.")


if __name__ == "__main__":
    main()
