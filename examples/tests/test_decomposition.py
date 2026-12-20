"""Check the exact dispatch projection and supporting cuts independently."""
import itertools
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"python"), str(ROOT/"validation")]
from decomposition import load_case, oracle, policy
from gep_reference import load_study, merit


class DecompositionOracleTest(unittest.TestCase):
    def test_cost_and_global_cut_validity(self):
        case = load_case()
        s = load_study("base")
        trials = [np.asarray(z, dtype=float) for z in itertools.product((0,1), repeat=case.n)]
        trials += [np.array([.37,.12,.63]), np.array([1.,0.,.5659649224741198])]
        for z in trials:
            caps = {g: z[j]*s.assets[g]["pMaxNewCapacity"] for j,g in enumerate(case.names)}
            self.assertAlmostEqual(policy(case,z)*1e6, merit(s,caps)["objective"], delta=.01)
            for i in range(case.ns):
                v,c = oracle(case,i,z)
                self.assertAlmostEqual(c[0]+c[1:]@z,v,delta=1e-8)
                for other in trials:
                    self.assertLessEqual(c[0]+c[1:]@other,oracle(case,i,other)[0]+1e-8)


if __name__ == "__main__":
    unittest.main()
