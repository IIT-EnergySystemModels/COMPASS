"""Arrange native Quarto/Pandoc CSL entries by cited chapter after HTML render.

Quarto still resolves all citations and formats the bibliography. This script
only rearranges its HTML entries, preserving the first ref-KEY anchor (used by
the book's citations) and assigning unique anchors to repeated appearances.
"""
from __future__ import annotations

import csv
import os
import re
import sys
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path

from book_references import MAP, ROOT


class Divs(HTMLParser):
    """Record exact source spans without reserializing Quarto's HTML."""
    def __init__(self, source):
        super().__init__(convert_charrefs=False)
        self.source = source
        self.offsets = [0]
        for line in source.splitlines(keepends=True):
            self.offsets.append(self.offsets[-1] + len(line))
        self.stack = []
        self.divs = {}
        self.ids = Counter()
        self.feed(source)
        self.close()

    def position(self):
        line, column = self.getpos()
        return self.offsets[line - 1] + column

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        name = attrs.get("id")
        if name:
            self.ids[name] += 1
        if tag == "div":
            start = self.position()
            self.stack.append((name, start, start + len(self.get_starttag_text())))

    def handle_endtag(self, tag):
        if tag != "div":
            return
        if not self.stack:
            raise ValueError("Unbalanced div in rendered references")
        name, start, content_start = self.stack.pop()
        content_end = self.position()
        end = self.source.index(">", content_end) + 1
        if name:
            if name in self.divs:
                raise ValueError(f"Duplicate div ID: {name}")
            self.divs[name] = (start, content_start, content_end, end)


def reference_groups():
    groups = defaultdict(list)
    with MAP.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            groups[row["chapter"]].append(row["citekey"])
    return dict(groups)


def check_grouped(source, groups):
    doc = Divs(source)
    seen = set()
    for chapter, keys in groups.items():
        group_id = f"refs-chapter-{chapter}"
        _, left, right, _ = doc.divs[group_id]
        actual = Divs(source[left:right])
        expected = set()
        for key in keys:
            anchor = "ref-" + key if key not in seen else f"ref-{key}-chapter-{chapter}"
            expected.add(anchor)
            seen.add(key)
            if doc.ids[anchor] != 1:
                raise ValueError(f"Missing or repeated reference anchor: {anchor}")
        if {name for name in actual.ids if name.startswith("ref-")} != expected:
            raise ValueError(f"Wrong bibliography entries in {group_id}")
    return len(seen)


def group_html(source, groups):
    doc = Divs(source)
    if "refs" not in doc.divs:
        # Quarto incremental render may leave an already grouped page.
        check_grouped(source, groups)
        return source
    canonical = doc.divs["refs"]
    original = Divs(source[canonical[1]:canonical[2]])
    required = {key for keys in groups.values() for key in keys}
    native = {name.removeprefix("ref-") for name in original.divs if name.startswith("ref-")}
    if native != required:
        raise ValueError(f"Bibliography mismatch: missing {sorted(required-native)}, unexpected {sorted(native-required)}")
    entries = {}
    for key in required:
        start, _, _, end = original.divs["ref-" + key]
        entries[key] = original.source[start:end]
    replacements = [(canonical[0], canonical[3], "")]
    seen = set()
    for chapter, keys in groups.items():
        group_id = f"refs-chapter-{chapter}"
        _, left, right, _ = doc.divs[group_id]
        # Keep CSL's alphabetical order within each chapter.
        order = sorted(keys, key=lambda key: original.divs["ref-" + key][0])
        blocks = []
        for key in order:
            block = entries[key]
            if key in seen:
                block, count = re.subn(r'(\bid=["\'])ref-' + re.escape(key) + r'(["\'])',
                                      lambda m: m[1] + f"ref-{key}-chapter-{chapter}" + m[2],
                                      block, count=1)
                if count != 1:
                    raise ValueError(f"Cannot rename repeated reference: {key}")
            seen.add(key)
            blocks.append(block)
        marker = '<span id="refs"></span>\n' if chapter == next(iter(groups)) else ""
        grouped = marker + '\n<div class="references csl-bib-body hanging-indent" role="list">\n' + "\n".join(blocks) + "\n</div>\n"
        replacements.append((left, right, grouped))
    for left, right, replacement in sorted(replacements, reverse=True):
        source = source[:left] + replacement + source[right:]
    check_grouped(source, groups)
    return source


def main():
    output = Path(os.environ.get("QUARTO_PROJECT_OUTPUT_DIR", str(ROOT / "_site")))
    if not output.is_absolute():
        output = ROOT / output
    path = output / "chapters/references.html"
    if not path.exists():
        return  # Non-HTML and partial builds need not create this page.
    original = path.read_text(encoding="utf-8")
    grouped = group_html(original, reference_groups())
    if grouped != original:
        path.write_text(grouped, encoding="utf-8")
    print(f"Chapter bibliography verified: {path}")


if __name__ == "__main__":
    main()
