"""이슈 #15 이슈 본문의 기준 숫자(S0~S3, S7a, S7b)와 기대값 계산이 일치하는지, 빈 값 경계를 시험한다."""
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pbi_expected as P  # noqa: E402


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.res = {}
        for s in P.STATES:
            cls.res[s] = os.path.join(cls.tmp.name, s)
            r = subprocess.run([sys.executable, "-I", os.path.join(P.HERE, "spec_calc.py"),
                                os.path.join(P.ROOT, "data", "csv", "golden", s), cls.res[s]], capture_output=True)
            assert r.returncode == 0, s

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_s0_issue_numbers(self):
        m = P.measures(self.res["S0"], part="PART-001")
        self.assertEqual(m["KpiFillCurrent"], "0.7500")
        self.assertEqual(P.measures(self.res["S0"])["KpiInventoryAccuracy"], "0.6667")
        self.assertEqual(P.measures(self.res["S0"], event="EV-B")["ReadinessCurrent"], "0.5000")
        self.assertEqual(P.measures(self.res["S0"], event="EV-A")["ReadinessOnTime"], "1.0000")
        res = {(r["SupplyType"], r["SupplyID"]): r["ResidualQty"] for r in P.rd(self.res["S0"], "ResidualSupply")}
        self.assertEqual(res[("Inbound", "IB-001")], "0")  # 이슈 본문: S0 IB-001 잔여 0
        res1 = {(r["SupplyType"], r["SupplyID"]): r["ResidualQty"] for r in P.rd(self.res["S1"], "ResidualSupply")}
        self.assertEqual(res1[("Inbound", "IB-001")], "5")  # S1 이관 선택 후 5
        self.assertEqual(P.measures(self.res["S0"])["ResidualQty"], str(sum(int(v) for v in res.values())))

    def test_cross_check_fill_equals_kpi(self):
        for s in P.STATES:
            m = P.measures(self.res[s])
            self.assertEqual(m["FillCurrent"], m["KpiFillCurrent"], s)

    def test_s1_s3_s7(self):
        self.assertEqual(P.measures(self.res["S1"], event="EV-B")["ReadinessOnTime"], "1.0000")
        self.assertEqual(P.measures(self.res["S3"], event="EV-B")["ReadinessCurrent"], "1.0000")
        self.assertEqual(P.measures(self.res["S7a"], event="EV-C")["ReadinessCurrent"], "0.6667")
        self.assertEqual(P.measures(self.res["S7b"], event="EV-C")["ReadinessCurrent"], "1.0000")

    def test_blank_rules(self):
        self.assertIsNone(P.ratio(0, 0))
        self.assertEqual(P.r4(None), "빈 값")
        self.assertIsNone(P.rmin(["", ""]))
        self.assertEqual(P.r4(P.rmin(["0.5", "", "1"])), "0.5000")

    def test_unknown_part_is_blank(self):
        m = P.measures(self.res["S0"], part="ZZ-NONE")
        self.assertEqual((m["FillCurrent"], m["KpiFillCurrent"]), ("빈 값", "빈 값"))

    def test_build_marks_python(self):
        t = P.build(self.res)
        self.assertIn("파이썬 계산이다", t)
        for s in P.STATES:
            self.assertIn(f"## {s}", t)


if __name__ == "__main__":
    unittest.main()
