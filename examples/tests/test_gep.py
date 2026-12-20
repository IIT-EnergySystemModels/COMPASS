"""Independent data and reference tests for the GEP chapter."""
import csv
import math
from pathlib import Path
import sys
import tempfile
import unittest
import shutil

EXAMPLES = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(EXAMPLES/"python"))
sys.path.insert(0,str(EXAMPLES/"validation"))
from gep_data import DATA, load_study
from gep_reference import binary_reference, merit, reference


class GenerationExpansionTest(unittest.TestCase):
    def test_state_weights(self):
        s = load_study("base")
        p = load_study("peak")
        self.assertEqual(len(s.states),504)
        self.assertEqual(len(s.assets),21)
        self.assertEqual(len(s.candidates),3)
        self.assertAlmostEqual(sum(s.hours(k) for k in s.states),8736)
        self.assertAlmostEqual(sum(p.hours(k) for k in p.states),8736)
        for sc in ("WS003","WS021","WS029"):
            k=max((k for k in s.states if k[0]==sc),key=lambda k:s.states[k]["pDemand"])
            self.assertAlmostEqual(p.hours(k),10*s.hours(k))

    def test_annual_costs(self):
        s=load_study("base")
        self.assertEqual(s.assets["NewWind"]["pAnnualInvestmentCost"],75000)
        self.assertEqual(s.assets["NewSolar"]["pAnnualInvestmentCost"],120000)
        self.assertAlmostEqual(s.assets["NewOCGT"]["pAnnualInvestmentCost"],30e6*.075/55)
        self.assertEqual(s.assets["NewOCGT"]["pVariableCost"],109.6)

    def test_enum_and_bounds(self):
        s=load_study("base")
        best, portfolios=binary_reference(s)
        self.assertEqual(len(portfolios),8)
        self.assertEqual(best["capacity"],{"NewWind":1200,"NewSolar":0,"NewOCGT":1000})
        self.assertAlmostEqual(best["unserved_mwh"],0)
        result=reference()
        self.assertLess(result["relaxed"]["objective"],result["base"]["objective"])
        self.assertLess(result["base"]["objective"],result["no_build"]["objective"])

    def test_reject_duplicate_and_invalid_availability(self):
        for corrupt in ("duplicate","availability"):
            with tempfile.TemporaryDirectory() as temp:
                target=Path(temp)
                for p in DATA.glob("*.csv"):
                    shutil.copy(p,target/p.name)
                path=target/("states.csv" if corrupt=="duplicate" else "availability.csv")
                lines=path.read_text().splitlines()
                if corrupt=="duplicate":
                    lines.append(lines[1])
                else:
                    cells=lines[1].split(","); cells[-1]="1.1"; lines[1]=",".join(cells)
                path.write_text("\n".join(lines)+"\n")
                with self.assertRaises(ValueError):
                    load_study("base",target)


if __name__=="__main__":
    unittest.main()
