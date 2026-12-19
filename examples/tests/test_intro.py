"""Independent checks of the Chapter 1 arithmetic against the shared 16G data."""

import csv
import unittest
from decimal import Decimal as D
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data/compass_16g/variants/16G-ED"


class IntroductionTests(unittest.TestCase):
    def setUp(self):
        with (DATA / "generators.csv").open(newline="", encoding="utf-8") as stream:
            self.assets = {row["g"]: row for row in csv.DictReader(stream)}
        with (DATA / "demand.csv").open(newline="", encoding="utf-8") as stream:
            self.demand, = list(csv.DictReader(stream))

    def test_full_reference_capacity(self):
        self.assertEqual(len(self.assets), 18)
        self.assertEqual(self.demand["sc"], "WS003")
        self.assertEqual(self.demand["n"], "n019")
        self.assertEqual(D(self.demand["pDuration"]), D(1))
        load = D(self.demand["pDemand"])
        capacity = sum(D(a["pMaxOutput"]) for a in self.assets.values())
        self.assertEqual(load, D("3918.958365"))
        self.assertEqual(capacity, D("5827.878243096"))
        self.assertEqual(capacity - load, D("1908.919878096"))

    def test_two_generator_hand_example(self):
        cheap = self.assets["CCGT_5"]
        dear = self.assets["CCGT_1"]
        pmax_cheap, pmax_dear = D(cheap["pMaxOutput"]), D(dear["pMaxOutput"])
        cost_cheap, cost_dear = D(cheap["pVariableCost"]), D(dear["pVariableCost"])
        self.assertEqual((pmax_cheap, pmax_dear), (D(300), D(200)))
        self.assertEqual((cost_cheap, cost_dear), (D("84.90"), D("85.35")))
        demand = D(350)  # illustrative two-unit load, not the full-case demand

        def feasible(x, y):
            return 0 <= x <= pmax_cheap and 0 <= y <= pmax_dear and x + y == demand

        def cost(x, y, duration=D(1)):
            return duration * (cost_cheap * x + cost_dear * y)

        low, high = max(D(0), demand - pmax_dear), min(pmax_cheap, demand)
        self.assertEqual((low, high), (D(150), D(300)))
        self.assertLess(cost_cheap, cost_dear)
        for x, expected in [(low, "29805"), (D(250), "29760"), (high, "29737.50")]:
            self.assertTrue(feasible(x, demand - x))
            self.assertEqual(cost(x, demand - x), D(expected))
        self.assertFalse(feasible(demand, D(0)))
        self.assertEqual(cost(low, demand - low) - cost(high, demand - high), D("67.50"))
        perturbed = cost(high, demand - high + 1)
        self.assertEqual(perturbed, D("29822.85"))
        self.assertEqual(perturbed - cost(high, demand - high), D("85.35"))
        self.assertGreater(D(501), pmax_cheap + pmax_dear)
        self.assertEqual(demand * D("0.5"), D(175))
        self.assertEqual(cost(high, demand - high, D("0.5")), D("14868.75"))


if __name__ == "__main__":
    unittest.main()
