"""Small deterministic checks for the teaching network and its independent reference."""
import dataclasses
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"examples/python"))
sys.path.insert(0, str(ROOT/"examples/validation"))
from network_data import CASES, NET, load_study
from network_dispatch import factors
from network_reference import reference, FIXTURE, radial_flows


class NetworkTests(unittest.TestCase):
    def setUp(self):
        self.study = load_study()

    def test_original_ed_and_overlay(self):
        s = self.study
        self.assertEqual(len(s.assets), 18)
        self.assertEqual((s.scenario, s.interval, s.duration), ("WS003","n019",1.))
        self.assertAlmostEqual(sum(s.demand.values()), 3918.958365, places=5)
        self.assertAlmostEqual(sum(a.maximum for a in s.assets), 5827.878243096, places=5)
        self.assertEqual(s.limits("dc_tight")["AB"], 600)
        self.assertEqual(s.limits("dc")["AB"], 700)

    def test_reference_objectives(self):
        expected = json.loads(FIXTURE.read_text())
        values = {case: reference(self.study,case) for case in CASES}
        for case, value in values.items():
            self.assertAlmostEqual(value, expected[case]["objective_eur"], places=4)
        self.assertLess(values["copperplate"], values["transport"])
        self.assertLess(values["transport"], values["dc"])
        self.assertAlmostEqual(values["dc"], values["ptdf"], places=5)
        self.assertGreater(values["dc_tight"], values["dc"])
        self.assertGreater(values["security"], values["dc"])

    def test_reference_invariance_and_transfer(self):
        f = factors(self.study)
        expected = np.array([[0,-2/3,-1/3],[0,-1/3,-2/3],[0,1/3,-1/3]])
        np.testing.assert_allclose(f.isf,expected,atol=1e-12)
        p = np.array([1.,0.,-1.])
        np.testing.assert_allclose(f.isf@p,[1/3,2/3,1/3],atol=1e-12)
        other = factors(dataclasses.replace(self.study,reference="C"))
        np.testing.assert_allclose(f.isf@p,other.isf@p,atol=1e-12)
        np.testing.assert_allclose(f.lodf,other.lodf,atol=1e-12)
        np.testing.assert_allclose(f.lodf,[[-1,1,-1],[1,-1,1],[-1,1,-1]],atol=1e-12)
        for k,l in enumerate(self.study.lines):
            post=(f.isf@p)+f.lodf[:,k]*(f.isf@p)[k]
            direct=radial_flows(self.study,dict(zip(self.study.buses,p)),l.name)
            np.testing.assert_allclose(post,[direct[line.name] for line in self.study.lines],atol=1e-12)

    def test_islanding_outage_factors_masked(self):
        radial = dataclasses.replace(self.study,lines=self.study.lines[:2])
        self.assertTrue(np.isnan(factors(radial).lodf).all())

    def test_bad_mapping_and_reactance_rejected(self):
        for filename, old, new in (("asset_bus.csv","WindFarm_1,A","WindFarm_1,Z"),
                                   ("lines.csv","AB,A,B,700,0.1","AB,A,B,700,0.0")):
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as tmp:
                p=Path(tmp)/"net"
                shutil.copytree(NET,p)
                file=p/filename
                source=file.read_text()
                self.assertIn(old,source)
                file.write_text(source.replace(old,new))
                with self.assertRaises(ValueError):
                    load_study(net=p)


if __name__ == "__main__":
    unittest.main()
