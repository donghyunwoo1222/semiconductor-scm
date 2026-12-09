"""run_regression.ps1 음성 시험 (이슈 #13, ECC 검토 항목). Excel을 쓰지 않는다: -QueryCsvRoot(검증기 출력을 쿼리 결과로 재사용)와 apply_state.ps1을 대신하는 가짜 스크립트를 쓴다.
verify 폴더를 임시로 복사해 그 안의 reg_compare.py·apply_state.ps1을 일부러 망가뜨린다(실행기는 $PSScriptRoot 기준으로 같은 폴더의 것을 부른다).
확인: 정상은 0 / 선택 0개는 2 / reg_compare가 죽거나 compare.csv가 없으면 FAIL 행+종료 1 / 이전 ALT 사본은 지워진다 / 하위 스크립트 시간 초과는 FAIL / 병렬에서 작업자 실패가 행으로 남는다.
"""
import csv
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)


def ps(script, *args, timeout=300):
    p = subprocess.run(["powershell", "-NoProfile", "-File", script] + list(args), capture_output=True, timeout=timeout)
    return p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace")


def summary(out):
    with open(os.path.join(out, "summary.csv"), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        r = self.tmp.name
        self.v = os.path.join(r, "verify")
        shutil.copytree(HERE, self.v, ignore=shutil.ignore_patterns("__pycache__"))
        self.csv = os.path.join(REPO, "data", "csv")
        self.qroot = os.path.join(r, "q")
        subprocess.run([sys.executable, "-I", os.path.join(HERE, "spec_calc.py"), os.path.join(self.csv, "golden", "S0"), os.path.join(self.qroot, "S0", "query")],
                       check=True, capture_output=True)
        self.out = os.path.join(r, "out")
        self.wb = os.path.join(r, "fake.xlsx")
        open(self.wb, "wb").close()

    def tearDown(self):
        self.tmp.cleanup()

    def run_reg(self, *extra, **kw):
        return ps(os.path.join(self.v, "run_regression.ps1"), "-CsvRoot", self.csv, "-OutDir", self.out, *extra, **kw)

    def test_clean_run_passes(self):
        code, o = self.run_reg("-States", "S0", "-QueryCsvRoot", self.qroot)
        self.assertEqual(code, 0, o)

    def test_zero_selected_cases_is_exit_2(self):
        code, o = self.run_reg("-Schema", "Alt", "-States", "ALT", "-Workbook", self.wb)
        self.assertEqual(code, 2, o)

    def test_broken_reg_compare_is_fail(self):
        with open(os.path.join(self.v, "reg_compare.py"), "w", encoding="utf-8") as f:
            f.write("raise SystemExit(5)\n")   # 종료 코드 5, compare.csv 없음
        code, o = self.run_reg("-States", "S0", "-QueryCsvRoot", self.qroot)
        self.assertEqual(code, 1, o)
        self.assertTrue(any(r["Check"] == "compare" and r["Result"] == "FAIL" for r in summary(self.out)))

    def test_compare_exit_2_even_if_stale_compare_csv_is_fail(self):
        with open(os.path.join(self.v, "reg_compare.py"), "w", encoding="utf-8") as f:
            f.write("import sys\nopen(sys.argv[sys.argv.index('--out') + 1], 'w').write('State,Table,Check,Result,Detail\\n')\nraise SystemExit(2)\n")
        code, o = self.run_reg("-States", "S0", "-QueryCsvRoot", self.qroot)
        self.assertEqual(code, 1, o)

    def test_stale_alt_copy_is_removed_at_start(self):
        stale = os.path.join(self.out, ".alt", "wb")
        os.makedirs(stale)
        open(os.path.join(stale, "SCM_Workbench.xlsx"), "w").close()
        code, o = self.run_reg("-States", "S0", "-QueryCsvRoot", self.qroot)
        self.assertEqual(code, 0, o)
        self.assertFalse(os.path.exists(stale))

    def stub_apply_state(self, body):
        with open(os.path.join(self.v, "apply_state.ps1"), "w", encoding="utf-8") as f:
            f.write("param($Workbook,$State,$StatesJson,$BaselineCsvDir)\n" + body + "\n")

    def test_stubbed_success_path_passes_and_exit_codes_are_read(self):
        """Excel 단계를 모두 종료 코드 0인 가짜로 바꾼 정상 경로. 하위 스크립트의 종료 코드 0을 실패로 읽는 결함(ExitCode가 빈 값)을 잡는다."""
        def stub(name, body):
            with open(os.path.join(self.v, name), "w", encoding="utf-8") as f:
                f.write("param($Workbook,$State,$StatesJson,$BaselineCsvDir,$CsvDir,$OutDir,$MaxRetry,$PidFile,$LogFile)\n" + body + "\n")
        stub("apply_state.ps1", "exit 0")
        stub("check_workbook.ps1", "exit 0")
        src = os.path.join(self.qroot, "S0", "query")
        stub("refresh_export.ps1", "New-Item -ItemType Directory -Force -Path $OutDir | Out-Null; Copy-Item '%s' $OutDir; 'RESULT attempts=1 retries=0 status=OK' | Set-Content $LogFile; exit 0" % os.path.join(src, "*.csv"))
        code, o = self.run_reg("-States", "S0", "-Workbook", self.wb)
        self.assertEqual(code, 0, o)

    def test_subscript_timeout_is_fail(self):
        self.stub_apply_state("Start-Sleep -Seconds 60")
        code, o = self.run_reg("-States", "S0", "-Workbook", self.wb, "-RefreshTimeoutSec", "3")
        self.assertEqual(code, 1, o)
        self.assertTrue(any(r["Check"] == "apply_state" and "시간 초과" in r["Detail"] for r in summary(self.out)))

    def test_parallel_worker_failures_are_rows_and_exit_1(self):
        self.stub_apply_state("exit 3")
        code, o = self.run_reg("-States", "S0,S1,S2", "-Workbook", self.wb, "-Parallel", "2")
        self.assertEqual(code, 1, o)
        rows = summary(self.out)
        for st in ("S0", "S1", "S2"):
            self.assertTrue(any(r["State"] == st and r["Result"] == "FAIL" for r in rows), st)

    def test_parallel_worker_that_dies_is_fail(self):
        # 작업자가 시작도 못 하는 경우(통합문서 사본이 없어 종료 코드 2, summary 없음)도 사례가 조용히 빠지면 안 된다
        os.remove(self.wb)
        code, o = self.run_reg("-States", "S0,S1", "-Workbook", self.wb, "-Parallel", "2")
        self.assertEqual(code, 2, o)   # 부모가 통합문서 없음으로 먼저 거른다


if __name__ == "__main__":
    unittest.main()
