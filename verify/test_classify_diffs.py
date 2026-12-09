"""classify_diffs.py 시험 (이슈 #13). 검증기 출력을 복사해 쿼리처럼 쓰고, 모호 항목 A1·A2만 일부러 만들어 조정 후 0이 되는지, 그 밖의 차이는 남는지 본다."""
import csv
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import classify_diffs as cd  # noqa: E402
import gen_data as g  # noqa: E402


def rd(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.reader(f))


def wr(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = self.tmp.name
        g.gen_random(1, os.path.join(root, "in"))
        subprocess.run([sys.executable, "-I", os.path.join(HERE, "spec_calc.py"), os.path.join(root, "in"), os.path.join(root, "spec")],
                       check=True, capture_output=True)
        shutil.copytree(os.path.join(root, "spec"), os.path.join(root, "query"))
        self.q = os.path.join(root, "query")
        self.s = os.path.join(root, "spec")

    def tearDown(self):
        self.tmp.cleanup()

    def run_split(self):
        raw, adj, n1, n2, _ = cd.split(cd.load(self.q), cd.load(self.s))
        return sum(1 for t in raw if raw[t]), sum(1 for t in adj if adj[t]), n1, n2

    def test_identical(self):
        self.assertEqual(self.run_split(), (0, 0, 0, 0))

    def test_a1_a2_only_are_adjusted_away(self):
        k = rd(os.path.join(self.q, "Kpi.csv"))
        k.insert(1, ["KpiFillCurrent", "PART-999", ""])  # 수요 줄 없는 자재 행
        wr(os.path.join(self.q, "Kpi.csv"), k)
        # 검증기의 Option 행 하나를 쿼리에서 빼고 DQ에 Q06을 둔다(둘째 이후 안)
        r = rd(os.path.join(self.q, "ResidualSupply.csv"))
        opt = next(x for x in r[1:] if x[0] == "Option")
        wr(os.path.join(self.q, "ResidualSupply.csv"), [x for x in r if x is not opt])
        d = rd(os.path.join(self.q, "DQ_Issues.csv"))
        if not any(x[0] == "Q06" and x[3] == opt[1] for x in d[1:]):
            d.append(["Q06", "오류", "ResponseOptions", opt[1], "x"])
            wr(os.path.join(self.q, "DQ_Issues.csv"), d)
            s = rd(os.path.join(self.s, "DQ_Issues.csv"))
            s.append(["Q06", "오류", "ResponseOptions", opt[1], "x"])
            wr(os.path.join(self.s, "DQ_Issues.csv"), s)
        raw, adj, n1, n2 = self.run_split()
        self.assertEqual((raw, adj, n1, n2), (2, 0, 1, 1))

    def test_other_difference_remains(self):
        k = rd(os.path.join(self.q, "Kpi.csv"))
        k[1][2] = "0.1234"
        wr(os.path.join(self.q, "Kpi.csv"), k)
        raw, adj, n1, n2 = self.run_split()
        self.assertEqual((raw, adj), (1, 1))


if __name__ == "__main__":
    unittest.main()
