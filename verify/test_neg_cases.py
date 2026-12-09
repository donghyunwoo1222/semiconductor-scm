"""neg_cases.py 판정 시험 (이슈 #13). 검증기 출력을 "쿼리 결과"로 쓰면 n1a/n1b/n3/n4는 통과해야 하고, 기대를 일부러 깨면(D-03 줄 삭제, Q08 하나 더) 예외 없이 FAIL이어야 한다."""
import csv
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import neg_cases as nc  # noqa: E402
import gen_data as g  # noqa: E402


def spec(inp, out):
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "spec_calc.py"), inp, out], check=True, capture_output=True)


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        r = cls.tmp.name
        nc.make(os.path.join(r, "neg"))
        os.makedirs(os.path.join(r, "base_in"))
        g.gen_alt(os.path.join(r, "base_in"), "S0")
        spec(os.path.join(r, "base_in"), os.path.join(r, "base"))
        cls.base = os.path.join(r, "base")
        cls.runout = os.path.join(r, "run")
        for n in nc.CASES:
            if n == "n2_colmap_missing":
                continue
            d = os.path.join(cls.runout, "dir-" + n)
            spec(os.path.join(r, "neg", n), os.path.join(d, "spec"))
            shutil.copytree(os.path.join(d, "spec"), os.path.join(d, "query"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def judge(self):
        return {n: ok for n, ok, _ in nc.judge(self.runout, self.base)}

    def test_baseline_passes_and_n2_without_failure_log_fails(self):
        r = self.judge()
        self.assertEqual({n: v for n, v in r.items() if n != "n2_colmap_missing"}, {n: True for n in nc.CASES if n != "n2_colmap_missing"})
        self.assertFalse(r["n2_colmap_missing"])

    def test_n1b_without_d03_fails_without_exception(self):
        p = os.path.join(self.runout, "dir-n1b_unmapped_return", "query", "LineStatus.csv")
        with open(p, encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f))
        keep = [x for x in rows if x[0] != "D-03"]
        with open(p, "w", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(keep)
        try:
            self.assertFalse(self.judge()["n1b_unmapped_return"])
        finally:
            with open(p, "w", encoding="utf-8", newline="") as f:
                csv.writer(f, lineterminator="\n").writerows(rows)

    def test_n4_extra_q08_fails(self):
        p = os.path.join(self.runout, "dir-n4_dup_pk", "query", "DQ_Issues.csv")
        with open(p, encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f))
        with open(p, "w", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(rows + [["Q08", "오류", "Demand", "D-02", "x"]])
        try:
            self.assertFalse(self.judge()["n4_dup_pk"])
        finally:
            with open(p, "w", encoding="utf-8", newline="") as f:
                csv.writer(f, lineterminator="\n").writerows(rows)


if __name__ == "__main__":
    unittest.main()
