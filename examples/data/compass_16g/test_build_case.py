"""Independent regression checks of source normalization and ED materialization."""
from __future__ import annotations

import csv
import io
import json
import unittest
from decimal import Decimal as D
from unittest.mock import patch

import build_case as case


def read_bytes(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8"))))


class CaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.outputs = case.build()

    def rows(self, name):
        return read_bytes(self.outputs[name])

    def test_checked_in_outputs(self):
        for name, expected in self.outputs.items():
            self.assertEqual((case.HERE / name).read_bytes(), expected, name)

    def test_time_support_and_roles(self):
        intervals = self.rows("canonical/intervals.csv")
        self.assertEqual(len(intervals), 168)
        self.assertEqual(len({r["n"] for r in intervals}), 168)
        self.assertEqual(sum(D(r["pDuration"]) for r in intervals), D(168))
        self.assertEqual(intervals[18]["source_load_level"], "01-13 18:00:00+01:00")
        scenarios = self.rows("canonical/scenarios.csv")
        self.assertEqual(sum(D(r["pScenarioProbability"]) for r in scenarios), D(1))
        self.assertEqual({r["sc"] for r in scenarios if D(r["pScenarioProbability"]) > 0},
                         {"WS003", "WS021", "WS029"})
        self.assertEqual(len(scenarios), 5)

    def test_conversion_examples(self):
        a = {r["g"]: r for r in self.rows("canonical/assets.csv")}
        self.assertEqual(len(a), 22)
        self.assertEqual(D(a["CCGT_1"]["pVariableCost"]), D("85.35"))
        self.assertEqual(D(a["CCGT_1"]["pStartupCost"]), D("40000"))
        self.assertEqual(D(a["CCGT_1"]["pFixedCost"]), D("88.59375"))
        self.assertEqual(D(a["OtherNonRES"]["pVariableCost"]), D("50"))
        self.assertEqual(a["OtherNonRES"]["is_thermal"], "0")
        self.assertEqual(a["Nuclear_1"]["pRampUp"], "")
        self.assertEqual(D(a["StorageHydro"]["pMaxStorage"]), D("1250"))
        self.assertEqual(D(a["PumpedHydroOpen"]["pInitialStorage"]), D("2900"))
        self.assertEqual(D(a["Battery"]["pChargeEfficiency"]) * D(a["Battery"]["pDischargeEfficiency"]), D("0.95"))

    def test_expected_inputs_and_missing_mean(self):
        p = {"WS003": D("0.5"), "WS021": D("0.3"), "WS029": D("0.2")}
        for name in ("demand", "reserves", "maximum_output", "storage_inflows", "run_of_river"):
            rows = self.rows(f"canonical/{name}.csv")
            by = {(r["sc"], r["n"]): r for r in rows}
            self.assertEqual(len(rows), 840)
            self.assertEqual(len(by), 840)
            for r in rows:
                if r["sc"] != "expected_inputs":
                    continue
                for col, value in r.items():
                    if col in {"sc", "n"}:
                        continue
                    expected = sum(p[s] * D(by[s, r["n"]][col]) for s in p)
                    self.assertEqual(D(value), expected)
        profile = {(r["sc"], r["n"]): r for r in self.rows("canonical/maximum_output.csv")}
        self.assertEqual(profile["mean", "n001"]["WindFarm_1"], "")
        self.assertEqual(D(profile["WS003", "n001"]["SolarPV_1"]), D(0))
        audit = json.loads(self.outputs["audit_summary.json"])
        self.assertEqual(audit["duration_padding_rows_removed"], 504)
        self.assertEqual(audit["supplied_mean_comparison_against_expected_inputs"]["storage_inflows"]["StorageHydro"]["nonmatching"], 168)
        self.assertIsNone(audit["supplied_mean_comparison_against_expected_inputs"]["maximum_output"]["WindFarm_1"]["max_abs_difference"])

    def test_ed_snapshot_and_independent_cost(self):
        g = self.rows("variants/16G-ED/generators.csv")
        demand = self.rows("variants/16G-ED/demand.csv")[0]
        self.assertEqual(len(g), 18)
        self.assertFalse(set(case.STORAGE_IDS) & {r["g"] for r in g})
        self.assertEqual(demand["n"], "n019")
        self.assertEqual(demand["sc"], "WS003")
        cap = sum(D(r["pMaxOutput"]) for r in g)
        self.assertEqual(cap, D("5827.878243096"))
        # Independently compute the cost from cumulative merit-order capacity.
        load = D(demand["pDemand"])
        cumulative = D(0)
        energy_cost = D(0)
        for row in sorted(g, key=lambda r: (D(r["pVariableCost"]), r["g"])):
            before = min(load, cumulative)
            cumulative += D(row["pMaxOutput"])
            energy_cost += (min(load, cumulative) - before) * D(row["pVariableCost"])
        meta = json.loads(self.outputs["variants/16G-ED/manifest.json"])
        self.assertEqual(energy_cost * D(demand["pDuration"]), D(meta["hand_merit_order_cost_EUR"]))
        self.assertEqual(D(meta["hand_marginal_cost_EUR_per_MWh"]), D("84.9"))
        self.assertGreater(cap, load)
        self.assertGreater(cap + 1, cap)  # infeasible demand test input for Step 7

    def test_reject_duplicate_or_partial_time_keys(self):
        tables, _ = case.read_raw()
        duration = tables["Duration"]
        first = next(r for r in duration if r["LoadLevel"])
        with self.assertRaisesRegex(ValueError, "duplicate key"):
            case.chronology(duration + [dict(first)], D(1))
        with self.assertRaisesRegex(ValueError, "partially blank"):
            case.chronology(duration + [{"Period": "2027", "LoadLevel": "01-20 00:00:00+01:00", "Duration": ""}], D(1))

    def test_raw_change_detection(self):
        # Alter the manifest in memory, not the original raw file.
        manifest = case.load_json("source_manifest.json")
        manifest["source_files"][0]["sha256"] = "0" * 64
        with patch.object(case, "load_json", return_value=manifest):
            with self.assertRaisesRegex(ValueError, "raw data changed"):
                case.read_raw()

    def test_variant_scope(self):
        variants = case.load_json("variants.json")["variants"]
        self.assertEqual(len(variants), 17)
        self.assertEqual([v["id"] for v in variants if v["status"] == "materialized"], [
            "16G-ED", "16G-UC", "16G-STO", "16G-HYD", "16G-GEP", "16G-BND",
            "16G-LGR", "16G-CG", "16G-SDDP", "16G-NET", "16G-TEP",
            "16G-AGG-T", "16G-AGG-N", "16G-AGG-U", "16G-ADV-I", "16G-ADV-R",
        ])
        self.assertEqual([v["id"] for v in variants if v["status"] == "superseded"],
                         ["16G-ADV-Q"])
        self.assertFalse(any(v["status"] not in {"materialized", "superseded"} for v in variants))


if __name__ == "__main__":
    unittest.main()
