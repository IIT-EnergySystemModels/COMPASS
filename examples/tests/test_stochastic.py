"""Independent scenario and hand-enumeration checks for Chapter 4."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from sto_data import EXPECTED, SCENARIOS, path_case, probabilities, studies
from uc_data import load_case


class StochasticDataTests(unittest.TestCase):
    def test_scenario_and_expected_input_roles(self):
        self.assertEqual(tuple(probabilities()), SCENARIOS)
        self.assertAlmostEqual(sum(probabilities().values()), 1)
        self.assertNotIn(EXPECTED, probabilities())
        self.assertNotIn("mean", probabilities())
        self.assertEqual(list(probabilities("reweighted").values()), [0.2, 0.3, 0.5])
        self.assertEqual(studies()[3].paths, (EXPECTED,))
        self.assertTrue(studies()[-1].fixed)

    def test_unchanged_uc_base_and_weighted_inputs(self):
        uc, first = load_case("base"), path_case("WS003")
        self.assertEqual(uc.assets, first.assets)
        self.assertEqual(uc.time, first.time)
        self.assertEqual(uc.profile, first.profile)
        paths = {sc: path_case(sc) for sc in SCENARIOS}
        expected = path_case(EXPECTED)
        for sc in SCENARIOS:
            self.assertEqual(paths[sc].assets, first.assets)
            self.assertEqual(paths[sc].n, first.n)
        p = probabilities()
        for n in expected.n:
            for g in expected.g:
                self.assertAlmostEqual(expected.q(n,g,"pMaxOutput"),
                    sum(p[sc]*paths[sc].q(n,g,"pMaxOutput") for sc in SCENARIOS), places=6)
            for e in expected.e:
                self.assertAlmostEqual(expected.q(n,e,"pEnergyInflow"),
                    sum(p[sc]*paths[sc].q(n,e,"pEnergyInflow") for sc in SCENARIOS), places=6)

    def test_hand_enumerated_information_value(self):
        # One-hour 10 MW generator, EUR 75 startup, EUR 10/MWh shortage.
        # Two demand scenarios: 0 and 20 MW with equal probability.
        def cost(on,demand):
            return 75*on + 10*max(0,demand-10*on)
        demand = (0,20)
        expected = lambda on: sum(cost(on,d) for d in demand)/2
        ev_policy=min((0,1),key=lambda on: cost(on,10))
        ws=sum(min(cost(on,d) for on in (0,1)) for d in demand)/2
        rp=min(expected(on) for on in (0,1))
        eev=expected(ev_policy)
        self.assertEqual((ev_policy,ws,rp,eev,rp-ws,eev-rp),(1,87.5,100,125,12.5,25))


if __name__ == "__main__":
    unittest.main()
