"""spec_calc 시험. 입력은 계약서 9.1을 이 파일에서 직접 만든다(#4 산출물에 의존하지 않음).
실행: python -I verify/test_spec_calc.py   (-m unittest는 -I가 현재 폴더를 import 경로에서 빼서 안 된다)
기대값은 계약서(9.2 표, 5~8장 문구)에서 옮기거나 유도한 것이다. 구현 결과를 보고 맞춘 값이 아니다.
계약서에 없는 값은 해당 시험 주석에 "손 유도"라고 밝힌다."""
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
                  "FillCurrent FillOnTime LineStatus DataIncomplete ShortQty DaysToNeed SpareOtherCenters NextAction",
    "EventStatus": "EventID ReadinessCurrent ReadinessOnTime EventStatus",
    "ResidualSupply": "SupplyType SupplyID PartID TotalQty AllocatedQty ResidualQty",
    "OptionCompare": "OptionID EventID PartID OptionType CoversShortfall DelayDays MarginDays AddCost "
                     "TotalCost Badge ShipBy LowestCost",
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


def RES(p1="15", p2="4", ib="0", opts=()):
    """9.2에서 유도한 ResidualSupply 전체 행: (SupplyType, SupplyID) -> (PartID, Total, Allocated, Residual).
    PART-001·002는 수요 줄이 전부 소진(Total = Allocated), PART-003은 D-04의 5만 쓰므로 잔여 15.
    IB-001은 5개 중 ib만큼 B에 배정. opts는 2단계에 투입된 활성 안(5개 전량 배정)."""
    r = {("Stock", "PART-001"): ("PART-001", p1, p1, "0"), ("Stock", "PART-002"): ("PART-002", p2, p2, "0"),
         ("Stock", "PART-003"): ("PART-003", "20", "5", "15"),
         ("Inbound", "IB-001"): ("PART-001", "5", ib, str(5 - int(ib)))}
    r.update({("Option", o): ("PART-001", "5", "5", "0") for o in opts})
    return r


C_RISK, C_OK = ("0.6667", "0.6667", "위험"), ("1.0000", "1.0000", "정상")
Q02 = ("Q02", "CC-2")
# 계약서 9.2: 상태별 B 줄(현재, 전망, 상태), C 줄, DQ, ResidualSupply. A·D는 모든 상태에서 100%/100% 정상.
GOLD = {
    "S0": dict(b=("0.5000", "0.5000", "위험"), c=C_RISK, dq={Q02}, res=RES(ib="5")),
    "S1": dict(b=("0.5000", "1.0000", "정상"), c=C_RISK, dq={Q02}, res=RES(opts=["OPT-T"])),
    "S2": dict(b=("0.5000", "0.5000", "위험"), c=C_RISK, dq={Q02}, res=RES(opts=["OPT-T"])),
    "S3": dict(b=("1.0000", "1.0000", "정상"), c=C_RISK, dq={Q02, ("I01", "OPT-T"), ("Q09", "RET-001")},
               res=RES(p1="20")),
    "S4": dict(b=("0.5000", "1.0000", "정상"), c=C_RISK, dq={Q02}, res=RES(ib="5")),
    "S5": dict(b=("0.5000", "1.0000", "정상"), c=C_RISK, dq={Q02}, res=RES(opts=["OPT-E"])),
    "S6": dict(b=("0.5000", "0.5000", "확인 필요"), c=C_RISK, dq={Q02, ("Q01", "OPT-T")}, res=RES(opts=["OPT-T"])),
    "S7a": dict(b=("0.5000", "0.5000", "위험"), c=C_RISK, dq={Q02}, res=RES(ib="5")),
    "S7b": dict(b=("0.5000", "0.5000", "위험"), c=C_OK, dq={Q02}, res=RES(p2="6", ib="5")),
    "S8": dict(b=("0.5000", "0.5000", "위험"), c=C_RISK, dq={Q02, ("Q04", "OPT-T")}, res=RES(ib="5")),
}


class Golden(Base):
    def test_all_states_full_tables(self):
        ok = ("1.0000", "1.0000", "정상")
        for name, g in GOLD.items():
            with self.subTest(state=name):
                out = self.state(name)
                self.assertEqual(self.code, 0)
                self.assertEqual(  # 줄 A=D-01, B=D-02, C=D-03, D=D-04 (9.2 머리 표). DataIncomplete는 골든에 Q08이 없어 전부 N
                    {r["DemandID"]: (r["FillCurrent"], r["FillOnTime"], r["LineStatus"], r["DataIncomplete"])
                     for r in out["LineStatus"]},
                    {"D-01": ok + ("N",), "D-02": g["b"] + ("N",), "D-03": g["c"] + ("N",), "D-04": ok + ("N",)})
                self.assertEqual(  # EV-B는 필수 줄이 D-02 하나뿐이라 줄 값과 같다
                    {r["EventID"]: (r["ReadinessCurrent"], r["ReadinessOnTime"], r["EventStatus"])
                     for r in out["EventStatus"]},
                    {"EV-A": ok, "EV-B": g["b"], "EV-C": g["c"], "EV-D": ok})
                self.assertEqual({(r["SupplyType"], r["SupplyID"]): (r["PartID"], r["TotalQty"], r["AllocatedQty"],
                                                                     r["ResidualQty"])
                                  for r in out["ResidualSupply"]}, g["res"])
                self.assertEqual(dq(out), g["dq"])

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
        # 계약서 7장: Scope는 자재 ID 그대로(PART-001)와 ALL
        self.assertEqual({s for m, s in kpi if m == "KpiFillCurrent"}, {"ALL", "PART-001", "PART-002", "PART-003"})
        # ALL = 24/31 = 0.7742는 계약서에 없고 3장 정의(ΣCurrentQty ÷ ΣQty)에서 손으로 유도한 값이다
        # (24 = 10+5+4+5, 31 = 10+10+6+5). PART-001 15/20 = 0.7500은 9.2 S0에 있다.
        self.assertEqual(kpi[("KpiFillCurrent", "ALL")], "0.7742")
        self.assertEqual(kpi[("KpiFillCurrent", "PART-001")], "0.7500")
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
        # C4(이슈 #12): 줄이 모두 격리돼 줄이 없는 이벤트의 상태는 빈 값이 아니라 "자료 없음"(계약서 6.4)
        self.assertEqual(row(out, "EventStatus", EventID="EV-A")["EventStatus"], "자료 없음")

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
        # 결정 A2: 밀린 둘째 안(OPT-T)은 ResidualSupply 행이 없고, 쓰이는 첫 안(OPT-E)만 있다
        ids = [r["SupplyID"] for r in out["ResidualSupply"] if r["SupplyType"] == "Option"]
        self.assertNotIn("OPT-T", ids)
        self.assertIn("OPT-E", ids)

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


def inv(t, p, c, on, res="0", snap="2026-12-07"):
    t["Inventory"].append(R("Inventory", PartID=p, CenterID=c, OnHandQty=on, ReserveQty=res, SnapshotDate=snap))


def ibound(t, i, p="PART-001", c="CEN-P", **kw):
    t["Inbound"].append(R("Inbound", InboundID=i, PartID=p, CenterID=c, **kw))


def new_opt(t, oid, typ, **kw):
    d = dict(EventID="EV-B", PartID="PART-001", Status="Proposed", AddCost="10")
    d.update(kw)
    t["ResponseOptions"].append(R("ResponseOptions", OptionID=oid, OptionType=typ, **d))


def total(out, part="PART-001"):
    return row(out, "ResidualSupply", SupplyType="Stock", SupplyID=part)["TotalQty"]


def rules(out, rule):
    return {r["RowKey"] for r in out["DQ_Issues"] if r["RuleID"] == rule}


class Rules(Base):
    """변이 시험에서 살아남은 규칙의 경계. 각 시험은 해당 규칙만 깨는 최소 입력을 쓴다."""

    # ---- 6.2 가용 재고
    def test_receipt_window_snapshot_to_asof(self):  # SnapshotDate < 입고일 <= AsOfDate
        for date, want, q07 in [("2026-12-07", "15", True), ("2026-12-06", "15", True),
                                ("2026-12-08", "19", False), ("2026-12-09", "15", True)]:
            with self.subTest(received=date):
                t = golden()
                setting(t, "AsOfDate", "2026-12-08")  # 스냅샷은 12-07
                ibound(t, "IB-R", OpenQty="0", ReceivedQty="4", Status="Received", ReceivedDate=date)
                out = self.run_tables(t)
                self.assertEqual(total(out), want)
                self.assertEqual(("Q07", "IB-R") in dq(out), q07)

    def test_primary_reserve_not_subtracted(self):
        t = golden()
        find(t, "Inventory", PartID="PART-001", CenterID="CEN-P")["ReserveQty"] = "3"  # OnHand 15
        out = self.run_tables(t)
        self.assertEqual(total(out), "15")
        self.assertEqual(row(out, "LineStatus", DemandID="D-02")["CurrentQty"], "5")

    def test_non_primary_receipts_and_failed_returns_not_added(self):
        t = golden()
        setting(t, "AsOfDate", "2026-12-08")
        ibound(t, "IB-X", c="CEN-S", OpenQty="0", ReceivedQty="4", Status="Received", ReceivedDate="2026-12-08")
        for rid, c, st in [("RET-F", "CEN-P", "Failed"), ("RET-S", "CEN-S", "Passed")]:
            t["Returns"].append(R("Returns", ReturnID=rid, PartID="PART-002", CenterID=c, Qty="2",
                                  InspectionStatus=st, PassedDate="2026-12-08"))
        out = self.run_tables(t)
        self.assertEqual((total(out), total(out, "PART-002")), ("15", "4"))

    def test_non_primary_open_lot_excluded_from_allocation(self):
        t = golden()
        ibound(t, "IB-S", c="CEN-S", OpenQty="5", ETA="2026-12-08", Status="Open")  # IB-001보다 이른 ETA
        out = self.run_tables(t)
        self.assertEqual(row(out, "Allocation", DemandID="D-02", Stage="3")["SupplyID"], "IB-001")
        self.assertFalse([r for r in out["ResidualSupply"] if r["SupplyID"] == "IB-S"])

    def test_newest_snapshot_wins_and_sets_window(self):
        t = golden()
        setting(t, "AsOfDate", "2026-12-08")
        inv(t, "PART-001", "CEN-P", "9", snap="2026-12-05")
        inv(t, "PART-001", "CEN-P", "11", snap="2026-12-08")
        ibound(t, "IB-R", OpenQty="0", ReceivedQty="4", Status="Received", ReceivedDate="2026-12-08")
        out = self.run_tables(t)
        self.assertEqual(total(out), "11")  # 최신 스냅샷 11, 그 당일 입고는 더하지 않음
        self.assertIn(("Q07", "IB-R"), dq(out))

    # ---- 8장 Q10·Q09, I01 경계
    def test_q10_eta_boundary(self):
        for eta, want in [("2026-12-07", False), ("2026-12-06", True)]:  # AsOfDate 12-07
            with self.subTest(eta=eta):
                t = golden()
                find(t, "Inbound", InboundID="IB-001")["ETA"] = eta
                self.assertEqual(("Q10", "IB-001") in dq(self.run_tables(t)), want)
                t = golden()
                opt(t, "OPT-T", Status="Selected", ETA=eta)
                self.assertEqual(("Q10", "OPT-T") in dq(self.run_tables(t, "o")), want)
        t = golden()
        opt(t, "OPT-T", ETA="2026-12-06")  # Proposed는 대상 아님
        self.assertNotIn(("Q10", "OPT-T"), dq(self.run_tables(t)))

    def test_q09_due_date_boundary(self):
        for due, want in [("2026-12-07", False), ("2026-12-06", True)]:
            with self.subTest(due=due):
                t = golden()
                find(t, "Returns", ReturnID="RET-001")["DueDate"] = due
                self.assertEqual(("Q09", "RET-001") in dq(self.run_tables(t)), want)

    def test_i01_received_date_boundary(self):  # 유효 필요일(D-02) 12-11
        for day, want in [("2026-12-11", False), ("2026-12-12", True)]:
            with self.subTest(received=day):
                t = golden()
                setting(t, "AsOfDate", day)
                opt(t, "OPT-T", Status="Received", ETA=day, ReceivedDate=day)
                self.assertEqual(("I01", "OPT-T") in dq(self.run_tables(t)), want)

    def test_proposed_option_missing_eta_q01(self):
        t = golden()
        opt(t, "OPT-T", ETA="", ShipDate="")  # Proposed, 파생 불가
        d = dq(self.run_tables(t))
        self.assertIn(("Q01", "OPT-T"), d)
        self.assertNotIn(("Q01", "OPT-R"), d)  # Reschedule 제외

    # ---- 8장 Q04
    def test_q04_selected_transfers_sum_exceeds_available(self):
        for t2_status, want in [("Selected", {"OPT-T", "OPT-T2"}), ("Proposed", set())]:
            with self.subTest(second=t2_status):
                t = golden()  # CEN-S 가능량 7-2 = 5. 3+3=6이 합계 초과, 각각은 5 이하
                opt(t, "OPT-T", Status="Selected", Qty="3")
                new_opt(t, "OPT-T2", "Transfer", EventID="EV-A", SourceCenterID="CEN-S", Qty="3",
                        ETA="2026-12-10", Status=t2_status)
                self.assertEqual(rules(self.run_tables(t), "Q04"), want)

    def test_q04_other_source_or_part_not_counted(self):
        t = golden()
        inv(t, "PART-001", "CEN-X", "10")
        inv(t, "PART-002", "CEN-S", "10")
        opt(t, "OPT-T", Status="Selected")  # 5 = 가능량 5
        new_opt(t, "OPT-X", "Transfer", EventID="EV-A", SourceCenterID="CEN-X", Qty="3", ETA="2026-12-10",
                Status="Selected")
        new_opt(t, "OPT-P", "Transfer", EventID="EV-C", PartID="PART-002", SourceCenterID="CEN-S", Qty="3",
                ETA="2026-12-10", Status="Selected")
        self.assertEqual(rules(self.run_tables(t), "Q04"), set())

    def test_q04_received_transfer_counts_in_sum(self):
        t = golden()
        setting(t, "AsOfDate", "2026-12-08")
        opt(t, "OPT-T", Status="Received", Qty="3", ETA="2026-12-08", ReceivedDate="2026-12-08")
        new_opt(t, "OPT-T2", "Transfer", EventID="EV-A", SourceCenterID="CEN-S", Qty="3", ETA="2026-12-10",
                Status="Selected")  # 5 - 3(Received) = 2 < 3
        self.assertIn("OPT-T2", rules(self.run_tables(t), "Q04"))

    # ---- 6.1 Reschedule
    def test_reschedule_leaves_other_part_line_of_same_event(self):
        t = golden()
        t["Demand"].append(R("Demand", DemandID="D-05", EventID="EV-B", PartID="PART-003", Qty="2",
                             NeedDate="2026-12-11", IsRequired="Y"))
        s4(t)
        out = self.run_tables(t)
        self.assertEqual(row(out, "LineStatus", DemandID="D-02")["EffectiveNeedDate"], "2026-12-14")
        self.assertEqual(row(out, "LineStatus", DemandID="D-05")["EffectiveNeedDate"], "2026-12-11")

    # ---- 6.5 비교
    def test_reschedule_delay_not_negative(self):
        t = golden()
        opt(t, "OPT-R", RevisedInstallDate="2026-12-10")  # EV-B 설치일 12-12보다 이르다
        oc = row(self.run_tables(t), "OptionCompare", OptionID="OPT-R")
        self.assertEqual((oc["DelayDays"], oc["TotalCost"]), ("0", "80.00"))

    def test_buffer_days_two(self):  # 유효 필요일 12-11
        for eta, margin, badge in [("2026-12-09", "2", "여유 부족"), ("2026-12-08", "3", "")]:
            with self.subTest(margin=margin):
                t = golden()
                setting(t, "BufferDays", "2")
                opt(t, "OPT-T", ETA=eta)
                oc = row(self.run_tables(t), "OptionCompare", OptionID="OPT-T")
                self.assertEqual((oc["MarginDays"], oc["Badge"]), (margin, badge))

    def test_partial_transfer_badge_and_covers(self):
        t = golden()
        opt(t, "OPT-T", Qty="3")  # 부족분 5
        oc = row(self.run_tables(t), "OptionCompare", OptionID="OPT-T")
        self.assertEqual((oc["CoversShortfall"], oc["Badge"]), ("N", "미충족 2"))
        oc = row(self.run_tables(golden(), "g"), "OptionCompare", OptionID="OPT-T")  # 수량 5 = 부족분 5
        self.assertEqual((oc["CoversShortfall"], oc["Badge"]), ("Y", ""))

    def _pair(self, out, a, b):
        rs = [r for r in out["Breakeven"] if {r["OptionLow"], r["OptionHigh"]} == {a, b}]
        self.assertEqual(len(rs), 1)
        return rs[0]

    def test_breakeven_same_add_cost_different_delay_no_crossing(self):
        t = golden()
        opt(t, "OPT-T", AddCost="120")  # 지연 0, 총 120
        opt(t, "OPT-E", ETA="2026-12-12")  # 지연 1, 총 140
        be = self._pair(self.run_tables(t), "OPT-T", "OPT-E")
        self.assertEqual((be["PerDay"], be["Note"]), ("", "교차 없음, 우세안 = OPT-T"))

    def test_breakeven_total_tie_prefers_fewer_delay_days(self):
        t = golden()
        setting(t, "DelayCostPerDay", "0")  # AddCost 같고 지연일 달라도 총비용 동률
        opt(t, "OPT-T", AddCost="120")
        opt(t, "OPT-E", ETA="2026-12-12")
        be = self._pair(self.run_tables(t), "OPT-T", "OPT-E")  # OptionID 순이면 OPT-E가 이긴다
        self.assertEqual((be["PerDay"], be["Note"]), ("", "교차 없음, 우세안 = OPT-T"))

    def test_q05_reschedule_with_active_transfer_both_rows(self):
        t = golden()
        opt(t, "OPT-T", Status="Selected")
        opt(t, "OPT-R", Status="Selected")
        self.assertEqual(rules(self.run_tables(t), "Q05"), {"OPT-T", "OPT-R"})  # 수량 5 = 부족분 5라 초과 아님

    def test_q05_needs_actual_stage2_input(self):
        t = golden()  # B 부족분 0(재고 충분), Selected 이관 5개는 2단계에 투입되지 않는다
        find(t, "Inventory", PartID="PART-001", CenterID="CEN-P")["OnHandQty"] = "20"
        opt(t, "OPT-T", Status="Selected")
        out = self.run_tables(t)
        self.assertFalse([r for r in out["Allocation"] if r["Stage"] == "2"])
        self.assertEqual(rules(out, "Q05"), set())

    # ---- Q02, 실사
    def test_tolerance_one(self):
        t = golden()
        setting(t, "ToleranceQty", "1")
        find(t, "CycleCount", CountID="CC-3")["CountQty"] = "18"  # 차이 2, CC-2는 차이 1
        out = self.run_tables(t)
        self.assertEqual(rules(out, "Q02"), {"CC-3"})
        self.assertEqual(row(out, "Kpi", Metric="KpiInventoryAccuracy", Scope="ALL")["Value"], "0.6667")

    def test_cycle_count_latest_only(self):
        t = golden()  # CC-2(12-06)는 불일치. 12-05에 일치 기록이 있어도 최신이 아니다
        t["CycleCount"].append(R("CycleCount", CountID="CC-2A", PartID="PART-002", CenterID="CEN-P",
                                 CountDate="2026-12-05", BookQty="4", CountQty="4"))
        self.assertEqual(rules(self.run_tables(t), "Q02"), {"CC-2"})
        t["CycleCount"].append(R("CycleCount", CountID="CC-2B", PartID="PART-002", CenterID="CEN-P",
                                 CountDate="2026-12-08", BookQty="4", CountQty="4"))  # 더 최신 일치
        self.assertEqual(rules(self.run_tables(t, "b"), "Q02"), set())

    # ---- 5장 Q08 단독 원인, DataIncomplete
    def test_pk_duplicate_alone_is_q08(self):
        t = golden()  # (EV-B, PART-003) 쌍은 한 줄뿐이라 PK 중복만이 원인
        t["Demand"].append(R("Demand", DemandID="D-01", EventID="EV-B", PartID="PART-003", Qty="1",
                             NeedDate="2026-12-11", IsRequired="Y"))
        out = self.run_tables(t)
        self.assertEqual(rules(out, "Q08"), {"D-01"})
        self.assertNotIn("D-01", {r["DemandID"] for r in out["LineStatus"]})
        t = golden()
        t["Inbound"].append(dict(find(t, "Inbound", InboundID="IB-001")))
        out = self.run_tables(t, "i")
        self.assertEqual(rules(out, "Q08"), {"IB-001"})
        self.assertFalse([r for r in out["ResidualSupply"] if r["SupplyType"] == "Inbound"])
        t = golden()  # 복합 키는 `|`로 잇는다(7장). 두 행 모두 격리되어 주창고 재고 행이 없는 셈
        inv(t, "PART-001", "CEN-P", "99")
        out = self.run_tables(t, "v")
        self.assertEqual(rules(out, "Q08"), {"PART-001|CEN-P|2026-12-07"})
        self.assertEqual(total(out), "0")

    def test_unmapped_value_in_non_enum_column_alone_is_q08(self):
        t = golden()
        t["ValueMap"].append(R("ValueMap", TableName="Inbound", Column="CenterID", SourceValue="원주",
                               StandardValue="CEN-P"))
        find(t, "Inbound", InboundID="IB-001")["CenterID"] = "원주"
        ibound(t, "IB-X", c="미지", OpenQty="3", ETA="2026-12-09", Status="Open")  # 센터 열은 enum이 아님
        out = self.run_tables(t)
        self.assertEqual(rules(out, "Q08"), {"IB-X"})
        self.assertEqual([r["SupplyID"] for r in out["ResidualSupply"] if r["SupplyType"] == "Inbound"], ["IB-001"])

    def test_data_incomplete_by_event_only(self):
        # 5장 5항 "Q08 격리 행이 있는 자재·이벤트 줄"을 자재 또는 이벤트가 같은 줄로 읽는다(README 해석 11).
        t = golden()
        inv(t, "PART-009", "CEN-P", "5")  # 격리 행의 자재는 다른 줄과 겹치지 않는다
        t["Demand"].append(R("Demand", DemandID="D-05", EventID="EV-A", PartID="PART-009", Qty="0",
                             NeedDate="2026-12-09", IsRequired="Y"))
        out = self.run_tables(t)
        self.assertEqual(rules(out, "Q08"), {"D-05"})
        self.assertEqual({r["DemandID"]: r["DataIncomplete"] for r in out["LineStatus"]},
                         {"D-01": "Y", "D-02": "N", "D-03": "N", "D-04": "N"})

    # ---- 정렬
    def test_input_row_order_does_not_change_result(self):
        # 같은 이벤트·필요일·Priority 두 줄은 5장 4항(같은 (이벤트, 자재) 2줄은 Q08) 때문에 같은 자재를 두고
        # 경쟁할 수 없다. 그래서 DemandID 키는 결과로 관측되지 않는다(동치 변이). 대신 입력 순서 무관을 확인한다.
        t = golden()
        s1(t)
        a = self.run_tables(t, "fwd")
        for k in t:
            t[k].reverse()
        b = self.run_tables(t, "rev")
        self.assertEqual(a, b)


def rewrite_header(inp, table, drop=(), rename=None):
    """원천 CSV의 열을 통째로 지우거나 헤더 철자만 바꾼다(값은 그대로)."""
    p = os.path.join(inp, table + ".csv")
    with open(p, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    keep = [i for i, h in enumerate(rows[0]) if h not in drop]
    rows = [[r[i] for i in keep] for r in rows]
    rows[0] = [(rename or {}).get(h, h) for h in rows[0]]
    with open(p, "w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)


class Decisions(Base):
    """계약서 7장 '검증 1차 결정(2026-12-09)' 8항목. 결정마다 해당 규칙만 깨는 최소 입력으로 양성·음성을 본다."""

    def add_event(self, t, eid="EV-E"):
        t["Events"].append(R("Events", EventID=eid, InstallDate="2026-12-15", Status="Planned", Priority="4"))

    # ---- 결정 1: Transfer 출발 센터가 주창고면 Q08 격리·배정 제외
    def test_d1_transfer_from_primary_center_q08(self):
        for src, status in [("CEN-P", "Selected"), (" cen-p ", "Selected"), ("CEN-P", "Proposed")]:
            with self.subTest(src=src, status=status):
                t = golden()
                opt(t, "OPT-T", Status=status, SourceCenterID=src)
                out = self.run_tables(t)
                self.assertEqual(rules(out, "Q08"), {"OPT-T"})
                self.assertFalse([r for r in out["Allocation"] if r["Stage"] == "2"])
                self.assertFalse([r for r in out["ResidualSupply"] if r["SupplyType"] == "Option"])
                self.assertNotIn("OPT-T", {r["OptionID"] for r in out["OptionCompare"]})

    def test_d1_other_source_and_expedite_not_q08(self):
        t = golden()
        opt(t, "OPT-T", Status="Selected")  # 출발 CEN-S
        opt(t, "OPT-E", SourceCenterID="CEN-P")  # Expedite는 출발 센터 개념이 아니다
        out = self.run_tables(t)
        self.assertEqual(rules(out, "Q08"), set())
        self.assertEqual(row(out, "Allocation", DemandID="D-02", Stage="2")["SupplyID"], "OPT-T")

    # ---- 결정 2: 미래 스냅샷은 최신 선택에서 제외, Q07
    def test_d2_future_snapshot_excluded_and_q07(self):
        t = golden()  # AsOfDate 12-07
        inv(t, "PART-001", "CEN-P", "99", snap="2026-12-08")
        out = self.run_tables(t)
        self.assertEqual(total(out), "15")
        self.assertEqual(rules(out, "Q07"), {"PART-001|CEN-P|2026-12-08"})
        self.assertEqual(rules(out, "Q08"), set())

    def test_d2_snapshot_on_asof_is_not_future(self):
        t = golden()
        inv(t, "PART-001", "CEN-X", "99", snap="2026-12-07")  # 기준일 당일
        self.assertEqual(rules(self.run_tables(t), "Q07"), set())

    def test_d2_only_future_snapshot_means_no_primary_row(self):
        t = golden()
        inv(t, "PART-009", "CEN-P", "5", snap="2026-12-08")
        t["Demand"].append(R("Demand", DemandID="D-05", EventID="EV-A", PartID="PART-009", Qty="2",
                             NeedDate="2026-12-09", IsRequired="Y"))
        out = self.run_tables(t)
        self.assertEqual(row(out, "LineStatus", DemandID="D-05")["CurrentQty"], "0")  # 주창고 행 없음 = OnHand 0
        self.assertIn(("Q07", "PART-009|CEN-P|2026-12-08"), dq(out))
        self.assertNotIn(("Q08", "D-05"), dq(out))  # 자재는 존재한다(결정 5)

    def test_d2_future_source_snapshot_ignored_for_q04(self):
        t = golden()
        inv(t, "PART-001", "CEN-S", "100", snap="2026-12-08")  # 가능량은 12-07 행 7-2=5
        opt(t, "OPT-T", Status="Selected", Qty="6")
        self.assertEqual(rules(self.run_tables(t), "Q04"), {"OPT-T"})

    # ---- 결정 3: 입고 행 격리 조건
    def test_d3_inbound_quarantine_conditions(self):
        t = golden()
        setting(t, "AsOfDate", "2026-12-08")
        bad = {"IB-1": dict(Status="Received", ReceivedQty="4"),  # 일자 공란
               "IB-2": dict(Status="Received", ReceivedDate="2026-12-08"),  # 수량 공란
               "IB-3": dict(Status="Received", ReceivedQty="0", ReceivedDate="2026-12-08"),  # 수량 0
               "IB-4": dict(Status="Open", ReceivedQty="3", ETA="2026-12-14")}  # Open: 수량만 있고 일자 공란
        good = {"IB-5": dict(Status="Received", ReceivedQty="4", ReceivedDate="2026-12-08"),
                "IB-6": dict(Status="Open", ReceivedQty="0", ETA="2026-12-14"),
                "IB-7": dict(Status="Open", ReceivedQty="", ETA="2026-12-14")}
        for i, kw in {**bad, **good}.items():
            ibound(t, i, OpenQty="2", **kw)
        out = self.run_tables(t)
        self.assertEqual(rules(out, "Q08"), set(bad))
        self.assertEqual(total(out), "19")  # IB-5의 4만 가산
        lots = {r["SupplyID"] for r in out["ResidualSupply"] if r["SupplyType"] == "Inbound"}
        self.assertTrue({"IB-001", "IB-6", "IB-7"} <= lots)
        self.assertFalse(lots & {"IB-4"})  # 행 전체 격리: Open 로트도 배정 후보가 아니다

    # ---- 결정 4: 격리된 Demand 행과 같은 EventID 또는 PartID의 줄은 DataIncomplete=Y
    def test_d4_data_incomplete_by_part_only(self):
        t = golden()
        self.add_event(t)
        t["Demand"].append(R("Demand", DemandID="D-05", EventID="EV-E", PartID="PART-001", Qty="0",
                             NeedDate="2026-12-09", IsRequired="Y"))
        out = self.run_tables(t)
        self.assertEqual(rules(out, "Q08"), {"D-05"})
        self.assertEqual({r["DemandID"]: r["DataIncomplete"] for r in out["LineStatus"]},
                         {"D-01": "Y", "D-02": "Y", "D-03": "N", "D-04": "N"})

    def test_d4_unrelated_quarantined_demand_flags_nothing(self):
        t = golden()
        self.add_event(t)
        inv(t, "PART-009", "CEN-P", "5")
        t["Demand"].append(R("Demand", DemandID="D-05", EventID="EV-E", PartID="PART-009", Qty="0",
                             NeedDate="2026-12-09", IsRequired="Y"))
        out = self.run_tables(t)
        self.assertEqual(rules(out, "Q08"), {"D-05"})
        self.assertEqual({r["DataIncomplete"] for r in out["LineStatus"]}, {"N"})

    # ---- 결정 5: 자재 존재 = Demand 외 모든 표의 PartID 합집합(격리 행 포함)
    def test_d5_part_known_only_from_quarantined_row_stays_valid(self):
        t = golden()
        inv(t, "PART-009", "CEN-P", "abc")  # 형식 오류로 격리되지만 자재는 존재한다
        t["Demand"].append(R("Demand", DemandID="D-05", EventID="EV-A", PartID="PART-009", Qty="2",
                             NeedDate="2026-12-09", IsRequired="Y"))
        out = self.run_tables(t)
        self.assertEqual(len(rules(out, "Q08")), 1)  # 격리된 재고 행 하나뿐(D-05는 아니다)
        self.assertNotIn(("Q08", "D-05"), dq(out))
        self.assertEqual(row(out, "LineStatus", DemandID="D-05")["CurrentQty"], "0")

    def test_d5_part_known_only_from_options_is_valid_for_demand(self):
        t = golden()
        new_opt(t, "OPT-P7", "Expedite", PartID="PART-007", Qty="1", ETA="2026-12-10")
        t["Demand"].append(R("Demand", DemandID="D-05", EventID="EV-A", PartID="PART-007", Qty="1",
                             NeedDate="2026-12-09", IsRequired="Y"))
        self.assertNotIn(("Q08", "D-05"), dq(self.run_tables(t)))

    def test_d5_part_in_no_table_is_q08(self):
        t = golden()
        t["Demand"].append(R("Demand", DemandID="D-05", EventID="EV-A", PartID="PART-ZZZ", Qty="1",
                             NeedDate="2026-12-09", IsRequired="Y"))
        self.assertIn(("Q08", "D-05"), dq(self.run_tables(t)))

    # ---- 결정 6: 대응안의 EventID가 Events에 없으면 Q08(Received 포함)
    def test_d6_option_with_unknown_event_q08(self):
        t = golden()
        setting(t, "AsOfDate", "2026-12-08")
        new_opt(t, "OPT-U1", "Expedite", EventID="EV-Z", Qty="2", ETA="2026-12-09", Status="Selected")
        new_opt(t, "OPT-U2", "Expedite", EventID="EV-Z", Qty="3", ETA="2026-12-08", Status="Received",
                ReceivedDate="2026-12-08")
        out = self.run_tables(t)
        self.assertEqual(rules(out, "Q08"), {"OPT-U1", "OPT-U2"})
        self.assertEqual(total(out), "15")  # 격리된 Received 안은 재고 풀에도 들어가지 않는다
        self.assertFalse([r for r in out["ResidualSupply"] if r["SupplyID"] in ("OPT-U1", "OPT-U2")])

    def test_d6_option_of_quarantined_event_row_is_q08(self):
        # 7장 보충: "Events에 없음"은 격리되지 않은 Events 행 기준. EV-B 행이 날짜 오류로 격리되면 EV-B 대응안도 Q08
        t = golden()
        find(t, "Events", EventID="EV-B")["InstallDate"] = "12/12/2026"
        self.assertTrue({("Q08", "EV-B"), ("Q08", "OPT-T")} <= dq(self.run_tables(t)))

    def test_d7_column_map_points_at_absent_optional_column_i02(self):
        # 7장 보충: ColumnMap의 SourceColumn이 원천 헤더에 없어도 선택 열이면 I02
        t = golden()
        inp = os.path.join(self.tmp, "ca_in")
        write_inputs(t, inp)
        rewrite_header(inp, "Events", drop=("EventName",))
        with open(os.path.join(inp, "ColumnMap.csv"), "w", encoding="utf-8", newline="") as f:
            f.write("TableName,StandardColumn,SourceColumn\nEvents,EventName,Title\n")
        outp = os.path.join(self.tmp, "ca_out")
        self.assertEqual(spec_calc.main([inp, outp]), 0)
        self.assertEqual(rules(read_out(outp), "I02"), {"Events.EventName"})

    def test_d6_option_of_done_event_is_not_q08(self):
        t = golden()
        find(t, "Events", EventID="EV-B")["Status"] = "Done"  # Events에는 있다
        opt(t, "OPT-T", Status="Selected")
        self.assertEqual(rules(self.run_tables(t), "Q08"), set())

    # ---- 결정 7: 헤더 정규화, 선택 열 부재는 I02
    def test_d7_header_trim_and_case_insensitive(self):
        t = golden()
        inp = os.path.join(self.tmp, "h_in")
        write_inputs(t, inp)
        rewrite_header(inp, "Demand", rename={"Qty": " qty ", "NeedDate": "NEEDDATE", "DemandID": "demandid"})
        rewrite_header(inp, "Inventory", rename={"OnHandQty": "onhandqty "})
        outp = os.path.join(self.tmp, "h_out")
        self.assertEqual(spec_calc.main([inp, outp]), 0)
        out = read_out(outp)
        self.assertEqual(rules(out, "Q08"), set())
        self.assertEqual(rules(out, "I02"), set())
        self.assertEqual(row(out, "LineStatus", DemandID="D-02")["FillCurrent"], "0.5000")

    def test_d7_column_map_source_matches_trim_and_case(self):
        t = golden()
        inp = os.path.join(self.tmp, "cm_in")
        write_inputs(t, inp)
        rewrite_header(inp, "Demand", rename={"Qty": "Quantity"})
        with open(os.path.join(inp, "ColumnMap.csv"), "w", encoding="utf-8", newline="") as f:
            f.write("TableName,StandardColumn,SourceColumn\ndemand, qty , QUANTITY \n")
        outp = os.path.join(self.tmp, "cm_out")
        self.assertEqual(spec_calc.main([inp, outp]), 0)
        self.assertEqual(row(read_out(outp), "LineStatus", DemandID="D-02")["FillCurrent"], "0.5000")

    def test_d7_missing_optional_columns_i02_per_column(self):
        t = golden()
        inp = os.path.join(self.tmp, "o_in")
        write_inputs(t, inp)
        rewrite_header(inp, "Events", drop=("EventName",))
        rewrite_header(inp, "Inbound", drop=("TransportMode", "ShipDate"))
        rewrite_header(inp, "Inventory", rename={"ReserveQty": "reserveqty"})  # 철자만 다름: 부재 아님
        outp = os.path.join(self.tmp, "o_out")
        self.assertEqual(spec_calc.main([inp, outp]), 0)
        out = read_out(outp)
        self.assertEqual(rules(out, "I02"), {"Events.EventName", "Inbound.TransportMode", "Inbound.ShipDate"})
        r = row(out, "DQ_Issues", RuleID="I02", RowKey="Events.EventName")
        self.assertEqual((r["Severity"], r["TableName"]), ("정보", "Events"))
        base = self.run_tables(golden(), "base")
        for k in ("Allocation", "LineStatus", "EventStatus", "ResidualSupply", "OptionCompare", "Breakeven", "Kpi"):
            self.assertEqual(out[k], base[k], k)  # 계산에는 영향이 없다

    def test_d7_missing_optional_value_column_is_null(self):
        t = golden()  # ETA 열이 통째로 없으면 모든 ETA가 null: IB-001은 ETA 누락(Q01)
        inp = os.path.join(self.tmp, "n_in")
        write_inputs(t, inp)
        rewrite_header(inp, "Inbound", drop=("ETA",))
        outp = os.path.join(self.tmp, "n_out")
        self.assertEqual(spec_calc.main([inp, outp]), 0)
        out = read_out(outp)
        self.assertIn(("I02", "Inbound.ETA"), dq(out))
        self.assertIn(("Q01", "IB-001"), dq(out))

    def test_d7_missing_required_column_still_exit2_with_case_variant(self):
        t = golden()
        inp = os.path.join(self.tmp, "r_in")
        write_inputs(t, inp)
        rewrite_header(inp, "Demand", drop=("Qty",), rename={"NeedDate": " needdate"})
        self.assertEqual(spec_calc.main([inp, os.path.join(self.tmp, "r_out")]), 2)

    # ---- 결정 8: Received 이관 자체는 Q04 검사 제외(다른 이관 가능량 합에는 포함)
    def test_d8_received_transfer_not_checked_but_counted(self):
        t = golden()
        setting(t, "AsOfDate", "2026-12-08")
        opt(t, "OPT-T", Status="Received", Qty="6", ETA="2026-12-08", ReceivedDate="2026-12-08")  # 6 > 가능량 5
        self.assertEqual(rules(self.run_tables(t), "Q04"), set())
        t = golden()
        setting(t, "AsOfDate", "2026-12-08")
        opt(t, "OPT-T", Status="Received", Qty="3", ETA="2026-12-08", ReceivedDate="2026-12-08")
        new_opt(t, "OPT-T2", "Transfer", EventID="EV-A", SourceCenterID="CEN-S", Qty="3", ETA="2026-12-10",
                Status="Selected")
        self.assertEqual(rules(self.run_tables(t, "b"), "Q04"), {"OPT-T2"})  # Received 3이 합에 들어가 5-3 < 3

    def test_d8_selected_transfer_still_checked(self):
        t = golden()
        opt(t, "OPT-T", Status="Selected", Qty="6")
        self.assertEqual(rules(self.run_tables(t), "Q04"), {"OPT-T"})


# 계약서 9.2 "6.7 실무 조치 열 기대값" 표를 옮긴 것: DaysToNeed D-01..04, ShortQty D-02/D-03, SpareOtherCenters PART-001,
# NextAction D-02/D-03, LowestCost=Y 안(None=없음), ShipBy T/E. 표 아래 문장: D-01·D-04 ShortQty 0, 나머지 줄 NextAction 빈 값,
# OPT-R ShipBy 빈 값, PART-002·003 Spare 0.
ACT = {
    "S0": ("2 4 6 7", ("5", "2"), "5", ("대응안 선택: OPT-T", "대응안 발굴"), "OPT-T", ("2026-12-10", "2026-12-08")),
    "S1": ("2 4 6 7", ("0", "2"), "0", ("", "대응안 발굴"), "OPT-T", ("2026-12-10", "2026-12-08")),
    "S2": ("2 4 6 7", ("5", "2"), "0", ("대응안 추적: OPT-T", "대응안 발굴"), "OPT-T", ("2026-12-10", "2026-12-08")),
    "S3": ("-3 -1 1 2", ("0", "2"), "0", ("", "대응안 발굴"), None, ("2026-12-10", "2026-12-08")),
    "S4": ("2 7 6 7", ("0", "2"), "5", ("", "대응안 발굴"), "OPT-T", ("2026-12-13", "2026-12-11")),
    "S5": ("2 4 6 7", ("0", "2"), "5", ("", "대응안 발굴"), "OPT-T", ("2026-12-10", "2026-12-08")),
    "S6": ("2 4 6 7", ("5", "2"), "0", ("ETA 확인", "대응안 발굴"), "OPT-E", ("2026-12-10", "2026-12-08")),
    "S7a": ("2 4 6 7", ("5", "2"), "5", ("대응안 선택: OPT-T", "대응안 발굴"), "OPT-T", ("2026-12-10", "2026-12-08")),
    "S7b": ("1 3 5 6", ("5", "0"), "5", ("대응안 선택: OPT-T", ""), "OPT-T", ("2026-12-10", "2026-12-08")),
    "S8": ("2 4 6 7", ("5", "2"), "0", ("대응안 선택: OPT-E", "대응안 발굴"), "OPT-E", ("2026-12-10", "2026-12-08")),
}


def act(out, d="D-02"):
    return row(out, "LineStatus", DemandID=d)["NextAction"]


def lowest(out):
    return {r["OptionID"] for r in out["OptionCompare"] if r["LowestCost"] == "Y"}


class Actions(Base):
    """계약서 6.7 실무 조치 열. 골든 표 밖의 기대값은 6.7 문구에서 손 유도."""

    def test_golden_table_all_states(self):
        for name, (days, short, spare, nxt, low, ship) in ACT.items():
            with self.subTest(state=name):
                out = self.state(name)
                self.assertEqual(self.code, 0)
                ls = {r["DemandID"]: r for r in out["LineStatus"]}
                self.assertEqual(" ".join(ls[d]["DaysToNeed"] for d in ("D-01", "D-02", "D-03", "D-04")), days)
                self.assertEqual(tuple(ls[d]["ShortQty"] for d in ("D-01", "D-02", "D-03", "D-04")),
                                 ("0",) + short + ("0",))
                self.assertEqual({d: r["SpareOtherCenters"] for d, r in ls.items()},
                                 {"D-01": spare, "D-02": spare, "D-03": "0", "D-04": "0"})
                self.assertEqual(tuple(ls[d]["NextAction"] for d in ("D-01", "D-02", "D-03", "D-04")),
                                 ("",) + nxt + ("",))
                self.assertEqual(lowest(out), {low} if low else set())
                oc = {r["OptionID"]: r["ShipBy"] for r in out["OptionCompare"]}
                self.assertEqual((oc["OPT-T"], oc["OPT-E"], oc["OPT-R"]), ship + ("",))

    def test_lowest_cost_tie_total_then_delay_then_option_id(self):
        t = golden()  # S0: T 35(지연 0). E도 35·지연 0으로 맞추면 OptionID 순 → OPT-E
        opt(t, "OPT-E", AddCost="35")
        self.assertEqual(lowest(self.run_tables(t, "a")), {"OPT-E"})
        t = golden()  # T 55·지연 0, E 35 + 1일×20 = 55·지연 1 → 지연일 작은 OPT-T (ID 순이면 E였다)
        opt(t, "OPT-T", AddCost="55")
        opt(t, "OPT-E", AddCost="35", ETA="2026-12-12")
        out = self.run_tables(t, "b")
        self.assertEqual({r["OptionID"]: r["TotalCost"] for r in out["OptionCompare"]}["OPT-E"], "55.00")
        self.assertEqual(lowest(out), {"OPT-T"})

    def test_lowest_cost_excludes_partial_rejected_and_received(self):
        t = golden()
        new_opt(t, "OPT-A", "Expedite", Qty="3", ETA="2026-12-10", AddCost="1")  # 미충족: 후보 아님
        new_opt(t, "OPT-B", "Expedite", Qty="5", ETA="2026-12-10", AddCost="2", Status="Rejected")  # 비교 행 없음
        out = self.run_tables(t)
        self.assertEqual(row(out, "OptionCompare", OptionID="OPT-A")["CoversShortfall"], "N")
        self.assertEqual(lowest(out), {"OPT-T"})

    def test_q04_and_q08_options_are_not_lowest(self):
        t = golden()
        s8(t)  # Q04 OPT-T
        new_opt(t, "OPT-Q", "Expedite", Qty="5", ETA="2026-12-1x", AddCost="1")  # 날짜 형식 오류 → Q08 격리
        out = self.run_tables(t)
        self.assertIn(("Q08", "OPT-Q"), dq(out))
        self.assertEqual(lowest(out), {"OPT-E"})
        # Q08 행은 자재가 같은 줄을 DataIncomplete=Y로 만든다 → 정상 줄(D-01)도 데이터 확인(6.7 6항 1·2)
        self.assertEqual((act(out), act(out, "D-01")), ("데이터 확인", "데이터 확인"))

    def test_spare_subtracts_selected_shipped_received_transfers_with_floor(self):
        t = golden()  # CEN-S: 7 - 2 - (Selected 1 + Shipped 1 + Received 1) = 2. Proposed OPT-T 5·Cancelled는 빼지 않음
        new_opt(t, "X1", "Transfer", SourceCenterID="CEN-S", Qty="1", ETA="2026-12-10", Status="Selected", EventID="EV-C")
        new_opt(t, "X2", "Transfer", SourceCenterID="CEN-S", Qty="1", ETA="2026-12-10", Status="Shipped", EventID="EV-D")
        new_opt(t, "X3", "Transfer", SourceCenterID="CEN-S", Qty="1", ETA="2026-12-07", Status="Received",
                ReceivedDate="2026-12-07", EventID="EV-A")
        new_opt(t, "X4", "Transfer", SourceCenterID="CEN-S", Qty="1", ETA="2026-12-10", Status="Cancelled", EventID="EV-C")
        inv(t, "PART-001", "CEN-T", "3", res="")  # Reserve 공란 = 0, 3 - 0 - 5 < 0 → 0 (Q04여도 차감)
        new_opt(t, "X5", "Transfer", SourceCenterID="CEN-T", Qty="5", ETA="2026-12-10", Status="Selected", EventID="EV-D")
        inv(t, "PART-002", "CEN-U", "-4", res="0")  # 음수 OnHand는 0
        out = self.run_tables(t)
        self.assertIn(("Q04", "X5"), dq(out))
        self.assertEqual({r["DemandID"]: r["SpareOtherCenters"] for r in out["LineStatus"]},
                         {"D-01": "2", "D-02": "2", "D-03": "0", "D-04": "0"})

    def test_spare_ignores_future_snapshot_and_primary(self):
        t = golden()
        inv(t, "PART-001", "CEN-S", "50", res="0", snap="2026-12-08")  # AsOfDate 12-07 이후 스냅샷은 제외
        out = self.run_tables(t)
        self.assertEqual(row(out, "LineStatus", DemandID="D-02")["SpareOtherCenters"], "5")

    def test_next_action_transfer_registration_and_discovery(self):
        t = golden()
        t["ResponseOptions"] = []  # 안이 없으면 Spare 5 >= ShortQty 5 → 이관안 등록, D-03 Spare 0 < 2 → 대응안 발굴
        out = self.run_tables(t)
        self.assertEqual((act(out), act(out, "D-03")), ("이관안 등록", "대응안 발굴"))
        find(t, "Inventory", PartID="PART-001", CenterID="CEN-S")["OnHandQty"] = "6"  # 6 - 2 = 4 < 5
        self.assertEqual(act(self.run_tables(t, "y")), "대응안 발굴")

    def test_next_action_q06_tracks_first_option_id(self):
        t = golden()  # T·E 둘 다 Selected(Q06), 둘 다 늦게 도착 → 위험. 2단계 투입은 OptionID 첫 건 OPT-E
        opt(t, "OPT-T", Status="Selected", ETA="2026-12-12")
        opt(t, "OPT-E", Status="Selected", ETA="2026-12-12")
        out = self.run_tables(t)
        self.assertEqual(rules(out, "Q06"), {"OPT-T", "OPT-E"})
        self.assertEqual(row(out, "LineStatus", DemandID="D-02")["LineStatus"], "위험")
        self.assertEqual(act(out), "대응안 추적: OPT-E")

    def test_next_action_selected_reschedule_counts_and_min_option_id(self):
        t = golden()  # R Selected(필요일 12-12) + T Selected(ETA 12-13 지연) → 진행 중 둘, ID 순 OPT-R
        opt(t, "OPT-R", Status="Selected", RevisedNeedDate="2026-12-12")
        opt(t, "OPT-T", Status="Selected", ETA="2026-12-13")
        out = self.run_tables(t)
        self.assertEqual(row(out, "LineStatus", DemandID="D-02")["LineStatus"], "위험")
        self.assertEqual(act(out), "대응안 추적: OPT-R")
        self.assertEqual(row(out, "LineStatus", DemandID="D-02")["DaysToNeed"], "5")

    def test_next_action_q04_transfer_is_not_in_progress(self):
        out = self.state("S8")  # Q04 이관은 2단계에 안 들어가므로 추적 대상이 아니다
        self.assertEqual(act(out), "대응안 선택: OPT-E")

    def test_ship_by_blank_cases(self):
        t = golden()
        opt(t, "OPT-E", CustomsDays="")  # 일수 하나 공란 → 빈 값(ETA는 주어져 있어 파생과 무관)
        new_opt(t, "OPT-C", "Expedite", EventID="EV-C", Qty="5", ETA="2026-12-10", TransitDays="1",
                CustomsDays="0")  # EV-C에 PART-001 수요 줄 없음 → 빈 값
        out = self.run_tables(t)
        oc = {r["OptionID"]: r["ShipBy"] for r in out["OptionCompare"]}
        self.assertEqual((oc["OPT-T"], oc["OPT-E"], oc["OPT-C"], oc["OPT-R"]), ("2026-12-10", "", "", ""))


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

    def test_each_invariant_detects_violation(self):
        # 번호는 검증기의 것: 1 공급 배정 <= 수량, 2 Current <= OnTime <= Qty, 3 총량 보존, 4 줄 배정 합,
        # 5 배정 행 양수·키 유일, 6 DQ 키 유일·이벤트 상태. 1은 항상 3도 같이 깨고(잔여 < 0), 3·4·5의 일부도 연쇄라
        # 연쇄가 없는 변조만 `only`로 집합 전체를 고정한다.
        def opt_over(o): row(o, "ResidualSupply", SupplyType="Option", SupplyID="OPT-T").update(TotalQty="4",
                                                                                              ResidualQty="-1")

        def ontime_below_current(o): row(o, "LineStatus", DemandID="D-02").update(OnTimeQty="4")

        def fill_order(o): row(o, "LineStatus", DemandID="D-02").update(FillOnTime="0.2000")

        def conservation(o): row(o, "ResidualSupply", SupplyType="Stock", SupplyID="PART-001").update(ResidualQty="3")

        def alloc_sum(o): row(o, "ResidualSupply", SupplyType="Stock", SupplyID="PART-001").update(
            AllocatedQty="14", ResidualQty="1")

        def stage1_sum(o): row(o, "LineStatus", DemandID="D-02").update(CurrentQty="6")

        def line_over(o): o["Allocation"].append(dict(PartID="PART-001", DemandID="D-02", EventID="EV-B", Stage="3",
                                                       SupplyType="Inbound", SupplyID="IB-001", AllocQty="1",
                                                       SupplyEta="2026-12-14", OnTime="N"))

        def alloc_zero(o): row(o, "Allocation", DemandID="D-02", Stage="1").update(AllocQty="0")

        def alloc_dup(o): o["Allocation"].append(dict(o["Allocation"][0]))

        def dq_dup(o): o["DQ_Issues"].append(dict(o["DQ_Issues"][0]))

        def ev_worst(o): row(o, "EventStatus", EventID="EV-B").update(EventStatus="위험")

        cases = [(opt_over, "불변식1", {"불변식1", "불변식3"}), (ontime_below_current, "불변식2", {"불변식2"}),
                 (fill_order, "불변식2", {"불변식2"}), (conservation, "불변식3", {"불변식3"}),
                 (alloc_sum, "불변식3", {"불변식3"}), (stage1_sum, "불변식4", {"불변식4"}),
                 (line_over, "불변식4", {"불변식3", "불변식4"}), (alloc_zero, "불변식5", None),
                 (alloc_dup, "불변식5", None), (dq_dup, "불변식6", {"불변식6"}), (ev_worst, "불변식6", {"불변식6"})]
        for f, prefix, only in cases:
            with self.subTest(f.__name__):
                out = self.good()
                f(out)
                msgs = spec_calc.check_invariants(out)
                got = {m.split()[0] for m in msgs}  # 메시지 접두("불변식N")
                self.assertIn(prefix, got, msgs)
                if only:
                    self.assertEqual(got, only, msgs)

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


class Cli(Base):
    """종료 코드 2(입력 오류)는 실제 CLI(`python -I`)로 확인한다. 트레이스백이 나오면 안 된다."""

    def cli(self, *args):
        return subprocess.run([sys.executable, "-I", os.path.join(HERE, "spec_calc.py"), *args],
                              capture_output=True, text=True, encoding="utf-8")

    def exit2(self, t, label, out=None):
        inp = os.path.join(self.tmp, "in_" + label)
        write_inputs(t, inp)
        p = self.cli(inp, out or os.path.join(self.tmp, "out_" + label))
        self.assertEqual(p.returncode, 2, (label, p.stderr))
        self.assertIn("입력 오류", p.stderr, label)
        self.assertNotIn("Traceback", p.stderr, label)

    def test_settings_errors_exit2(self):
        def missing(t): t["Settings"].remove(find(t, "Settings", Key="BufferDays"))

        def blank(t): setting(t, "BufferDays", "")

        def dup(t): t["Settings"].append(R("Settings", Key="AsOfDate", Value="2026-12-07"))

        cases = {"key_missing": missing, "key_blank": blank, "key_dup": dup,
                 "priority": lambda t: setting(t, "PriorityOrder", "Sideways"),
                 "policy": lambda t: setting(t, "InboundPolicy", "Lifo")}
        for k, v in [("DelayCostPerDay", "NaN"), ("DelayCostPerDay", "Infinity"), ("DelayCostPerDay", "-1"),
                     ("DelayCostPerDay", "1_0"), ("DelayCostPerDay", "1e3"), ("BufferDays", "-1"),
                     ("BufferDays", "1_0"), ("BufferDays", "1.5"), ("ToleranceQty", "-1"), ("ToleranceQty", "1_0"),
                     ("AsOfDate", "2026-02-30"), ("DefaultSnapshotDate", "2026-13-01")]:
            cases[f"bad_{k}_{v}"] = lambda t, k=k, v=v: setting(t, k, v)
        for label, f in cases.items():
            with self.subTest(label):
                t = golden()
                f(t)
                self.exit2(t, label.replace("-", "m"))

    def test_zero_values_are_valid(self):
        t = golden()
        setting(t, "DelayCostPerDay", "0")
        self.run_tables(t)
        self.assertEqual(self.code, 0)

    def test_empty_csv_and_bad_bytes_exit2(self):
        for label, data in [("empty", b""), ("bad_utf8", b"\xff\xfe\xfa\xfb")]:
            with self.subTest(label):
                inp = os.path.join(self.tmp, "in_" + label)
                write_inputs(golden(), inp)
                with open(os.path.join(inp, "Events.csv"), "wb") as f:
                    f.write(data)
                p = self.cli(inp, os.path.join(self.tmp, "out_" + label))
                self.assertEqual(p.returncode, 2, p.stderr)
                self.assertNotIn("Traceback", p.stderr)

    def test_wrong_argument_count_exit2(self):
        self.assertEqual(self.cli().returncode, 2)
        self.assertEqual(self.cli("a", "b", "c").returncode, 2)

    def test_exit2_removes_previous_outputs(self):
        # 계약서에 규정이 없는 동작: 이전 실행의 결과 CSV가 새 결과처럼 남지 않게 한다
        t = golden()
        inp, outp = os.path.join(self.tmp, "in"), os.path.join(self.tmp, "out")
        write_inputs(t, inp)
        self.assertEqual(self.cli(inp, outp).returncode, 0)
        self.assertEqual(len(os.listdir(outp)), 8)
        setting(t, "PriorityOrder", "Sideways")
        write_inputs(t, inp)
        self.assertEqual(self.cli(inp, outp).returncode, 2)
        self.assertEqual(os.listdir(outp), [])


if __name__ == "__main__":
    unittest.main()
