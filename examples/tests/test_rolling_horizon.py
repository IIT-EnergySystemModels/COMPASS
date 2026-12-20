"""Regression checks for the rolling-horizon boundary and time accounting."""
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"python"),str(ROOT/"validation")]
from rolling_horizon_data import (Window,carry,load_week,solution_key,subcase,windows)
from adv_r_reference import independent_bundle,reconstruct_boundary


class RollingHorizonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.week=load_week()

    def test_windows_cover_week_exactly(self):
        ws=windows("rolling")
        self.assertEqual(len(ws),7)
        self.assertEqual([i for w in ws for i in w.kept],self.week.n)
        self.assertEqual(ws[-1],Window(145,192,168))
        self.assertEqual([w.target for w in ws],[None]*5+["n168","n168"])
        self.assertEqual(windows("full"),[Window(1,168,168)])
        with self.assertRaises(ValueError):
            windows("rolling",24,48)

    def test_wrap_all_profiles(self):
        final=subcase(self.week,windows("rolling")[-1],self.week.assets)
        self.assertEqual(final.time["n169"],self.week.time["n001"])
        self.assertEqual(final.time["n192"],self.week.time["n024"])
        for g in final.g:
            self.assertEqual(final.profile["n169",g],self.week.profile["n001",g])
        b=independent_bundle(final,"n168")
        terminal=[r for r in b["terms"] if r[1]=="eStorageTerminal"]
        self.assertEqual(len(terminal),len(final.e))
        self.assertTrue(all("n=n168|" in r[4] for r in terminal))

    def test_only_implemented_history_transferred(self):
        week=self.week
        w=Window(1,48,24)
        c=subcase(week,w,week.assets)
        x={}
        # Late startup then contradictory provisional shutdown: only the two
        # implemented on-hours count towards the four-hour minimum.
        for i in w.ids:
            h=int(i[1:])
            for g in c.t:
                u=int(g=="CCGT_1" and 23<=h<=24)
                x[solution_key("vCommitment",i,g)]=u
                x[solution_key("vOutput",i,g)]=80*u
            for g in c.e:
                x[solution_key("vStorage",i,g)]=0.0 if h>24 else 100.0
        a=carry(c,x,w.kept)
        self.assertEqual(a["CCGT_1"]["pInitialCommitment"],1)
        self.assertEqual(a["CCGT_1"]["pInitialOutput"],80)
        self.assertEqual(a["CCGT_1"]["pInitialUpTime"],2)
        self.assertEqual(a["CCGT_1"]["pInitialDownTime"],0)
        self.assertEqual(a["Nuclear_1"]["pInitialDownTime"],24)
        self.assertEqual(a["Battery"]["pInitialStorage"],100)
        self.assertEqual(a["Battery"]["pTerminalStorage"],650)
        expected=reconstruct_boundary(week,x,24)
        self.assertTrue(all(a[g][f]==v for (g,f),v in expected.items()))
        next_case=subcase(week,windows("rolling")[1],a)
        b=independent_bundle(next_case,None)
        initial=[r for r in b["rows"] if r[1]=="eInitialCommitment" and "t=CCGT_1" in r[2]]
        self.assertEqual([r[2] for r in initial],["n=n025|t=CCGT_1","n=n026|t=CCGT_1"])
        self.assertTrue(all(r[5]==r[6]==1 for r in initial))
        nuclear=[r for r in b["rows"] if r[1]=="eInitialCommitment" and "t=Nuclear_1" in r[2]]
        self.assertEqual(len(nuclear),48)
        self.assertTrue(all(r[5]==r[6]==0 for r in nuclear))

    def test_initial_age_continues_without_transition(self):
        c=subcase(self.week,Window(1,2,2),self.week.assets)
        x={}
        for i in c.n:
            for g in c.t:
                x[solution_key("vCommitment",i,g)]=c.a(g,"pInitialCommitment")
                x[solution_key("vOutput",i,g)]=c.a(g,"pInitialOutput")
            for g in c.e:
                x[solution_key("vStorage",i,g)]=c.a(g,"pInitialStorage")
        a=carry(c,x,c.n)
        self.assertEqual(a["Nuclear_1"]["pInitialUpTime"],170)
        self.assertEqual(a["CCGT_1"]["pInitialDownTime"],5)


if __name__=="__main__":
    unittest.main()
