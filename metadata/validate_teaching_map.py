"""Check COMPASS lesson and section placement against the current book (stdlib only)."""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
META = ROOT / "metadata"
STAGES = set("12345678")
CHAPTERS = {f"{n:02d}" for n in range(1, 12)}
LESSON_FIELDS = (
    "decision_question", "application_context", "learning_outcomes",
    "data_and_prediction", "formulation_delta", "paired_run_and_verification",
    "interpretation", "scaling_challenge_and_tradeoff",
    "controlled_exercise", "expected_check",
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def read_csv(filename: str) -> list[dict[str, str]]:
    with (META / filename).open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    require(bool(rows), f"{filename}: empty register")
    for number, row in enumerate(rows, start=2):
        require(None not in row and all(value is not None for value in row.values()),
                f"{filename}:{number}: malformed row")
    return rows


def unique(rows: list[dict[str, str]], field: str, label: str) -> dict[str, dict[str, str]]:
    entries: dict[str, dict[str, str]] = {}
    for row in rows:
        key = row[field]
        require(bool(key) and key not in entries, f"{label}: missing or duplicated {field}: {key}")
        entries[key] = row
    return entries


def quarto_sections() -> list[tuple[str, str]]:
    """Read the simple existing book.chapters list and direct include shortcodes.

    This is intentionally not a general YAML/Quarto parser. If the book
    configuration is changed to nested lists or computed includes, update
    the check explicitly rather than silently omitting sections.
    """
    config = (ROOT / "_quarto.yml").read_text(encoding="utf-8")
    match = re.search(r"(?m)^  chapters:\s*\n((?:    - [^\n]+\n?)+)", config)
    require(match is not None, "Could not identify simple book.chapters list")
    pages = re.findall(r"(?m)^    - (\S+\.qmd)\s*$", match.group(1))
    require(len(pages) == 15, "Expected original 15 book pages; check scope")
    pairs = []
    for page in pages:
        page_path = ROOT / page
        require(page_path.is_file(), f"Missing Quarto page {page}")
        content = page_path.read_text(encoding="utf-8")
        for include in re.findall(r"\{\{<\s*include\s+([^\s>]+)\s*>\}\}", content):
            section = (page_path.parent / include).resolve()
            require(section.is_file(), f"Missing included section {section}")
            require(ROOT in section.parents, f"Include outside repository: {section}")
            pairs.append((page, section.relative_to(ROOT).as_posix()))
    require(len(pairs) == 28, f"Expected original 28 included sections, got {len(pairs)}")
    require(len(set(pairs)) == len(pairs), "Duplicate include")
    return pairs


def validate() -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    lessons = read_csv("teaching_lesson_map.csv")
    sections = read_csv("teaching_section_map.csv")
    inventory = read_csv("section_inventory.csv")
    sources = read_csv("lecture_section_map.csv")
    lesson_by_id = unique(lessons, "lesson_id", "lesson map")
    section_by_id = unique(sections, "section_id", "section map")
    original = unique(inventory, "section_id", "section inventory")
    require(len(lessons) == 16, "Expected 16 lesson units")
    require(len(sections) == 28, "Expected 28 included section placements")
    require(set(section_by_id) == set(original), "Section map and original inventory differ")
    require({row["chapter"] for row in lessons} == CHAPTERS, "Missing or unexpected chapter")
    require([(row["parent_page"], row["section_path"]) for row in sections] == quarto_sections(),
            "Placement map must follow unchanged Quarto includes and order")
    require([row["section_id"] for row in sections] == [row["section_id"] for row in inventory],
            "Section map order differs from inventory")
    require(len({s["section_path"] for s in sections}) == 28, "Duplicate section path")
    source_by_section: dict[str, list[dict[str, str]]] = {}
    for source in sources:
        source_by_section.setdefault(source["section_id"], []).append(source)

    for section in sections:
        sec = section["section_id"]
        baseline = original[sec]
        lesson_id = section["lesson_id"]
        require(lesson_id in lesson_by_id, f"{sec}: unknown lesson {lesson_id}")
        lesson = lesson_by_id[lesson_id]
        require(sec.startswith(lesson["chapter"] + "."), f"{sec}: lesson chapter mismatch")
        for field in ("section_path", "parent_page", "current_heading", "case_id"):
            require(section[field] == baseline[field], f"{sec}: changed original {field}")
        require(section["case_id"] == lesson["case_id"], f"{sec}: lesson case differs")
        require(section["status"] == lesson["status"], f"{sec}: inconsistent status")
        content = (ROOT / section["section_path"]).read_text(encoding="utf-8")
        heading = re.search(r"(?m)^## (.+)$", content)
        require(heading is not None and heading.group(1).strip() == section["current_heading"],
                f"{sec}: existing H2 heading missing or changed")
        source_ids = list(dict.fromkeys(s["source_id"] for s in source_by_section.get(sec, [])))
        require(bool(source_ids) and section["source_ids"].split(";") == source_ids,
                f"{sec}: lecture-source map mismatch")
        require(bool(section["placement"]) and bool(section["implementation"]), f"{sec}: missing placement")
        if lesson["status"] == "deferred":
            require(section["stages"] == "DEFERRED" and section["implementation"] == "DEFERRED",
                    f"{sec}: deferred section contains active teaching design")
        else:
            stages = section["stages"].split(";")
            require(set(stages) <= STAGES and stages == sorted(set(stages)), f"{sec}: invalid stage list")

    for lesson in lessons:
        name = lesson["lesson_id"]
        members = [s for s in sections if s["lesson_id"] == name]
        ids = [s["section_id"] for s in members]
        require(bool(ids) and lesson["section_ids"].split(";") == ids, f"{name}: membership mismatch")
        locators = "; ".join(dict.fromkeys(
            f"{s['source_id']} PDF {s['pdf_pages']} ({s['coverage']})"
            for s in sources if s["section_id"] in ids
        ))
        require(lesson["source_locators"] == locators and bool(locators), f"{name}: source locator mismatch")
        require(bool(lesson["predecessor"]) and bool(lesson["next_topic"]), f"{name}: missing continuity")
        if lesson["chapter"] == "10":
            require(lesson["status"] == "deferred", f"{name}: Chapter 10 must remain deferred")
            require(all(lesson[key] == "DEFERRED" for key in LESSON_FIELDS),
                    f"{name}: method-specific Chapter 10 work must wait for research")
            require(lesson["evidence_status"] == "deferred_pending_author_research",
                    f"{name}: invalid deferred evidence status")
        else:
            require(lesson["status"] == "planned", f"{name}: active lesson not planned")
            require(all(lesson[key] and lesson[key] != "DEFERRED" for key in LESSON_FIELDS),
                    f"{name}: missing teaching content in lesson plan")
            stage_union = set(stage for s in members for stage in s["stages"].split(";"))
            require(stage_union == STAGES, f"{name}: eight stages not all covered")
            require(lesson["evidence_status"].startswith("planned_"), f"{name}: do not imply lesson validated")
    for sec in ("02.03", "02.04"):
        require(section_by_id[sec]["stages"] == "5;6;7;8",
                f"{sec}: independently usable ED language page needs stages 5–8")
    require(section_by_id["02.03"]["parent_page"] != section_by_id["02.04"]["parent_page"],
            "ED language pages must remain separate")
    require(sum(s["status"] == "deferred" for s in sections) == 3,
            "Expected three deferred Chapter 10 sections")
    require(sum(l["status"] == "planned" for l in lessons) == 13,
            "Expected thirteen active teaching lesson plans")
    return lessons, sections


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lesson", help="Show the placement for one lesson ID (e.g. ED, NET, BND).")
    args = parser.parse_args()
    lessons, sections = validate()
    if args.lesson:
        matches = [r for r in lessons if r["lesson_id"] == args.lesson]
        require(bool(matches), f"Unknown lesson: {args.lesson}")
        row = matches[0]
        print(f"{row['lesson_id']} | {row['lesson']} | {row['case_id']} | {row['status']}")
        for section in sections:
            if section["lesson_id"] == args.lesson:
                print(f"  {section['stages']}: {section['section_path']}")
                print(f"    {section['placement']}")
    else:
        print("Validated 15 book pages, 28 unchanged includes, 16 lesson units.")
        print("13 planned lessons cover all 8 stages; 3 Chapter 10 lessons remain deferred.")
        print("Case IDs, source locators, section headings and separate ED language pages match.")


if __name__ == "__main__":
    main()
