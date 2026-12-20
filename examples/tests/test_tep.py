"""Transmission case data and validity of existing-path disjunction bounds."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
from tep_data import Line, load_study, path_bounds
from transmission_expansion import fix_for_case


class TestTransmissionExpansion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = load_study()

    def test_predecessor_and_costs(self):
        s = self.s
        self.assertEqual(s.candidates, ("AB2", "AC2", "BC2"))
        self.assertEqual(len(s.states), 504)
        self.assertAlmostEqual(sum(s.hours.values()), 8736)
        self.assertAlmostEqual(s.fixed_generation_cost, 130909090.9090909, places=5)
        for candidate, cost, bound in zip(s.candidates,
                                          (25011250.,35845000.,18725000.),
                                          (700.,1200.,800.)):
            line = next(l for l in s.lines if l.name == candidate)
            self.assertAlmostEqual(line.annual_cost, cost)
            self.assertAlmostEqual(s.big_m[candidate], bound)

    def test_shortest_existing_path(self):
        lines = [Line("AB","A","B",100,.1,0),
                 Line("BC","B","C",200,.1,0),
                 Line("AC","A","C",800,.1,0),
                 Line("candidate","A","C",1,.1,100)]
        bounds = path_bounds(("A","B","C"),lines,1000.)
        self.assertAlmostEqual(bounds["A","C"],.03)
        self.assertAlmostEqual(bounds["C","A"],.03)
        with self.assertRaisesRegex(ValueError,"connected"):
            path_bounds(("A","B","C"),lines[:1],1000.)

    def test_fixed_design(self):
        s = self.s
        self.assertEqual(fix_for_case(s,"no_build",None),dict.fromkeys(s.candidates,0.))
        with self.assertRaises(ValueError):
            fix_for_case(s,"transport_evaluated",None)
        with self.assertRaises(ValueError):
            fix_for_case(s,"transport_evaluated",dict.fromkeys(s.candidates,.5))
        self.assertEqual(fix_for_case(s,"transport_evaluated",{"AB2":0.,"AC2":1.,"BC2":0.}),
                         {"AB2":0.,"AC2":1.,"BC2":0.})
