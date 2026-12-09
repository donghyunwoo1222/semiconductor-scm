"""classify_diffs.py 시험 (이슈 #13). 검증기 출력을 복사해 쿼리처럼 쓰고, 모호 항목 A1·A2만 일부러 만들어 조정 후 0이 되는지, 그 밖의 차이(제외 조건을 벗어난 것 포함)는 남는지, 종료 코드가 원본 불일치를 가리지 않는지 본다."""
import contextlib
import csv
import io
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
        self.root = root
        self.inp = os.path.join(root, "csv", "random", "seed1")
        g.gen_random(1, self.inp)
        self.s = os.path.join(root, "run", "seed1", "spec")
        self.q = os.path.join(root, "run", "seed1", "query")
        subprocess.run([sys.executable, "-I", os.path.join(HERE, "spec_calc.py"), self.inp, self.s], check=True, capture_output=True)
        shutil.copytree(self.s, self.q)

    def tearDown(self):
        self.tmp.cleanup()

    def run_split(self):
        raw, adj, n1, n2, _ = cd.split(cd.load(self.q), cd.load(self.s), self.inp)
        return sum(1 for t in raw if raw[t]), sum(1 for t in adj if adj[t]), n1, n2

    def run_main(self, *extra):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return cd.main([os.path.join(self.root, "run"), "--csv-root", os.path.join(self.root, "csv")] + list(extra))

    def make_a1(self):
        k = rd(os.path.join(self.q, "Kpi.csv"))
        k.insert(1, ["KpiFillCurrent", "PART-999", ""])  # 수요 줄 없는 자재 행
        wr(os.path.join(self.q, "Kpi.csv"), k)

    def make_a2(self, add_to_input=True, allocated="0"):
        """검증기에만 있는 Option 행(복제)을 만들고 Q06을 양쪽 DQ에 둔다. 원래 안은 쿼리 ResidualSupply에 남아 형제가 된다."""
        r = rd(os.path.join(self.s, "ResidualSupply.csv"))
        opt = next(x for x in r[1:] if x[0] == "Option")
        clone = list(opt)
        clone[1] = "OPT-X1"
        clone[4] = allocated
        clone[5] = str(int(clone[3]) - int(allocated))
        wr(os.path.join(self.s, "ResidualSupply.csv"), r + [clone])
        for folder in (self.q, self.s):
            d = rd(os.path.join(folder, "DQ_Issues.csv"))
            d.append(["Q06", "오류", "ResponseOptions", "OPT-X1", "x"])
            wr(os.path.join(folder, "DQ_Issues.csv"), d)
        if add_to_input:
            ro = rd(os.path.join(self.inp, "ResponseOptions.csv"))
            src = next(x for x in ro[1:] if x[0] == opt[1])
            new = list(src)
            new[0] = "OPT-X1"
            wr(os.path.join(self.inp, "ResponseOptions.csv"), ro + [new])

    def test_identical(self):
        self.assertEqual(self.run_split(), (0, 0, 0, 0))
        self.assertEqual(self.run_main(), 0)

    def test_a1_a2_only_are_adjusted_away(self):
        self.make_a1()
        self.make_a2()
        self.assertEqual(self.run_split(), (2, 0, 1, 1))

    def test_a1_not_excluded_when_part_has_demand(self):
        # 수요가 있는 자재의 Kpi 행이 빈 값이고 검증기에 없으면 모호 항목이 아니다
        k = rd(os.path.join(self.q, "Kpi.csv"))
        sk = rd(os.path.join(self.s, "Kpi.csv"))
        row = next(x for x in k[1:] if x[0] == "KpiFillCurrent" and x[1] != "ALL")
        row[2] = ""
        wr(os.path.join(self.q, "Kpi.csv"), k)
        wr(os.path.join(self.s, "Kpi.csv"), [x for x in sk if not (x[0] == row[0] and x[1] == row[1])])
        raw, adj, n1, n2 = self.run_split()
        self.assertEqual((raw, adj, n1, n2), (1, 1, 0, 0))

    def test_a2_not_excluded_without_sibling_or_with_allocation(self):
        self.make_a2(add_to_input=False)  # 입력에서 형제 관계를 확인할 수 없다
        self.assertEqual(self.run_split(), (1, 1, 0, 0))
        shutil.rmtree(os.path.join(self.root, "run"))
        shutil.rmtree(os.path.join(self.root, "csv"))
        self.setUp()
        self.make_a2(allocated="1")  # 배정이 있는 행은 "둘째 안"이 아니다
        self.assertEqual(self.run_split()[1], 1)

    def test_other_difference_remains(self):
        k = rd(os.path.join(self.q, "Kpi.csv"))
        k[1][2] = "0.1234"
        wr(os.path.join(self.q, "Kpi.csv"), k)
        raw, adj, n1, n2 = self.run_split()
        self.assertEqual((raw, adj), (1, 1))
        self.assertEqual(self.run_main("--allow-known"), 1)

    def test_exit_code_does_not_hide_raw_mismatch(self):
        self.make_a1()
        self.make_a2()
        self.assertEqual(self.run_main(), 1)  # 기본: 원본 불일치가 있으면 실패
        self.assertEqual(self.run_main("--allow-known"), 0)  # 알려진 모호 항목만이라고 명시했을 때만 통과

    def test_no_cases_is_input_error(self):
        shutil.rmtree(os.path.join(self.root, "run"))
        os.makedirs(os.path.join(self.root, "run"))
        self.assertEqual(self.run_main(), 2)


if __name__ == "__main__":
    unittest.main()
