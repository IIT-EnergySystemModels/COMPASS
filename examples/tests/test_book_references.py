"""Bibliography grouping must retain citation targets and complete entries."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from book_references import INDEX, MAP, INVENTORY, content
from group_references import Divs, check_grouped, group_html


class BookReferenceTests(unittest.TestCase):
    def test_generated_source_index_is_current(self):
        index, mapping, inventory, *_ = content()
        for path, value in [(INDEX, index), (MAP, mapping), (INVENTORY, inventory)]:
            self.assertEqual(path.read_text(encoding="utf-8"), value)

    def test_shared_reference_has_full_entry_and_unique_anchor(self):
        groups = {"01": ["test"], "02": ["more", "test"]}
        original = (
            '<main><div id="refs-chapter-01"><p>index</p></div>'
            '<div id="refs-chapter-02"><p>index</p></div>'
            '<div id="refs" class="references csl-bib-body" role="list">'
            '<div id="ref-more" class="csl-entry">Another article</div>'
            '<div id="ref-test" class="csl-entry"><i>Full article</i> '
            '<a href="https://doi.org/example">DOI</a></div></div></main>'
        )
        output = group_html(original, groups)
        self.assertEqual(check_grouped(output, groups), 2)
        self.assertEqual(output.count("<i>Full article</i>"), 2)
        self.assertEqual(Divs(output).ids["ref-test"], 1)
        self.assertEqual(Divs(output).ids["refs"], 1)
        self.assertEqual(group_html(output, groups), output)
        with self.assertRaisesRegex(ValueError, "Bibliography mismatch"):
            group_html(original, {"01": ["missing"]})


if __name__ == "__main__":
    unittest.main()
