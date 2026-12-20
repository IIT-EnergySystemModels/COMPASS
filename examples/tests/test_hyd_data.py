"""Hydro tree, inventory-boundary, and probability regression tests."""
import json
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"python"),str(ROOT/"data/compass_16g"),str(ROOT/"validation")]
from hydro_data import CASES, load_study
from build_hyd_case import build, OUT
from hyd_reference import model
from compare import empty_bundle


class HydroTests(unittest.TestCase):
    def test_materialized_stage_tables(self):
        for name, expected in build().items():
            self.assertEqual((OUT/name).read_bytes(),expected,name)

    def test_tree_shared_root_and_probability(self):
        tree=load_study("tree")
        self.assertEqual(len(tree.nodes),456)
        self.assertEqual(len(tree.g),22)
        self.assertEqual(len(tree.e),4)
        for sc in ("WS003","WS021","WS029"):
            self.assertEqual(tree.previous[sc,"n025"],("root","n024"))
            self.assertEqual(tree.sources[sc,"n025"],sc)
        self.assertEqual(tree.weights["root","n024"],1)
        self.assertEqual(tree.sources["root","n001"],"WS029")
        self.assertAlmostEqual(sum(tree.weights[sc,"n025"] for sc in ("WS003","WS021","WS029")),1)

    def test_terminal_and_extra_initial(self):
        cyclic,free,extra=(load_study(s) for s in CASES[:3])
        self.assertEqual(len(cyclic.terminal),4)
        self.assertEqual(free.terminal,[(("WS029","n168"),"Battery")])
        self.assertEqual(extra.a("StorageHydro","pInitialStorage")-cyclic.a("StorageHydro","pInitialStorage"),1)
        self.assertEqual(extra.a("StorageHydro","pTerminalStorage"),cyclic.a("StorageHydro","pTerminalStorage"))
        self.assertEqual(extra.maximum,cyclic.maximum)
        self.assertEqual(extra.inflow,cyclic.inflow)

    def test_exact_reference_stage_rows(self):
        s=load_study("tree"); b=empty_bundle(); model(s,b)
        # One inventory state from the observed root feeds each future continuation.
        for path in ("WS003","WS021","WS029"):
            r=f"sc={path}|n=n025|e=StorageHydro"
            self.assertIn(("tree","eESSInventory",r,"vStorage","sc=root|n=n024|e=StorageHydro",-1),b["terms"])
        self.assertEqual(len(b["variables"]),15960)
        self.assertEqual(len(b["rows"])-1,3660)

    def test_physical_case_conversion(self):
        s=load_study("physical_cyclic")
        baseline=load_study("cyclic")
        a=s.reservoir; r=a["r"]
        self.assertNotIn(a["g"],s.e)
        self.assertEqual(a["pInitialReservoirVolume"]*a["pHydroConversion"],670)
        self.assertEqual(a["pMaxReservoirVolume"]*a["pHydroConversion"],1250)
        for i in s.nodes:
            self.assertAlmostEqual(s.water_inflow[i,r]*a["pHydroConversion"],baseline.inflow[i,a["g"]])
        self.assertNotIn((("WS029","n001"),a["g"]),s.inflow)

    def test_reference_bounds(self):
        f=json.loads((ROOT/"validation/hyd_reference_objectives.json").read_text())
        self.assertLessEqual(f["perfect_info"]["objective_eur"],f["tree"]["objective_eur"])
        self.assertLessEqual(f["free_hydro"]["objective_eur"],f["cyclic"]["objective_eur"])
        self.assertAlmostEqual(f["cyclic"]["objective_eur"]-f["extra_initial"]["objective_eur"],27,places=5)
        self.assertAlmostEqual(f["cyclic"]["initial_inventory_marginal_cost"],-27)
        self.assertAlmostEqual(f["physical_cyclic"]["objective_eur"],f["cyclic"]["objective_eur"],places=4)
        self.assertAlmostEqual(f["physical_cyclic"]["initial_inventory_marginal_cost"],-6750)


if __name__=="__main__":
    unittest.main()
