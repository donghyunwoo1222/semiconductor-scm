"""spec_calc 시험. 입력은 계약서 9.1을 이 파일에서 직접 만든다(#4 산출물에 의존하지 않음).
실행: python -I -m unittest verify/test_spec_calc.py
기대값은 계약서 9.2에서 옮긴 것이다. 구현 결과를 보고 맞춘 값이 아니다(어긋나면 불일치 목록으로 보고)."""
import csv
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import spec_calc  # noqa: E402

# 계약서 5장 열 정의(검증기와 별도로 이 파일에 둔다)
IN_COLS = {
    "Events": "EventID EventName InstallDate Status Priority",
    "Demand": "DemandID EventID PartID Qty NeedDate IsRequired",
    "Inventory": "PartID CenterID OnHandQty ReserveQty SnapshotDate",
    "Inbound": "InboundID PartID CenterID OpenQty ReceivedQty ETA EtaStatus Status ReceivedDate "
               "TransportMode Incoterm TransitDays CustomsDays ShipDate",
    "Returns": "ReturnID PartID CenterID Qty DueDate InspectionStatus PassedDate",
    "CycleCount": "CountID PartID CenterID CountDate BookQty CountQty",
    "ResponseOptions": "OptionID EventID PartID OptionType SourceCenterID Qty ETA EtaStatus ShipDate "
                       "TransportMode Incoterm TransitDays CustomsDays AddCost RevisedNeedDate "
                       "RevisedInstallDate ReceivedDate Owner ConfirmBy Status",
    "Settings": "Key Value Note",
    "ColumnMap": "TableName StandardColumn SourceColumn",
    "ValueMap": "TableName Column SourceValue StandardValue",
}
IN_COLS = {k: v.split() for k, v in IN_COLS.items()}
OUT_COLS = {
    "Allocation": "PartID DemandID EventID Stage SupplyType SupplyID AllocQty SupplyEta OnTime",
    "LineStatus": "DemandID EventID PartID Qty EffectiveNeedDate CurrentQty OnTimeQty MissingEtaQty "
                  "FillCurrent FillOnTime LineStatus DataIncomplete",
    "EventStatus": "EventID ReadinessCurrent ReadinessOnTime EventStatus",
    "ResidualSupply": "SupplyType SupplyID PartID TotalQty AllocatedQty ResidualQty",
    "OptionCompare": "OptionID EventID PartID OptionType CoversShortfall DelayDays MarginDays AddCost "
                     "TotalCost Badge",
    "Breakeven": "OptionLow OptionHigh PerDay Note",
    "Kpi": "Metric Scope Value",
    "DQ_Issues": "RuleID Severity TableName RowKey Detail",
}
OUT_COLS = {k: v.split() for k, v in OUT_COLS.items()}


def R(table, **kw):
    row = {c: "" for c in IN_COLS[table]}
    row.update(kw)
    return row


def golden():
    t = {k: [] for k in IN_COLS}
    for k, v in dict(AsOfDate="2026-12-07", PrimaryCenter="CEN-P", PriorityOrder="Asc", BufferDays="0",
                     DelayCostPerDay="20", CostUnit="만원", ToleranceQty="0", InboundPolicy="Sequential",
                     DefaultSnapshotDate="1900-01-01").items():
        t["Settings"].append(R("Settings", Key=k, Value=v))
    for e, d, s, p in [("EV-A", "2026-12-10", "Confirmed", "1"), ("EV-B", "2026-12-12", "Confirmed", "1"),
                       ("EV-C", "2026-12-14", "Confirmed", "2"), ("EV-D", "2026-12-15", "Planned", "3")]:
        t["Events"].append(R("Events", EventID=e, InstallDate=d, Status=s, Priority=p))
    for d, e, p, q, n in [("D-01", "EV-A", "PART-001", "10", "2026-12-09"),
                          ("D-02", "EV-B", "PART-001", "10", "2026-12-11"),
                          ("D-03", "EV-C", "PART-002", "6", "2026-12-13"),
                          ("D-04", "EV-D", "PART-003", "5", "2026-12-14")]:
        t["Demand"].append(R("Demand", DemandID=d, EventID=e, PartID=p, Qty=q, NeedDate=n, IsRequired="Y"))
    for p, c, o, r in [("PART-001", "CEN-P", "15", "0"), ("PART-001", "CEN-S", "7", "2"),
                       ("PART-002", "CEN-P", "4", "0"), ("PART-003", "CEN-P", "20", "0")]:
        t["Inventory"].append(R("Inventory", PartID=p, CenterID=c, OnHandQty=o, ReserveQty=r,
                                SnapshotDate="2026-12-07"))
    t["Inbound"].append(R("Inbound", InboundID="IB-001", PartID="PART-001", CenterID="CEN-P", OpenQty="5",
                          ETA="2026-12-14", EtaStatus="확정", Status="Open"))
    t["Returns"].append(R("Returns", ReturnID="RET-001", PartID="PART-002", CenterID="CEN-P", Qty="2",
                          DueDate="2026-12-10", InspectionStatus="Pending"))
    for c, p, b, n in [("CC-1", "PART-001", "15", "15"), ("CC-2", "PART-002", "4", "3"),
                       ("CC-3", "PART-003", "20", "20")]:
        t["CycleCount"].append(R("CycleCount", CountID=c, PartID=p, CenterID="CEN-P", CountDate="2026-12-06",
                                 BookQty=b, CountQty=n))
    base = dict(EventID="EV-B", PartID="PART-001", Status="Proposed")
    t["ResponseOptions"].append(R("ResponseOptions", OptionID="OPT-T", OptionType="Transfer", SourceCenterID="CEN-S",
                                 Qty="5", ETA="2026-12-10", ShipDate="2026-12-09", TransportMode="Ground",
                                 TransitDays="1", CustomsDays="0", AddCost="35", EtaStatus="확정", **base))
    t["ResponseOptions"].append(R("ResponseOptions", OptionID="OPT-E", OptionType="Expedite", Qty="5",
                                  ETA="2026-12-11", ShipDate="2026-12-08", TransportMode="Air", Incoterm="DAP",
                                  TransitDays="2", CustomsDays="1", AddCost="120", EtaStatus="확정", **base))
    t["ResponseOptions"].append(R("ResponseOptions", OptionID="OPT-R", OptionType="Reschedule", Qty="0",
                                  AddCost="80", RevisedNeedDate="2026-12-14", RevisedInstallDate="2026-12-15",
                                  **base))
    return t


def find(t, table, **kw):
    return next(r for r in t[table] if all(r[k] == v for k, v in kw.items()))


def setting(t, k, v):
    find(t, "Settings", Key=k)["Value"] = v


def opt(t, oid, **kw):
    find(t, "ResponseOptions", OptionID=oid).update(kw)


def s0(t): pass


def s1(t): opt(t, "OPT-T", Status="Selected")


def s2(t): opt(t, "OPT-T", Status="Selected", ETA="2026-12-12")


def s3(t):
    setting(t, "AsOfDate", "2026-12-12")
    opt(t, "OPT-T", Status="Received", ETA="2026-12-12", ReceivedDate="2026-12-12")


def s4(t): opt(t, "OPT-R", Status="Selected")


def s5(t): opt(t, "OPT-E", Status="Selected")


def s6(t): opt(t, "OPT-T", Status="Selected", ETA="", ShipDate="")


def s7b(t):
    setting(t, "AsOfDate", "2026-12-08")
    find(t, "Returns", ReturnID="RET-001").update(InspectionStatus="Passed", PassedDate="2026-12-08")


def s8(t): opt(t, "OPT-T", Status="Selected", Qty="6")


STATES = dict(S0=s0, S1=s1, S2=s2, S3=s3, S4=s4, S5=s5, S6=s6, S7a=s0, S7b=s7b, S8=s8)


def write_inputs(t, folder):
    os.makedirs(folder, exist_ok=True)
    for table, rows in t.items():
        with open(os.path.join(folder, table + ".csv"), "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(IN_COLS[table])
            for r in rows:
                w.writerow([r.get(c, "") for c in IN_COLS[table]])


def slurp(path, mode="rb", **kw):
    with open(path, mode, **kw) as f:
        return f.read()


def read_out(folder):
    out = {}
    for name in OUT_COLS:
        with open(os.path.join(folder, name + ".csv"), encoding="utf-8", newline="") as f:
            out[name] = list(csv.DictReader(f))
    return out


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = self._tmp.name

    def run_tables(self, t, tag="x"):
        inp, outp = os.path.join(self.tmp, tag + "_in"), os.path.join(self.tmp, tag + "_out")
        write_inputs(t, inp)
        self.code = spec_calc.main([inp, outp])
        return read_out(outp)

    def state(self, name):
        t = golden()
        STATES[name](t)
        return self.run_tables(t, name)


def row(out, table, **kw):
    rs = [r for r in out[table] if all(r[k] == v for k, v in kw.items())]
    assert len(rs) == 1, (table, kw, rs)
    return rs[0]


def dq(out):
    return {(r["RuleID"], r["RowKey"]) for r in out["DQ_Issues"]}


# 계약서 9.2: (B 현재, B 전망, B 줄 상태, 잔여 IB-001, DQ 집합)
GOLD = {
    "S0": ("0.5000", "0.5000", "위험", "0", {("Q02", "CC-2")}),
    "S1": ("0.5000", "1.0000", "정상", "5", {("Q02", "CC-2")}),
    "S2": ("0.5000", "0.5000", "위험", "5", {("Q02", "CC-2")}),
    "S3": ("1.0000", "1.0000", "정상", "5", {("Q02", "CC-2"), ("I01", "OPT-T")}),
    "S4": ("0.5000", "1.0000", "정상", "0", {("Q02", "CC-2")}),
    "S5": ("0.5000", "1.0000", "정상", "5", {("Q02", "CC-2")}),
    "S6": ("0.5000", "0.5000", "확인 필요", "5", {("Q01", "OPT-T"), ("Q02", "CC-2")}),
    "S7a": ("0.5000", "0.5000", "위험", "0", {("Q02", "CC-2")}),
    "S7b": ("0.5000", "0.5000", "위험", "0", {("Q02", "CC-2")}),
    "S8": ("0.5000", "0.5000", "위험", "0", {("Q02", "CC-2"), ("Q04", "OPT-T")}),
}
# 규칙에서 나오지만 9.2에 적히지 않은 DQ (불일치 목록 참조)
EXTRA_DQ = {"S3": {("Q09", "RET-001")}}  # S3: AsOf 12-12 > RET-001 DueDate 12-10, 검사 대기


class Golden(Base):
    def test_b_line_and_dq_all_states(self):
        for name, (cur, ont, st, resid, dqs) in GOLD.items():
            with self.subTest(state=name):
                out = self.state(name)
                self.assertEqual(self.code, 0)
                b = row(out, "LineStatus", DemandID="D-02")
                self.assertEqual((b["FillCurrent"], b["FillOnTime"], b["LineStatus"]), (cur, ont, st))
                self.assertEqual(row(out, "ResidualSupply", SupplyType="Inbound", SupplyID="IB-001")["ResidualQty"],
                                 resid)
                self.assertEqual(dq(out), dqs | EXTRA_DQ.get(name, set()))

    def test_s0_details(self):
        out = self.state("S0")
        a = row(out, "LineStatus", DemandID="D-01")
        self.assertEqual((a["FillCurrent"], a["FillOnTime"], a["LineStatus"]), ("1.0000", "1.0000", "정상"))
        oc = {r["OptionID"]: r for r in out["OptionCompare"]}
        self.assertEqual({k: v["TotalCost"] for k, v in oc.items()}, {"OPT-T": "35.00", "OPT-E": "120.00",
                                                                       "OPT-R": "140.00"})
        self.assertEqual(oc["OPT-R"]["DelayDays"], "3")
        be = {(r["OptionLow"], r["OptionHigh"]): r for r in out["Breakeven"]}
        self.assertEqual(be[("OPT-R", "OPT-E")]["PerDay"], "13.33")
        self.assertEqual(be[("OPT-T", "OPT-E")]["PerDay"], "")  # 지연 모두 0, 교차 없음
        self.assertEqual(be[("OPT-T", "OPT-E")]["Note"], "교차 없음, 우세안 = OPT-T")
        alloc = {(r["DemandID"], r["Stage"], r["SupplyID"]): r for r in out["Allocation"]}
        self.assertEqual({k: v["AllocQty"] for k, v in alloc.items()},
                         {("D-01", "1", "PART-001"): "10", ("D-02", "1", "PART-001"): "5",
                          ("D-02", "3", "IB-001"): "5", ("D-03", "1", "PART-002"): "4",
                          ("D-04", "1", "PART-003"): "5"})
        self.assertEqual(alloc[("D-02", "3", "IB-001")]["OnTime"], "N")
        self.assertEqual(alloc[("D-02", "3", "IB-001")]["SupplyType"], "Inbound")
        self.assertEqual(alloc[("D-02", "1", "PART-001")]["SupplyEta"], "")
        ev = {r["EventID"]: r for r in out["EventStatus"]}
        self.assertEqual(
            {k: (v["ReadinessCurrent"], v["ReadinessOnTime"], v["EventStatus"]) for k, v in ev.items()},
            {"EV-A": ("1.0000", "1.0000", "정상"), "EV-B": ("0.5000", "0.5000", "위험"),
             "EV-C": ("0.6667", "0.6667", "위험"), "EV-D": ("1.0000", "1.0000", "정상")})
        kpi = {(r["Metric"], r["Scope"]): r["Value"] for r in out["Kpi"]}
        self.assertEqual(kpi[("KpiFillCurrent", "ALL")], "0.7742")
        self.assertEqual(kpi[("KpiFillCurrent", "PART:PART-001")], "0.7500")
        self.assertEqual(kpi[("KpiInventoryAccuracy", "ALL")], "0.6667")

    def test_s2_breakeven_and_margin(self):
        out = self.state("S2")
        oc = row(out, "OptionCompare", OptionID="OPT-T")
        self.assertEqual((oc["DelayDays"], oc["MarginDays"], oc["Badge"]), ("1", "-1", "지연"))
        self.assertEqual(row(out, "Breakeven", OptionLow="OPT-T", OptionHigh="OPT-E")["PerDay"], "85.00")

    def test_s3_available_20(self):
        out = self.state("S3")
        self.assertEqual(row(out, "ResidualSupply", SupplyType="Stock", SupplyID="PART-001")["TotalQty"], "20")

    def test_s4_effective_need_and_delay(self):
        out = self.state("S4")
        self.assertEqual(row(out, "LineStatus", DemandID="D-02")["EffectiveNeedDate"], "2026-12-14")
        self.assertEqual(row(out, "OptionCompare", OptionID="OPT-R")["DelayDays"], "3")

    def test_s5_margin_zero(self):
        out = self.state("S5")
        self.assertEqual(row(out, "OptionCompare", OptionID="OPT-E")["Badge"], "여유 부족")

    def test_s6_missing_eta(self):
        out = self.state("S6")
        b = row(out, "LineStatus", DemandID="D-02")
        self.assertEqual((b["OnTimeQty"], b["MissingEtaQty"]), ("5", "5"))
        a = row(out, "Allocation", DemandID="D-02", Stage="2")
        self.assertEqual((a["OnTime"], a["SupplyEta"], a["SupplyType"], a["SupplyID"]), ("Unknown", "", "Option",
                                                                                          "OPT-T"))

    def test_s7_return(self):
        a, b = self.state("S7a"), self.state("S7b")
        self.assertEqual(row(a, "LineStatus", DemandID="D-03")["FillCurrent"], "0.6667")
        self.assertEqual(row(a, "ResidualSupply", SupplyType="Stock", SupplyID="PART-002")["TotalQty"], "4")
        self.assertEqual(row(b, "LineStatus", DemandID="D-03")["FillCurrent"], "1.0000")
        self.assertEqual(row(b, "ResidualSupply", SupplyType="Stock", SupplyID="PART-002")["TotalQty"], "6")
        self.assertEqual(row(b, "EventStatus", EventID="EV-C")["EventStatus"], "정상")
        self.assertEqual(row(a, "EventStatus", EventID="EV-C")["EventStatus"], "위험")

    def test_s8_transfer_excluded(self):
        out = self.state("S8")
        self.assertFalse([r for r in out["Allocation"] if r["Stage"] == "2"])
        # 계약서 7장: Q04로 제외된 안은 ResidualSupply 행을 만들지 않고, 6.4: DataIncomplete도 바꾸지 않는다
        self.assertFalse([r for r in out["ResidualSupply"] if r["SupplyType"] == "Option"])
        self.assertEqual(row(out, "LineStatus", DemandID="D-02")["DataIncomplete"], "N")
        self.assertEqual(row(out, "LineStatus", DemandID="D-01")["DataIncomplete"], "N")

    def test_s1_residual_option_and_stage2(self):
        out = self.state("S1")
        self.assertEqual(row(out, "ResidualSupply", SupplyType="Option", SupplyID="OPT-T")["ResidualQty"], "0")
        self.assertEqual(row(out, "Allocation", DemandID="D-02", Stage="2")["OnTime"], "Y")


class Edge(Base):
    def test_missing_required_column_exit2(self):
        t = golden()
        inp = os.path.join(self.tmp, "in")
        write_inputs(t, inp)
        p = os.path.join(inp, "Demand.csv")
        with open(p, encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f))
        i = rows[0].index("NeedDate")
        with open(p, "w", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows([r[:i] + r[i + 1:] for r in rows])
        self.assertEqual(spec_calc.main([inp, os.path.join(self.tmp, "o")]), 2)

    def test_missing_file_exit2(self):
        t = golden()
        inp = os.path.join(self.tmp, "in")
        write_inputs(t, inp)
        os.remove(os.path.join(inp, "Inbound.csv"))
        self.assertEqual(spec_calc.main([inp, os.path.join(self.tmp, "o")]), 2)

    def test_duplicate_pk_quarantined(self):
        t = golden()
        t["Demand"].append(dict(find(t, "Demand", DemandID="D-01")))
        out = self.run_tables(t)
        self.assertEqual(self.code, 0)
        self.assertIn(("Q08", "D-01"), dq(out))
        self.assertEqual(len([r for r in out["DQ_Issues"] if r["RowKey"] == "D-01"]), 1)
        self.assertFalse([r for r in out["LineStatus"] if r["DemandID"] == "D-01"])
        self.assertEqual(row(out, "EventStatus", EventID="EV-A")["ReadinessCurrent"], "")  # 분모 0 = 빈 값
        self.assertEqual(row(out, "EventStatus", EventID="EV-A")["EventStatus"], "")

    def test_same_event_part_two_lines_all_q08(self):
        t = golden()
        t["Demand"].append(R("Demand", DemandID="D-09", EventID="EV-A", PartID="PART-001", Qty="3",
                             NeedDate="2026-12-09", IsRequired="Y"))
        out = self.run_tables(t)
        self.assertTrue({("Q08", "D-01"), ("Q08", "D-09")} <= dq(out))
        self.assertEqual({r["DemandID"] for r in out["LineStatus"]}, {"D-02", "D-03", "D-04"})
        self.assertEqual(row(out, "LineStatus", DemandID="D-02")["DataIncomplete"], "Y")  # 같은 자재 PART-001

    def test_eta_equals_need_is_on_time(self):
        t = golden()
        find(t, "Inbound", InboundID="IB-001")["ETA"] = "2026-12-11"
        out = self.run_tables(t)
        self.assertEqual(row(out, "Allocation", DemandID="D-02", Stage="3")["OnTime"], "Y")
        self.assertEqual(row(out, "LineStatus", DemandID="D-02")["FillOnTime"], "1.0000")

    def test_two_blank_eta_lots_order_and_missing_qty(self):
        t = golden()
        find(t, "Inventory", PartID="PART-001", CenterID="CEN-P")["OnHandQty"] = "0"
        t["Inbound"] = [R("Inbound", InboundID=i, PartID="PART-001", CenterID="CEN-P", OpenQty=q, ETA=e,
                          Status="Open") for i, q, e in [("IB-009", "4", ""), ("IB-001", "3", ""),
                                                         ("IB-005", "5", "2026-12-14")]]
        out = self.run_tables(t)
        d1 = {r["SupplyID"]: r for r in out["Allocation"] if r["DemandID"] == "D-01"}
        self.assertEqual({k: (v["AllocQty"], v["OnTime"]) for k, v in d1.items()},
                         {"IB-005": ("5", "N"), "IB-001": ("3", "Unknown"), "IB-009": ("2", "Unknown")})
        l1 = row(out, "LineStatus", DemandID="D-01")
        self.assertEqual((l1["OnTimeQty"], l1["MissingEtaQty"], l1["LineStatus"]), ("0", "5", "위험"))
        # D-02(다음 줄)가 IB-009 남은 2를 가져가므로 잔여 0
        self.assertEqual(row(out, "Allocation", DemandID="D-02", Stage="3")["AllocQty"], "2")
        self.assertEqual(row(out, "ResidualSupply", SupplyType="Inbound", SupplyID="IB-009")["ResidualQty"], "0")
        self.assertTrue({("Q01", "IB-001"), ("Q01", "IB-009")} <= dq(out))
        self.assertNotIn(("Q01", "IB-005"), dq(out))

    def test_derived_eta_no_q01(self):
        t = golden()
        find(t, "Inbound", InboundID="IB-001").update(ETA="", ShipDate="2026-12-08", TransitDays="2",
                                                      CustomsDays="1")
        out = self.run_tables(t)
        self.assertEqual(row(out, "Allocation", DemandID="D-02", Stage="3")["SupplyEta"], "2026-12-11")
        self.assertNotIn(("Q01", "IB-001"), dq(out))

    def test_over_fill_q05(self):
        t = golden()
        opt(t, "OPT-E", Status="Selected", Qty="6")
        out = self.run_tables(t)
        self.assertEqual(row(out, "Allocation", DemandID="D-02", Stage="2")["AllocQty"], "5")
        self.assertEqual(row(out, "ResidualSupply", SupplyType="Option", SupplyID="OPT-E")["ResidualQty"], "1")
        self.assertIn(("Q05", "OPT-E"), dq(out))

    def test_single_lot_partial_depletion_shared(self):
        t = golden()
        find(t, "Inventory", PartID="PART-001", CenterID="CEN-P")["OnHandQty"] = "0"
        find(t, "Demand", DemandID="D-01")["Qty"] = "5"
        find(t, "Inbound", InboundID="IB-001")["OpenQty"] = "8"
        out = self.run_tables(t)
        self.assertEqual(row(out, "Allocation", DemandID="D-01", Stage="3")["AllocQty"], "5")
        self.assertEqual(row(out, "Allocation", DemandID="D-02", Stage="3")["AllocQty"], "3")
        r = row(out, "ResidualSupply", SupplyType="Inbound", SupplyID="IB-001")
        self.assertEqual((r["TotalQty"], r["AllocatedQty"], r["ResidualQty"]), ("8", "8", "0"))
        self.assertEqual(self.code, 0)

    def test_tie_sort_by_event_then_demand(self):
        t = golden()
        t["Inventory"].append(R("Inventory", PartID="PART-009", CenterID="CEN-P", OnHandQty="5",
                                ReserveQty="0", SnapshotDate="2026-12-07"))
        for d, e in [("D-20", "EV-B"), ("D-21", "EV-A")]:  # 필요일·Priority 같음 -> EV-A 먼저
            t["Demand"].append(R("Demand", DemandID=d, EventID=e, PartID="PART-009", Qty="5",
                                 NeedDate="2026-12-11", IsRequired="Y"))
        out = self.run_tables(t)
        self.assertEqual(row(out, "LineStatus", DemandID="D-21")["CurrentQty"], "5")
        self.assertEqual(row(out, "LineStatus", DemandID="D-20")["CurrentQty"], "0")

    def test_priority_desc_and_null_last(self):
        t = golden()
        t["Inventory"].append(R("Inventory", PartID="PART-009", CenterID="CEN-P", OnHandQty="5",
                                ReserveQty="0", SnapshotDate="2026-12-07"))
        for d, e in [("D-20", "EV-A"), ("D-21", "EV-C")]:
            t["Demand"].append(R("Demand", DemandID=d, EventID=e, PartID="PART-009", Qty="5",
                                 NeedDate="2026-12-11", IsRequired="Y"))
        find(t, "Events", EventID="EV-A")["Priority"] = ""  # null = 최후
        out = self.run_tables(t)
        self.assertEqual(row(out, "LineStatus", DemandID="D-21")["CurrentQty"], "5")
        t2 = golden()
        t2["Inventory"].append(t["Inventory"][-1])
        t2["Demand"] += t["Demand"][-2:]
        setting(t2, "PriorityOrder", "Desc")
        out2 = self.run_tables(t2, "desc")  # Desc: 큰 값 먼저 -> EV-C(2) > EV-A(1)
        self.assertEqual(row(out2, "LineStatus", DemandID="D-21")["CurrentQty"], "5")

    def test_whitespace_and_lowercase_ids(self):
        t = golden()
        find(t, "Demand", DemandID="D-01").update(EventID=" ev-a ", PartID="part-001 ")
        find(t, "Events", EventID="EV-A")["Status"] = " confirmed"
        out = self.run_tables(t)
        self.assertEqual(row(out, "LineStatus", DemandID="D-01")["EventID"], "EV-A")
        self.assertEqual(row(out, "LineStatus", DemandID="D-01")["FillCurrent"], "1.0000")
        self.assertFalse([r for r in out["DQ_Issues"] if r["RuleID"] == "Q08"])

    def test_negative_onhand_is_zero(self):
        t = golden()
        find(t, "Inventory", PartID="PART-003")["OnHandQty"] = "-3"
        out = self.run_tables(t)
        self.assertEqual(row(out, "ResidualSupply", SupplyType="Stock", SupplyID="PART-003")["TotalQty"], "0")
        self.assertEqual(row(out, "LineStatus", DemandID="D-04")["CurrentQty"], "0")

    def test_latest_snapshot_and_missing_primary_row(self):
        t = golden()
        t["Inventory"].append(R("Inventory", PartID="PART-003", CenterID="CEN-P", OnHandQty="9", ReserveQty="0",
                                SnapshotDate="2026-12-05"))  # 오래된 스냅샷은 무시
        t["Inventory"] = [r for r in t["Inventory"] if not (r["PartID"] == "PART-002")]
        out = self.run_tables(t)
        self.assertEqual(row(out, "ResidualSupply", SupplyType="Stock", SupplyID="PART-003")["TotalQty"], "20")
        self.assertEqual(row(out, "ResidualSupply", SupplyType="Stock", SupplyID="PART-002")["TotalQty"], "0")
        self.assertEqual(row(out, "LineStatus", DemandID="D-03")["FillCurrent"], "0.0000")

    def test_zero_division_no_lines_kpi_blank(self):
        t = golden()
        t["Demand"] = []
        out = self.run_tables(t)
        self.assertEqual(self.code, 0)
        self.assertEqual(row(out, "Kpi", Metric="KpiFillCurrent", Scope="ALL")["Value"], "")
        self.assertTrue(all(r["ReadinessCurrent"] == "" for r in out["EventStatus"]))

    def test_nonrequired_line_shortfall(self):
        t = golden()
        find(t, "Demand", DemandID="D-04").update(IsRequired="N", Qty="25")
        out = self.run_tables(t)
        self.assertEqual(row(out, "LineStatus", DemandID="D-04")["LineStatus"], "비필수 부족")
        self.assertEqual(row(out, "EventStatus", EventID="EV-D")["ReadinessCurrent"], "")
        self.assertEqual(row(out, "EventStatus", EventID="EV-D")["EventStatus"], "비필수 부족")

    def test_breakeven_tie_total_cost_prefers_lower_option_id(self):
        t = golden()
        opt(t, "OPT-T", AddCost="120", ETA="2026-12-11")  # T와 E: 비용 120, 지연 0 동일
        out = self.run_tables(t)
        be = row(out, "Breakeven", OptionLow="OPT-E", OptionHigh="OPT-T")
        self.assertEqual((be["PerDay"], be["Note"]), ("", "교차 없음, 우세안 = OPT-E"))

    def test_reschedule_affects_only_its_line(self):
        out = self.state("S4")
        self.assertEqual(row(out, "LineStatus", DemandID="D-01")["EffectiveNeedDate"], "2026-12-09")

    def test_q06_two_active_uses_first_option_id(self):
        t = golden()
        opt(t, "OPT-T", Status="Selected")
        opt(t, "OPT-E", Status="Selected")
        out = self.run_tables(t)
        self.assertTrue({("Q06", "OPT-T"), ("Q06", "OPT-E")} <= dq(out))
        self.assertEqual(row(out, "Allocation", DemandID="D-02", Stage="2")["SupplyID"], "OPT-E")  # E < T 순서
        self.assertEqual(row(out, "ResidualSupply", SupplyType="Option", SupplyID="OPT-T")["ResidualQty"], "5")

    def test_q07_q09_q10_and_future_receipt(self):
        t = golden()
        setting(t, "AsOfDate", "2026-12-15")
        find(t, "Inbound", InboundID="IB-001")["ETA"] = "2026-12-14"  # Open, ETA < AsOf
        opt(t, "OPT-T", Status="Received", ReceivedDate="2026-12-20")  # 미래 입고
        out = self.run_tables(t)
        d = dq(out)
        self.assertTrue({("Q10", "IB-001"), ("Q09", "RET-001"), ("Q07", "OPT-T")} <= d)
        self.assertEqual(row(out, "ResidualSupply", SupplyType="Stock", SupplyID="PART-001")["TotalQty"], "15")

    def test_unparsable_date_quarantines_row(self):
        t = golden()
        find(t, "Inbound", InboundID="IB-001")["ETA"] = "12/14/2026"
        out = self.run_tables(t)
        self.assertIn(("Q08", "IB-001"), dq(out))
        self.assertFalse([r for r in out["ResidualSupply"] if r["SupplyID"] == "IB-001"])
        self.assertEqual(row(out, "LineStatus", DemandID="D-02")["DataIncomplete"], "Y")

    def test_unknown_event_and_nonpositive_qty_q08(self):
        t = golden()
        find(t, "Demand", DemandID="D-03")["EventID"] = "EV-Z"
        find(t, "Demand", DemandID="D-04")["Qty"] = "0"
        out = self.run_tables(t)
        self.assertTrue({("Q08", "D-03"), ("Q08", "D-04")} <= dq(out))

    def test_done_event_excluded(self):
        t = golden()
        find(t, "Events", EventID="EV-A")["Status"] = "Done"
        out = self.run_tables(t)
        self.assertNotIn("D-01", {r["DemandID"] for r in out["LineStatus"]})
        self.assertNotIn("EV-A", {r["EventID"] for r in out["EventStatus"]})
        self.assertEqual(row(out, "LineStatus", DemandID="D-02")["CurrentQty"], "10")

    def test_value_map_and_column_map(self):
        t = golden()
        for r in t["Demand"]:
            r["IsRequired"] = {"Y": "예", "N": "아니오"}[r["IsRequired"]]
        t["ValueMap"].append(R("ValueMap", TableName="Demand", Column="IsRequired", SourceValue="예",
                               StandardValue="Y"))
        t["ValueMap"].append(R("ValueMap", TableName="Demand", Column="IsRequired", SourceValue="아니오",
                               StandardValue="N"))
        inp = os.path.join(self.tmp, "cm")
        write_inputs(t, inp)
        p = os.path.join(inp, "Demand.csv")
        txt = slurp(p, "r", encoding="utf-8").replace("Qty,", "수량,", 1)
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(txt)
        with open(os.path.join(inp, "ColumnMap.csv"), "w", encoding="utf-8", newline="") as f:
            f.write("TableName,StandardColumn,SourceColumn\nDemand,Qty,수량\n")
        outp = os.path.join(self.tmp, "cm_out")
        self.assertEqual(spec_calc.main([inp, outp]), 0)
        out = read_out(outp)
        self.assertEqual(row(out, "LineStatus", DemandID="D-02")["FillCurrent"], "0.5000")
        self.assertFalse([r for r in out["DQ_Issues"] if r["RuleID"] == "Q08"])
        # 매핑에 없는 값은 Q08
        t["Demand"][0]["IsRequired"] = "모름"
        out = self.run_tables(t, "um")
        self.assertIn(("Q08", "D-01"), dq(out))


class Contract(Base):
    def test_output_format(self):
        t = golden()
        s1(t)
        inp, outp = os.path.join(self.tmp, "i"), os.path.join(self.tmp, "o")
        write_inputs(t, inp)
        spec_calc.main([inp, outp])
        for name, cols in OUT_COLS.items():
            raw = slurp(os.path.join(outp, name + ".csv"))
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), name)
            self.assertNotIn(b"\r", raw, name)
            self.assertEqual(raw.decode("utf-8").split("\n")[0], ",".join(cols), name)

    def test_deterministic_bytes(self):
        t = golden()
        s2(t)
        inp = os.path.join(self.tmp, "i")
        write_inputs(t, inp)
        digests = []
        for n in ("a", "b"):
            outp = os.path.join(self.tmp, n)
            spec_calc.main([inp, outp])
            digests.append({f: hashlib.sha256(slurp(os.path.join(outp, f))).hexdigest()
                            for f in sorted(os.listdir(outp))})
        self.assertEqual(digests[0], digests[1])
        self.assertEqual(len(digests[0]), 8)

    def test_cli_isolated_mode(self):
        t = golden()
        inp, outp = os.path.join(self.tmp, "한글 공백 in"), os.path.join(self.tmp, "한글 공백 out")
        write_inputs(t, inp)
        p = subprocess.run([sys.executable, "-I", os.path.join(HERE, "spec_calc.py"), inp, outp],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(row(read_out(outp), "LineStatus", DemandID="D-02")["LineStatus"], "위험")
        bad = subprocess.run([sys.executable, "-I", os.path.join(HERE, "spec_calc.py"), inp + "x", outp],
                             capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(bad.returncode, 2)


class Invariants(Base):
    def good(self):
        return self.state("S1")

    def test_clean_golden_has_no_violations(self):
        for name in STATES:
            self.assertEqual(spec_calc.check_invariants(self.state(name)), [], name)

    def _viol(self, mutate):
        out = self.good()
        mutate(out)
        return spec_calc.check_invariants(out)

    def test_each_invariant_detects_violation(self):
        def lot_over(o): row(o, "ResidualSupply", SupplyType="Inbound", SupplyID="IB-001").update(AllocatedQty="9")

        def line_order(o): row(o, "LineStatus", DemandID="D-02").update(CurrentQty="7", OnTimeQty="6")

        def conservation(o): row(o, "ResidualSupply", SupplyType="Stock", SupplyID="PART-001").update(ResidualQty="3")

        def stage1(o): row(o, "Allocation", DemandID="D-02", Stage="1").update(AllocQty="4")

        def alloc_zero(o): row(o, "Allocation", DemandID="D-02", Stage="1").update(AllocQty="0")

        def alloc_dup(o): o["Allocation"].append(dict(o["Allocation"][0]))

        def dq_dup(o): o["DQ_Issues"].append(dict(o["DQ_Issues"][0]))

        def ev_worst(o): row(o, "EventStatus", EventID="EV-B").update(EventStatus="위험")

        for f in (lot_over, line_order, conservation, stage1, alloc_zero, alloc_dup, dq_dup, ev_worst):
            with self.subTest(f.__name__):
                self.assertTrue(self._viol(f), f.__name__)

    def test_main_returns_1_on_violation(self):
        orig = spec_calc.compute

        def bad(*a, **k):
            res = orig(*a, **k)
            for r in res["ResidualSupply"]:
                if r["SupplyID"] == "IB-001":
                    r["AllocatedQty"] = "99"
            return res

        spec_calc.compute = bad
        try:
            self.run_tables(golden())
        finally:
            spec_calc.compute = orig
        self.assertEqual(self.code, 1)


if __name__ == "__main__":
    unittest.main()
