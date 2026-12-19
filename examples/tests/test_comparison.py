"""Adversarial and positive unit tests for the solver-independent comparison."""
from __future__ import annotations

import copy
import csv
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
VALIDATION = HERE.parent / "validation"
sys.path.insert(0, str(VALIDATION))
from compare import (check, compare_tables, empty_bundle, load_policy, read_bundle,
                     validate_bundle, write_bundle)
from ed_reference import build_reference


class ComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = load_policy(VALIDATION / "ed_policy.json")
        cls.raw = build_reference(cls.policy)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.expected = self.root / "reference"
        self.actual = self.root / "actual"
        write_bundle(self.raw, self.expected)
        self.raw_copy = copy.deepcopy(self.raw)

    def run_check(self):
        write_bundle(self.raw_copy, self.actual)
        return check(self.actual, self.expected, self.policy)

    def mutate(self, table, predicate, column, value):
        for i, row in enumerate(self.raw_copy[table]):
            if predicate(row):
                changed = list(row)
                changed[column] = value
                self.raw_copy[table][i] = tuple(changed)
                return
        self.fail(f"row not found in {table}")

    def test_positive_reference(self):
        self.run_check()

    def test_different_tied_cost_allocation(self):
        # Two optimal allocations with the same 12 MW total and EUR 60 cost.
        self.mutate("values", lambda r: r[:3] == ("tied_cost", "vOutput", "n=n001|g=A"), 4, 4)
        self.mutate("values", lambda r: r[:3] == ("tied_cost", "vOutput", "n=n001|g=B"), 4, 8)
        self.run_check()

    def test_tied_cost_violation_rejected(self):
        self.mutate("values", lambda r: r[:3] == ("tied_cost", "vOutput", "n=n001|g=A"), 4, 9)
        with self.assertRaises(ValueError):
            self.run_check()

    def test_row_order_irrelevant(self):
        self.run_check()
        table = self.actual / "values.csv"
        lines = table.read_text().splitlines()
        table.write_text("\n".join([lines[0], *reversed(lines[1:])]) + "\n")
        check(self.actual, self.expected, self.policy)

    def test_different_input_hash(self):
        self.mutate("provenance", lambda r: r[0] == "data_manifest.json", 1, "0" * 64)
        with self.assertRaisesRegex(ValueError, "provenance"):
            self.run_check()

    def test_different_parsed_input(self):
        self.mutate("inputs", lambda r: r[:2] == ("base", "pDuration"), 5, 2)
        with self.assertRaisesRegex(ValueError, "inputs"):
            self.run_check()

    def test_different_unit(self):
        self.mutate("inputs", lambda r: r[:2] == ("base", "pDemand"), 3, "GW")
        with self.assertRaisesRegex(ValueError, "inputs"):
            self.run_check()

    def test_missing_zero_solution(self):
        self.raw_copy["values"] = [r for r in self.raw_copy["values"]
                                   if r[:3] != ("zero_demand", "vOutput", "n=n019|g=CCGT_5")]
        with self.assertRaisesRegex(ValueError, "missing or extra"):
            self.run_check()

    def test_duplicate_business_key(self):
        self.raw_copy["values"].append(self.raw_copy["values"][0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.run_check()

    def test_model_coefficient_drift(self):
        # Zero-demand values are all zero, so cost remains unchanged.
        self.mutate("terms", lambda r: r[:2] == ("zero_demand", "eTotalCost"), 5, 999)
        with self.assertRaisesRegex(ValueError, "terms"):
            self.run_check()

    def test_same_wrong_model_rejected_by_reference(self):
        self.mutate("terms", lambda r: r[:2] == ("zero_demand", "eTotalCost"), 5, 999)
        write_bundle(self.raw_copy, self.actual)
        actual = read_bundle(self.actual)
        validate_bundle(actual, self.policy)
        # Merely comparing two identical incorrect models would pass.
        compare_tables(actual, actual, self.policy)
        with self.assertRaisesRegex(ValueError, "terms"):
            check(self.actual, self.expected, self.policy)

    def test_domain_change(self):
        self.mutate("variables", lambda r: r[0] == "zero_demand", 4, "integer")
        with self.assertRaisesRegex(ValueError, "variables"):
            self.run_check()

    def test_incorrect_cost(self):
        self.mutate("results", lambda r: r[0] == "base", 2, 42)
        with self.assertRaisesRegex(ValueError, "objective"):
            self.run_check()

    def test_incorrect_cost_component(self):
        self.mutate("metrics", lambda r: r[:2] == ("base", "cost"), 5, 42)
        with self.assertRaisesRegex(ValueError, "cost components"):
            self.run_check()

    def test_infeasible_case_has_values(self):
        self.raw_copy["values"].append(("above_capacity", "vOutput", "n=n019|g=CCGT_5", "MW", 0))
        with self.assertRaisesRegex(ValueError, "nonoptimal"):
            self.run_check()

    def test_nan(self):
        self.mutate("values", lambda r: r[0] == "base", 4, "NaN")
        with self.assertRaisesRegex(ValueError, "non-finite"):
            self.run_check()

    def test_residual_mutation(self):
        self.mutate("residuals", lambda r: r[0] == "base", 4, 1)
        with self.assertRaisesRegex(ValueError, "residual"):
            self.run_check()

    def test_missing_constraint(self):
        self.raw_copy["rows"] = [r for r in self.raw_copy["rows"]
                                 if r[:3] != ("base", "eBalance", "n=n019")]
        with self.assertRaisesRegex(ValueError, "orphan"):
            self.run_check()

    def test_integer_and_binary_domains(self):
        # A hand-checkable structural fixture, not a new chapter or solver run.
        policy = copy.deepcopy(self.policy)
        policy["cases"] = {"fixture": {"expected_status": "optimal", "nonunique_families": []}}
        raw = empty_bundle()
        raw["provenance"] = self.raw["provenance"]
        raw["inputs"] = [("fixture", "demand", "-", "1", "number", 3)]
        raw["variables"] = [
            ("fixture", "vBinary", "-", "1", "binary", 0, 1),
            ("fixture", "vInteger", "-", "1", "integer", 0, 5),
        ]
        raw["rows"] = [
            ("fixture", "eCost", "-", "EUR", "min", None, None, 0),
            ("fixture", "eBalance", "-", "1", "constraint", 3, 3, 0),
        ]
        raw["terms"] = [
            ("fixture", name, "-", var, "-", 1)
            for name in ("eCost", "eBalance") for var in ("vBinary", "vInteger")
        ]
        raw["results"] = [("fixture", "optimal", 3)]
        raw["values"] = [("fixture", "vBinary", "-", "1", 1), ("fixture", "vInteger", "-", "1", 2)]
        raw["metrics"] = [("fixture", "cost", "cost", "-", "EUR", 3)]
        raw["residuals"] = [("fixture", "eBalance", "-", "1", 0)]
        write_bundle(raw, self.actual)
        validate_bundle(read_bundle(self.actual), policy)
        raw["values"] = [("fixture", "vBinary", "-", "1", 0.5), ("fixture", "vInteger", "-", "1", 2.5)]
        write_bundle(raw, self.actual)
        with self.assertRaisesRegex(ValueError, "integrality"):
            validate_bundle(read_bundle(self.actual), policy)
        raw["values"] = [("fixture", "vBinary", "-", "1", 1), ("fixture", "vInteger", "-", "1", 2.5)]
        write_bundle(raw, self.actual)
        with self.assertRaisesRegex(ValueError, "integrality"):
            validate_bundle(read_bundle(self.actual), policy)


if __name__ == "__main__":
    unittest.main()
