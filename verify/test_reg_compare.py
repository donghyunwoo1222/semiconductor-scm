"""reg_compare.py 시험: 이슈 #12 경계·음성 사례(정수 1 차이, 반올림 경계, 행 누락, DQ 초과, null 대 0, 접두사 차이, 열 불일치).
실행: python -I verify/test_reg_compare.py
입력은 spec_calc.py가 낸 골든 S0 CSV 형식을 이 파일에서 직접 만든다. 기대값은 이슈 #12 표에서 옮겼다."""
import csv
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import reg_compare as rc  # noqa: E402

ALLOC = [dict(PartID="PART-001", DemandID="D-01", EventID="EV-A", Stage="1", SupplyType="Stock", SupplyID="PART-001", AllocQty="10", SupplyEta="", OnTime="Y"),
         dict(PartID="PART-001", DemandID="D-02", EventID="EV-B", Stage="1", SupplyType="Stock", SupplyID="PART-001", AllocQty="5", SupplyEta="", OnTime="Y")]
EV = [dict(EventID="EV-A", ReadinessCurrent="0.6667", ReadinessOnTime="1.0000", EventStatus="정상")]
DQ = [dict(RuleID="Q02", Severity="경고", TableName="CycleCount", RowKey="CC-2", Detail="x")]


def cp(rows):
    return [dict(r) for r in rows]


class Compare(unittest.TestCase):
    def test_identical_passes(self):
        self.assertEqual(rc.compare("Allocation", cp(ALLOC), cp(ALLOC)), [])

    def test_int_off_by_one_fails_only_that_row(self):
        q = cp(ALLOC); q[1]["AllocQty"] = "6"
        pr = rc.compare("Allocation", q, cp(ALLOC))
        self.assertEqual(len(pr), 1)
        self.assertIn("D-02", pr[0]); self.assertIn("AllocQty", pr[0]); self.assertNotIn("D-01", pr[0])

    def test_ratio_rounding_boundary_matches(self):
        q = cp(EV); q[0]["ReadinessCurrent"] = "0.66665"   # HALF_UP 4자리 -> 0.6667
        self.assertEqual(rc.compare("EventStatus", q, cp(EV)), [])
        q[0]["ReadinessCurrent"] = "0.66664"
        self.assertEqual(len(rc.compare("EventStatus", q, cp(EV))), 1)

    def test_excel_double_matches_4dp(self):
        q = cp(EV); q[0]["ReadinessCurrent"] = "0.66666666666666663"; q[0]["ReadinessOnTime"] = "1"
        self.assertEqual(rc.compare("EventStatus", q, cp(EV)), [])

    def test_missing_row_listed_with_key(self):
        pr = rc.compare("Allocation", cp(ALLOC)[:1], cp(ALLOC))
        self.assertTrue(any("누락" in p and "D-02" in p and "Stage" not in p and "(D-02, 1, PART-001)" in p for p in pr), pr)

    def test_extra_row_listed(self):
        q = cp(ALLOC) + [dict(ALLOC[0], DemandID="D-09")]
        pr = rc.compare("Allocation", q, cp(ALLOC))
        self.assertTrue(any("초과" in p and "D-09" in p for p in pr), pr)

    def test_dq_extra_key_fails_and_detail_ignored(self):
        q = cp(DQ) + [dict(RuleID="Q07", Severity="경고", TableName="X", RowKey="Y", Detail="fake")]
        pr = rc.compare("DQ_Issues", q, cp(DQ))
        self.assertEqual(len(pr), 1); self.assertIn("(Q07, Y)", pr[0])
        q2 = cp(DQ); q2[0]["Detail"] = "다른 문구"; q2[0]["Severity"] = "오류"   # 집합 비교: RuleID, RowKey만
        self.assertEqual(rc.compare("DQ_Issues", q2, cp(DQ)), [])

    def test_dq_missing_key(self):
        self.assertTrue(any("누락" in p for p in rc.compare("DQ_Issues", [], cp(DQ))))

    def test_null_vs_zero_mismatch(self):
        q = cp(EV); q[0]["ReadinessCurrent"] = ""
        e = cp(EV); e[0]["ReadinessCurrent"] = "0.0000"
        self.assertEqual(len(rc.compare("EventStatus", q, e)), 1)
        self.assertEqual(len(rc.compare("EventStatus", e, q)), 1)
        self.assertEqual(rc.compare("EventStatus", q, cp(q)), [])   # null끼리는 일치

    def test_strings_not_normalized(self):
        q = cp(ALLOC); q[0]["OnTime"] = "Y "
        pr = rc.compare("Allocation", q, cp(ALLOC))
        self.assertTrue(any("OnTime" in p for p in pr), pr)   # 공백 차이도 불일치
        q = cp(ALLOC); q[0]["SupplyID"] = "part-001"
        pr = rc.compare("Allocation", q, cp(ALLOC))
        self.assertTrue(any("누락" in p for p in pr) and any("초과" in p for p in pr), pr)  # 키 대소문자 차이는 누락+초과

    def test_duplicate_key_reported(self):
        pr = rc.compare("Allocation", cp(ALLOC) + cp(ALLOC)[:1], cp(ALLOC))
        self.assertTrue(any("키 중복" in p for p in pr), pr)

    def test_golden_partial_and_complete(self):
        g = [dict(EventID="EV-A", ReadinessCurrent="0.6667")]
        self.assertEqual(rc.compare_golden("EventStatus", cp(EV), g, False), [])
        q = cp(EV) + [dict(EV[0], EventID="EV-B")]
        self.assertEqual(rc.compare_golden("EventStatus", q, g, False), [])
        self.assertTrue(rc.compare_golden("EventStatus", q, g, True))
        self.assertTrue(rc.compare_golden("EventStatus", cp(EV), [dict(EventID="EV-Z")], False))
        self.assertTrue(rc.compare_golden("EventStatus", cp(EV), [dict(EventID="EV-A", EventStatus="위험")], False))


def write(folder, table, rows):
    with open(os.path.join(folder, table + ".csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(rc.COLS[table])
        for r in rows:
            w.writerow([r.get(c, "") for c in rc.COLS[table]])


class Cli(unittest.TestCase):
    def test_exit_codes_and_missing_file(self):
        with tempfile.TemporaryDirectory() as d:
            q, s = os.path.join(d, "q"), os.path.join(d, "s")
            os.makedirs(q); os.makedirs(s)
            for t in rc.TABLES:
                write(q, t, []); write(s, t, [])
            out = os.path.join(d, "o.csv")
            run = lambda: subprocess.run([sys.executable, "-I", os.path.join(HERE, "reg_compare.py"), "--state", "T", "--query", q, "--spec", s, "--out", out],
                                         capture_output=True)
            self.assertEqual(run().returncode, 0)
            write(q, "Allocation", ALLOC)
            self.assertEqual(run().returncode, 1)
            os.remove(os.path.join(q, "Kpi.csv"))
            r = run()
            self.assertEqual(r.returncode, 2)
            with open(out, encoding="utf-8") as f:
                self.assertIn("compare-input", f.read())


if __name__ == "__main__":
    unittest.main()
