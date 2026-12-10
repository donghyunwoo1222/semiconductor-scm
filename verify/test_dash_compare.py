"""dash_compare.py 시험 (이슈 #14). 실행: python -I verify/test_dash_compare.py"""
import csv
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dash_compare as dc  # noqa: E402


def write(d, name, header, rows):
    with open(os.path.join(d, name + ".csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def fixture():
    """S0 비슷한 작은 사례. (query 폴더, input 폴더)"""
    q, i = tempfile.mkdtemp(), tempfile.mkdtemp()
    write(q, "EventStatus", "EventID ReadinessCurrent ReadinessOnTime EventStatus".split(),
          [["EV-A", "1", "1", "정상"], ["EV-B", "0.5", "0.5", "위험"], ["EV-X", "", "", "자료 없음"]])
    write(q, "LineStatus", "DemandID EventID PartID Qty EffectiveNeedDate CurrentQty OnTimeQty MissingEtaQty FillCurrent FillOnTime LineStatus DataIncomplete ShortQty DaysToNeed SpareOtherCenters NextAction".split(),
          [["D-01", "EV-A", "PART-001", "10", "2026-12-09", "10", "10", "0", "1", "1", "정상", "N", "0", "2", "5", ""],
           ["D-02", "EV-B", "PART-001", "10", "2026-12-11", "5", "5", "0", "0.5", "0.5", "위험", "N", "5", "4", "5", "대응안 선택: OPT-T"],
           ["D-03", "EV-C", "PART-002", "6", "2026-12-13", "4", "4", "0", "0.666666666666667", "0.666666666666667", "위험", "Y", "2", "-1", "0", "데이터 확인"]])
    write(q, "ResidualSupply", "SupplyType SupplyID PartID TotalQty AllocatedQty ResidualQty".split(), [["Inbound", "IB-001", "PART-001", "5", "5", "0"]])
    write(q, "OptionCompare", "OptionID EventID PartID OptionType CoversShortfall DelayDays MarginDays AddCost TotalCost Badge ShipBy LowestCost".split(),
          [["OPT-T", "EV-B", "PART-001", "Transfer", "Y", "0", "1", "35", "35", "", "2026-12-10", "Y"],
           ["OPT-E", "EV-B", "PART-001", "Expedite", "Y", "", "", "120", "", "비교 불가", "", ""]])
    write(q, "Breakeven", "OptionLow OptionHigh PerDay Note".split(), [["OPT-T", "OPT-E", "", "교차 없음, 우세안 = OPT-T"], ["OPT-E", "OPT-R", "13.333", ""]])
    write(q, "Kpi", "Metric Scope Value".split(), [["KpiFillCurrent", "ALL", "0.75"], ["KpiInventoryAccuracy", "ALL", "0.666666666666667"], ["KpiFillCurrent", "PART-001", "0.75"]])
    write(q, "DQ_Issues", "RuleID Severity TableName RowKey Detail".split(),
          [["I01", "정보", "Inbound", "IB-001", "x"], ["Q02", "경고", "CycleCount", "CC-2", "장부 4 실사 3"], ["Q04", "오류", "ResponseOptions", "OPT-T", "초과"]])
    write(q, "Allocation", "PartID DemandID EventID Stage SupplyType SupplyID AllocQty SupplyEta OnTime".split(), [])
    write(i, "Settings", "Key Value Note".split(), [["AsOfDate", "2026-12-07", ""], ["PrimaryCenter", "CEN-P", ""], ["BufferDays", "0", ""], ["DelayCostPerDay", "20", ""], ["CostUnit", "만원", ""]])
    write(i, "Returns", "ReturnID PartID CenterID Qty DueDate InspectionStatus PassedDate".split(), [["RET-001", "PART-002", "CEN-P", "2", "2026-12-10", "Pending", ""]])
    write(i, "CycleCount", "CountID PartID CenterID CountDate BookQty CountQty".split(), [["CC-2", "PART-002", "CEN-P", "2026-12-06", "4", "3"]])
    write(i, "ResponseOptions", "OptionID EventID PartID OptionType SourceCenterID Qty ETA EtaStatus ShipDate TransportMode Incoterm TransitDays CustomsDays AddCost".split(),
          [["OPT-T", "EV-B", "PART-001", "Transfer", "CEN-S", "5", "2026-12-10", "확정", "2026-12-09", "Ground", "", "1", "0", "35"],
           ["OPT-E", "EV-B", "PART-001", "Expedite", "", "5", "", "", "2026-12-08", "Air", "DAP", "2", "1", "120"]])
    return q, i


def dash_from(E):
    out = {}
    for name, rows in E.items():
        out[name] = {(r, c): v for r, row in enumerate(rows, 1) for c, v in enumerate(row, 1)}
    return out


class TestFormat(unittest.TestCase):
    def test_pct_half_up(self):
        self.assertEqual(dc.pct("0.66665"), "66.67%")
        self.assertEqual(dc.pct("0.125"), "12.50%")
        self.assertEqual(dc.pct("1"), "100.00%")

    def test_blank_is_no_data(self):
        self.assertEqual(dc.pct(""), "자료 없음")
        self.assertEqual(dc.num2(""), "자료 없음")

    def test_num2(self):
        self.assertEqual(dc.num2("13.335"), "13.34")
        self.assertEqual(dc.num2("85"), "85.00")


class TestExpected(unittest.TestCase):
    def setUp(self):
        self.q, self.i = fixture()
        self.E = dc.expected(self.q, self.i, None)

    def test_scalars(self):
        self.assertEqual(self.E["dash_delay"], [["20 만원/일"]])
        self.assertEqual(self.E["dash_kpi_acc"], [["66.67%"]])
        self.assertEqual(self.E["dash_q08"], [["0"]])
        self.assertEqual(self.E["dash_nerr"], [["1"]])

    def test_events_no_data(self):
        self.assertEqual(self.E["dash_events"][2], ["EV-X", "자료 없음", "자료 없음", "자료 없음"])
        self.assertEqual(self.E["dash_events"][3], ["", "", "", ""])  # 용량 안 빈 줄

    def test_risk_sorted_and_dots(self):
        r = self.E["dash_risk"]
        self.assertEqual([r[0][0], r[1][0]], ["D-02", "D-03"])
        self.assertEqual(r[0][12:14], ["●Q04", ""])          # OPT-T는 (EV-B, PART-001) 줄에 점
        self.assertEqual(r[1][12:14], ["●Q02", ""])          # CC-2는 PART-002의 모든 줄
        self.assertEqual(r[0][5:7], ["D-4", "5"])                # 남은 날, 부족 수량
        self.assertEqual(r[0][11], "대응안 선택: OPT-T")
        self.assertEqual(r[1][5], "D+1")                         # 필요일 지남
        self.assertEqual(r[1][11], "데이터 확인")
        self.assertEqual(r[2][0], "")                            # D-01 정상·조치 없음은 목록에 없다

    def test_normal_line_with_action_listed_last(self):
        import csv as _c
        p = os.path.join(self.q, "LineStatus.csv")
        rows = list(_c.reader(open(p, encoding="utf-8")))
        rows[1][11], rows[1][15] = "Y", "데이터 확인"             # D-01: 정상이지만 데이터 불완전
        with open(p, "w", encoding="utf-8", newline="") as f:
            _c.writer(f, lineterminator="\n").writerows(rows)
        r = dc.expected(self.q, self.i, None)["dash_risk"]
        self.assertEqual([x[0] for x in r[:3]], ["D-02", "D-03", "D-01"])
        self.assertEqual(r[2][10:12], ["정상", "데이터 확인"])

    def test_dq_severity_order(self):
        self.assertEqual([x[0] for x in self.E["dash_dq"][:3]], ["Q04", "Q02", "I01"])

    def test_options_and_breakeven(self):
        self.assertEqual(self.E["dash_opts"][1][5:9], ["비교 불가", "–", "120", "비교 불가"])
        self.assertEqual(self.E["dash_opts"][0][10:12], ["2026-12-10", "최저"])
        self.assertEqual(self.E["dash_opts"][1][10:12], ["–", ""])
        self.assertEqual(self.E["dash_be"][0][2], "교차 없음, 우세안 = OPT-T")
        self.assertEqual(self.E["dash_be"][1][2], "13.33")

    def test_lead_derived_eta(self):
        lead = self.E["dash_lead"]
        self.assertEqual(lead[0][1:], ["Ground", "–", "1", "0", "2026-12-10", "확정"])
        self.assertEqual(lead[1][5:7], ["2026-12-11", "미확정"])   # 12-08 + 2 + 1

    def test_returns_q09(self):
        self.assertEqual(self.E["dash_ret_pending"], [["1"]])
        self.assertEqual(self.E["dash_retlist"][0][5], "")


class TestCompare(unittest.TestCase):
    def setUp(self):
        self.q, self.i = fixture()
        self.E = dc.expected(self.q, self.i, None)

    def test_identical_passes(self):
        self.assertEqual(dc.compare_state(dash_from(self.E), self.E), [])

    def test_one_cell_off_fails_without_normalization(self):
        d = dash_from(self.E)
        d["dash_events"][(2, 2)] = "50.0%"            # 50.00% 아님: 정규화 없이 불일치
        res = dc.compare_state(d, self.E)
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0][:2], ("dash_events", "R2C2"))

    def test_missing_name_fails(self):
        d = dash_from(self.E)
        del d["dash_kpi_fill"]
        self.assertTrue(any(r[0] == "dash_kpi_fill" and r[4] == "FAIL" for r in dc.compare_state(d, self.E)))

    def test_error_text_fails(self):
        d = dash_from(self.E)
        d["dash_kpi_acc"][(1, 1)] = "#DIV/0!"
        self.assertEqual(len(dc.compare_state(d, self.E)), 1)

    def test_selection_unknown_part_is_no_data(self):
        kpi = dc.table(self.q, "Kpi")
        rows = [{"Sel": "ZZ-NONE", "Name": "dash_kpi_fill", "Text": "자료 없음"}, {"Sel": "PART-001", "Name": "dash_kpi_fill", "Text": "75.00%"},
                {"Sel": "PART-001", "Name": "dash_kpi_acc", "Text": "0.75"}]
        res = dc.compare_sel(rows, kpi, None)
        self.assertEqual([r[4] for r in res].count("FAIL"), 2)  # 정확도 불일치 1 + 선택 시험 빠짐 1(ALL)   # PART-001 정확도 행 없음 -> 자료 없음이어야 함

    def test_golden(self):
        golden = {"states": {"S0": {"EventStatus": {"rows": [{"EventID": "EV-B", "ReadinessCurrent": "0.5", "ReadinessOnTime": "0.5", "EventStatus": "위험"}]},
                                    "OptionCompare": {"rows": [{"OptionID": "OPT-T", "TotalCost": "35", "ShipBy": "2026-12-10", "LowestCost": "Y"}]},
                                    "Breakeven": {"rows": [{"OptionLow": "OPT-E", "OptionHigh": "OPT-R", "PerDay": "13.33"}]},
                                    "DQ_Issues": {"complete": True, "rows": [{"RuleID": "Q02", "RowKey": "CC-2"}]},
                                    "LineStatus": {"rows": [{"DemandID": "D-01", "LineStatus": "정상"}, {"DemandID": "D-02", "LineStatus": "위험", "NextAction": "대응안 선택: OPT-T", "ShortQty": "5", "DaysToNeed": "4"}]}}}}
        sel = [{"Sel": "ALL", "Name": "dash_kpi_fill", "Text": "75.00%"}]
        res = dc.golden_check(dash_from(self.E), "S0", golden, self.E, sel)
        bad = [r for r in res if r[4] == "FAIL"]
        # DQ는 일부러 틀리게 줬다(실제 DQ는 3건): 집합 불일치 1건만 FAIL이어야 한다
        self.assertEqual([r[0] for r in bad], ["golden:DQ_Issues 집합"])
        self.assertGreaterEqual(len(res), 6)

    def test_main_exit_codes(self):
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "dash_values.csv"), "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["Name", "Row", "Col", "Text", "Value2"])
            for name, cells in dash_from(self.E).items():
                for (r, c), v in cells.items():
                    w.writerow([name, r, c, v, v])
        out = os.path.join(d, "o.csv")
        args = ["--state", "S0", "--dash", d, "--query", self.q, "--input", self.i, "--out", out]
        self.assertEqual(dc.main(args), 1)  # dash_sel.csv 없음: 자재 선택 시험이 빠져 실패
        with open(os.path.join(d, "dash_sel.csv"), "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["Sel", "Name", "Text"])
            for sel, text in (("ALL", "75.00%"), ("PART-001", "75.00%"), ("ZZ-NONE", "자료 없음")):
                w.writerow([sel, "dash_kpi_fill", text])
        args =["--state", "S0", "--dash", d, "--query", self.q, "--input", self.i, "--out", out]
        self.assertEqual(dc.main(args), 0)
        self.assertEqual(dc.main(["--state", "S0", "--dash", d, "--query", d, "--input", self.i, "--out", out]), 2)  # 결과 표 없음


if __name__ == "__main__":
    unittest.main()
