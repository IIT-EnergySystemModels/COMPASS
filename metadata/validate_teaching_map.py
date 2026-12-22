"""Check current book coverage while retaining the historical teaching plans.

The original maps span several accepted chapter revisions and are not a live
inventory. Check their path/lesson integrity and the generated source inventory;
do not reimpose the initial 28-file scope or Chapter 10 deferral.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from book_references import collect, content, INVENTORY


def read(name):
    with (ROOT / "metadata" / name).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate():
    lessons = read("teaching_lesson_map.csv")
    sections = read("teaching_section_map.csv")
    baseline = read("section_inventory.csv")
    _, _, current = collect()
    live = {(page, path) for _, page, path, _ in current}
    ids = {row["lesson_id"]: row for row in lessons}
    require(len(ids) == len(lessons), "Duplicate lesson ID")
    require({row["chapter"] for row in lessons} == {f"{n:02d}" for n in range(1, 12)},
            "Missing or unexpected lesson chapter")
    original = {row["section_id"]: row for row in baseline}
    require(len(original) == len(baseline), "Duplicate baseline section ID")
    # Historical map rows still need valid IDs and a real location in the book.
    for row in sections:
        sec = row["section_id"]
        require(sec in original, f"Unknown baseline section {sec}")
        require(row["lesson_id"] in ids, f"Unknown lesson for {sec}")
        require(sec.startswith(ids[row["lesson_id"]]["chapter"] + "."), f"Lesson chapter mismatch: {sec}")
        require((row["parent_page"], row["section_path"]) in live,
                f"Historical section no longer has a live source: {sec}")
    actual = content()[2]
    require(INVENTORY.read_text(encoding="utf-8") == actual,
            "Book source inventory is stale; run python scripts/book_references.py")
    return lessons, sections, current


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lesson", help="Show the historical plan for a lesson ID")
    args = parser.parse_args()
    lessons, sections, current = validate()
    if args.lesson:
        row, = [row for row in lessons if row["lesson_id"] == args.lesson]
        print(f"Historical teaching plan: {row['lesson_id']} | {row['lesson']} | {row['case_id']}")
        for section in sections:
            if section["lesson_id"] == args.lesson:
                print(f"  {section['stages']}: {section['section_path']}")
                print(f"    {section['placement']}")
    else:
        print(f"Validated {len(current)} live source files and {len(lessons)} historical lesson IDs.")
        print("See book_source_inventory.csv and the master plan for current coverage and acceptance.")


if __name__ == "__main__":
    main()
