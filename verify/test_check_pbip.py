import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_pbip as C  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PBI = os.path.join(HERE, "..", "pbi")
CONTRACT = os.path.join(HERE, "..", "docs", "P0_설계계약서.md")
TBL = os.path.join("SCM_Report.SemanticModel", "definition", "tables")
VIS = os.path.join("SCM_Report.Report", "definition", "pages")


class T(unittest.TestCase):
    def mutate(self, rel, old, new):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        dst = os.path.join(d, "pbi")
        shutil.copytree(PBI, dst)
        p = os.path.join(dst, rel)
        s = open(p, encoding="utf-8").read()
        self.assertIn(old, s)
        open(p, "w", encoding="utf-8", newline="").write(s.replace(old, new, 1))
        return C.check(dst, CONTRACT)

    def has(self, v, frag):
        self.assertTrue(any(frag in x for x in v), (frag, v))

    def test_contract_has_8_tables(self):
        t = C.contract_tables(CONTRACT)
        self.assertEqual(len(t), 8)
        self.assertEqual(t["Kpi"], ["Metric", "Scope", "Value"])
        self.assertEqual(len(t["LineStatus"]), 16)  # 6.7 실무 조치 열 4개 추가(2026-12-10)

    def test_clean(self):
        self.assertEqual(C.check(PBI, CONTRACT), [])

    def test_schema_version(self):
        v = self.mutate(os.path.join("SCM_Report.Report", "definition", "version.json"), "1.0.0", "9.9.9")
        self.has(v, "$schema")

    def test_missing_column(self):
        v = self.mutate(os.path.join(TBL, "Kpi.tmdl"), "\tcolumn Scope\n", "\tcolumn Scop\n")
        self.has(v, "Kpi: 열")

    def test_space_indent(self):
        v = self.mutate(os.path.join(TBL, "EventStatus.tmdl"), "\tcolumn EventID", "    column EventID")
        self.has(v, "공백으로 시작")

    def test_forbidden_dax(self):
        v = self.mutate(os.path.join(TBL, "Kpi.tmdl"), "DIVIDE(SUM(LineStatus[CurrentQty])",
                                                       "DIVIDE(SUMX(LineStatus, LineStatus[CurrentQty])")
        self.has(v, "SUMX")

    def test_divide_third_arg(self):
        v = self.mutate(os.path.join(TBL, "Kpi.tmdl"), "SUM(LineStatus[Qty]))\n\t\tformatString: 0.00%\n\t\tdisplayFolder: 측정값\n\t\tlineageTag: 6f1d7a10-0002-4000-8000-000000000001",
                        "SUM(LineStatus[Qty]), 0)\n\t\tformatString: 0.00%\n\t\tdisplayFolder: 측정값\n\t\tlineageTag: 6f1d7a10-0002-4000-8000-000000000001")
        self.has(v, "세 번째 인수")

    def test_bidirectional(self):
        v = self.mutate(os.path.join("SCM_Report.SemanticModel", "definition", "relationships.tmdl"),
                        "\ttoColumn: EventStatus.EventID\n", "\ttoColumn: EventStatus.EventID\n\tcrossFilteringBehavior: bothDirections\n")
        self.has(v, "양방향")

    def test_bad_field_in_visual(self):
        v = self.mutate(os.path.join(VIS, "op_summary", "visuals", "t1_events", "visual.json"),
                        '"Property": "EventStatus"', '"Property": "Nope"')
        self.has(v, "없는 열")

    def test_bom(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        dst = os.path.join(d, "pbi")
        shutil.copytree(PBI, dst)
        p = os.path.join(dst, "SCM_Report.Report", "definition.pbir")
        open(p, "wb").write(b"\xef\xbb\xbf" + open(p, "rb").read())
        self.has(C.check(dst, CONTRACT), "BOM")

    def test_m_transform_rejected(self):
        v = self.mutate(os.path.join(TBL, "Breakeven.tmdl"), "Typed = Table.TransformColumnTypes",
                        "Typed = Table.SelectRows(Sheet, each true), T2 = Table.TransformColumnTypes")
        self.has(v, "변환")


if __name__ == "__main__":
    unittest.main()
