"""Tests for rendered-output parsing and byte-preserving input mutation."""
import csv
import io
import sys
import tempfile
import unittest
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from render_smoke import Page, read_metric, modified_demand, read_outputs, PAGES, INTRO, check_intro


class RenderToolTests(unittest.TestCase):
    def test_ignore_source_code(self):
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder) / "test.html"
            page.write_text('<pre>print("Total cost: EUR 100")</pre>'
                            '<div class="cell-output cell-output-stdout"><pre><code>'
                            'Total cost: EUR 73,312.368235</code></pre></div>')
            output = "".join(Page(page).outputs)
            self.assertEqual(read_metric(output, r"Total cost: EUR ([\d,.]+)", "test"),
                             D("73312.368235"))

    def test_stale_output_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for relative in PAGES.values():
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text('<div class="cell-output cell-output-stdout"><pre>'
                                  'Demand: 100 MW\nStatus: optimal\nTotal cost: EUR 10\n'
                                  'Status with excess demand: infeasible</pre></div>')
            self.assertEqual(set(read_outputs(root, D(100), D(10))), set(PAGES))
            with self.assertRaisesRegex(RuntimeError, "demand"):
                read_outputs(root, D(101), D(20))

    def test_intro_requires_rendered_example_and_reference_targets(self):
        with tempfile.TemporaryDirectory() as folder:
            site = Path(folder)
            intro = site / INTRO / "index.html"
            intro.parent.mkdir(parents=True)
            for relative in PAGES.values():
                target = site / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("<html></html>")
            anchors = ("eq-intro-lp", "eq-intro-feasibility", "eq-intro-balance",
                       "fig-intro-dispatch")
            intro.write_text("".join(f'<span id="{anchor}"></span>' for anchor in anchors)
                             + "".join(f'<a href="../../{relative.as_posix()}">Example</a>'
                                       for relative in PAGES.values())
                             + '<a href="#eq-intro-lp">Equation</a>')
            self.assertEqual(check_intro(site), 1)
            (site / PAGES["julia"]).unlink()
            with self.assertRaisesRegex(RuntimeError, "target missing"):
                check_intro(site)

    def test_demand_change_does_not_mutate_original_bytes(self):
        original = b"sc,n,pDemand,pDuration\r\nWS003,n019,3918.958365,1\r\n"
        changed = modified_demand(original, D(1))
        row, = csv.DictReader(io.StringIO(changed.decode()))
        self.assertEqual(row["pDemand"], "3919.958365")
        self.assertEqual(original, b"sc,n,pDemand,pDuration\r\nWS003,n019,3918.958365,1\r\n")
        self.assertEqual(row["pDuration"], "1")


if __name__ == "__main__":
    unittest.main()
