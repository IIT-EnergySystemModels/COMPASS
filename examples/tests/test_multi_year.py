"""Independent regression and information-structure checks for 16G-ADV-I."""
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"python"),str(ROOT/"validation")]
from multi_year_data import CASES,load_study
from adv_i_reference import FIXTURE,reference,annual_cost,evaluate


class MultiYearTests(unittest.TestCase):
    def test_node_counts_and_weights(self):
        for c,expected in zip(CASES,[(2,336),(2,1008),(3,504),(3,1512)]):
            s=load_study(c)
            self.assertEqual((len(s.nodes),len(s.states)),expected)
            for h in s.nodes:
                self.assertAlmostEqual(sum(s.hours[k] for k in s.states if k[0]==h),8736)
            self.assertAlmostEqual(sum(r.probability for r in s.nodes.values() if r.year==2),1)

    def test_isolated_weather_uncertainty(self):
        d,w=load_study("det"),load_study("weather")
        for n in ("n001","n019","n168"):
            k=("Y1","mean",n)
            for sc,p in (("WS003",0.5),("WS021",0.3),("WS029",0.2)):
                self.assertAlmostEqual(d.demand[k],w.demand["Y1",sc,n])
                self.assertAlmostEqual(w.hours["Y1",sc,n],52*p)
                self.assertAlmostEqual(d.availability[k]["NewOCGT"],w.availability["Y1",sc,n]["NewOCGT"])
            for g in d.assets:
                self.assertAlmostEqual(d.availability[k][g],sum(p*w.availability["Y1",sc,n][g]
                    for sc,p in (("WS003",0.5),("WS021",0.3),("WS029",0.2))))

    def test_discounted_installed_stock_charge(self):
        s=load_study("det")
        policy={"Y1":(1,0,0),"Y2":(1,0,0)}
        self.assertAlmostEqual(evaluate(s,policy)["investment"],90e6+90e6/1.04,places=5)
        self.assertAlmostEqual(annual_cost(s,"Y2",(2,0,0))[0],180e6,places=5)

    def test_enum_and_full_distribution(self):
        refs=reference(); stored=json.loads(FIXTURE.read_text())
        for c in CASES:
            self.assertAlmostEqual(refs[c]["objective"],stored[c]["objective"],places=3)
            self.assertAlmostEqual(refs[c]["full_objective"],stored[c]["full_objective"],places=3)
            self.assertGreaterEqual(refs[c]["full_objective"]+0.15,refs["both"]["objective"])
        self.assertEqual(refs["both"]["stocks"]["Y1"],(1,0,1))
        self.assertEqual(refs["both"]["stocks"]["Low"],(2,0,1))
        self.assertEqual(refs["both"]["stocks"]["High"],(2,0,2))
        self.assertGreater(refs["det"]["full_ens_mwh"],0)
        self.assertAlmostEqual(refs["both"]["full_ens_mwh"],0)


if __name__=="__main__":
    unittest.main()
