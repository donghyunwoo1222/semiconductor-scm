"""골든 CSV, 대체 스키마, 무작위 데이터 생성기 (표준 라이브러리만 사용).

실행(저장소 루트에서):
    python -I verify/gen_data.py golden --out data/csv/golden
    python -I verify/gen_data.py alt    --out data/csv/alt
    python -I verify/gen_data.py alt    --state S3 --out work/alt_S3   # 골든 상태를 대체 스키마로(#13)
    python -I verify/gen_data.py random --seed 1 --out data/csv/random/seed1
    python -I verify/gen_data.py big    --rows 500 --out work/big/n500  # 성능 측정용(#13)
    python -I verify/gen_data.py all    --out data/csv         # golden + alt + seed 1~10

값의 출처 구분
- 계약서(docs/P0_설계계약서.md) 9.1·9.2에서 가져온 값: GOLDEN_BASE(이 파일), 상태 패치(verify/states.json). 계약서가 바뀌면 이 둘만 고친다.
- 가정값(계약서에 없음): CycleCount CC-2·CC-3의 CountDate=2026-12-06, Settings.Note 공란,
  OPT-R의 EtaStatus 공란, 대체 스키마의 열 이름·코드(SRC_*, PLN 등), 무작위 데이터의 모든 수치.
- 이 파일은 결과(기대값)를 계산하지 않는다. 입력만 만든다.

출력 규칙: UTF-8(BOM 없음), 줄바꿈 \\n, 헤더 포함, 빈 값은 빈 문자열.
"""
import argparse
import copy
import csv
import datetime as dt
import json
import os
import random
import re
import sys

COLUMNS = {  # 계약서 5장 열 순서
    "Settings": ["Key", "Value", "Note"],
    "Events": ["EventID", "EventName", "InstallDate", "Status", "Priority"],
    "Demand": ["DemandID", "EventID", "PartID", "Qty", "NeedDate", "IsRequired"],
    "Inventory": ["PartID", "CenterID", "OnHandQty", "ReserveQty", "SnapshotDate"],
    "Inbound": ["InboundID", "PartID", "CenterID", "OpenQty", "ReceivedQty", "ETA", "EtaStatus", "Status",
                "ReceivedDate", "TransportMode", "Incoterm", "TransitDays", "CustomsDays", "ShipDate"],
    "Returns": ["ReturnID", "PartID", "CenterID", "Qty", "DueDate", "InspectionStatus", "PassedDate"],
    "CycleCount": ["CountID", "PartID", "CenterID", "CountDate", "BookQty", "CountQty"],
    "ResponseOptions": ["OptionID", "EventID", "PartID", "OptionType", "SourceCenterID", "Qty", "ETA",
                        "EtaStatus", "ShipDate", "TransportMode", "Incoterm", "TransitDays", "CustomsDays",
                        "AddCost", "RevisedNeedDate", "RevisedInstallDate", "ReceivedDate", "Owner",
                        "ConfirmBy", "Status"],
    "ColumnMap": ["TableName", "StandardColumn", "SourceColumn"],
    "ValueMap": ["TableName", "Column", "SourceValue", "StandardValue"],
}
PK = {
    "Settings": ["Key"], "Events": ["EventID"], "Demand": ["DemandID"],
    "Inventory": ["PartID", "CenterID", "SnapshotDate"], "Inbound": ["InboundID"],
    "Returns": ["ReturnID"], "CycleCount": ["CountID"], "ResponseOptions": ["OptionID"],
    "ColumnMap": ["TableName", "StandardColumn"], "ValueMap": ["TableName", "Column", "SourceValue"],
}
ALLOWED = {  # 계약서 5장 허용 값 + 6.6 대응안 상태
    "Events.Status": {"Planned", "Confirmed", "Done", "Cancelled"},
    "Inbound.Status": {"Open", "Received"},
    "Returns.InspectionStatus": {"Pending", "Passed", "Failed"},
    "Demand.IsRequired": {"Y", "N"},
    "Inbound.EtaStatus": {"", "확정", "미확정", "지연이력"},
    "ResponseOptions.EtaStatus": {"", "확정", "미확정", "지연이력"},
    "ResponseOptions.OptionType": {"Transfer", "Expedite", "Reschedule"},
    "ResponseOptions.Status": {"Proposed", "Selected", "Shipped", "Received", "Rejected", "Cancelled"},
}
INT_COLS = {  # 정수여야 하는 열(공란 허용은 선택 열)
    "Events": ["Priority"], "Demand": ["Qty"], "Inventory": ["OnHandQty", "ReserveQty"],
    "Inbound": ["OpenQty", "ReceivedQty", "TransitDays", "CustomsDays"], "Returns": ["Qty"],
    "CycleCount": ["BookQty", "CountQty"],
    "ResponseOptions": ["Qty", "TransitDays", "CustomsDays", "AddCost"],
}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PRIMARY = "CEN-P"

# ---- 계약서 9.1 기본 입력(S0). 계약서가 바뀌면 여기만 고친다 ----
GOLDEN_BASE = {
    "Settings": [
        {"Key": k, "Value": v} for k, v in [
            ("AsOfDate", "2026-12-07"), ("PrimaryCenter", "CEN-P"), ("PriorityOrder", "Asc"),
            ("BufferDays", "0"), ("DelayCostPerDay", "20"), ("CostUnit", "만원"), ("ToleranceQty", "0"),
            ("InboundPolicy", "Sequential"), ("DefaultSnapshotDate", "1900-01-01")]],
    "Events": [
        {"EventID": "EV-A", "InstallDate": "2026-12-10", "Status": "Confirmed", "Priority": "1"},
        {"EventID": "EV-B", "InstallDate": "2026-12-12", "Status": "Confirmed", "Priority": "1"},
        {"EventID": "EV-C", "InstallDate": "2026-12-14", "Status": "Confirmed", "Priority": "2"},
        {"EventID": "EV-D", "InstallDate": "2026-12-15", "Status": "Planned", "Priority": "3"}],
    "Demand": [
        {"DemandID": "D-01", "EventID": "EV-A", "PartID": "PART-001", "Qty": "10", "NeedDate": "2026-12-09", "IsRequired": "Y"},
        {"DemandID": "D-02", "EventID": "EV-B", "PartID": "PART-001", "Qty": "10", "NeedDate": "2026-12-11", "IsRequired": "Y"},
        {"DemandID": "D-03", "EventID": "EV-C", "PartID": "PART-002", "Qty": "6", "NeedDate": "2026-12-13", "IsRequired": "Y"},
        {"DemandID": "D-04", "EventID": "EV-D", "PartID": "PART-003", "Qty": "5", "NeedDate": "2026-12-14", "IsRequired": "Y"}],
    "Inventory": [
        {"PartID": p, "CenterID": c, "OnHandQty": o, "ReserveQty": r, "SnapshotDate": "2026-12-07"}
        for p, c, o, r in [("PART-001", "CEN-P", "15", "0"), ("PART-001", "CEN-S", "7", "2"),
                           ("PART-002", "CEN-P", "4", "0"), ("PART-003", "CEN-P", "20", "0")]],
    "Inbound": [
        {"InboundID": "IB-001", "PartID": "PART-001", "CenterID": "CEN-P", "OpenQty": "5",
         "ETA": "2026-12-14", "EtaStatus": "확정", "Status": "Open"}],
    "Returns": [
        {"ReturnID": "RET-001", "PartID": "PART-002", "CenterID": "CEN-P", "Qty": "2",
         "DueDate": "2026-12-10", "InspectionStatus": "Pending"}],
    "CycleCount": [  # CC-2·CC-3 CountDate는 가정값
        {"CountID": i, "PartID": p, "CenterID": "CEN-P", "CountDate": "2026-12-06", "BookQty": b, "CountQty": c}
        for i, p, b, c in [("CC-1", "PART-001", "15", "15"), ("CC-2", "PART-002", "4", "3"),
                           ("CC-3", "PART-003", "20", "20")]],
    "ResponseOptions": [
        {"OptionID": "OPT-T", "EventID": "EV-B", "PartID": "PART-001", "OptionType": "Transfer",
         "SourceCenterID": "CEN-S", "Qty": "5", "ETA": "2026-12-10", "EtaStatus": "확정",
         "ShipDate": "2026-12-09", "TransportMode": "Ground", "TransitDays": "1", "CustomsDays": "0",
         "AddCost": "35", "Status": "Proposed"},
        {"OptionID": "OPT-E", "EventID": "EV-B", "PartID": "PART-001", "OptionType": "Expedite",
         "Qty": "5", "ETA": "2026-12-11", "EtaStatus": "확정", "ShipDate": "2026-12-08",
         "TransportMode": "Air", "Incoterm": "DAP", "TransitDays": "2", "CustomsDays": "1",
         "AddCost": "120", "Status": "Proposed"},
        {"OptionID": "OPT-R", "EventID": "EV-B", "PartID": "PART-001", "OptionType": "Reschedule",
         "Qty": "0", "AddCost": "80", "RevisedNeedDate": "2026-12-14", "RevisedInstallDate": "2026-12-15",
         "Status": "Proposed"}],
    "ColumnMap": [], "ValueMap": [],
}

# ---- 계약서 9.2 상태 패치: 단일 원천은 verify/states.json (이슈 #12). 형식: 상태 -> [표, 행 키, 열, 새 값] 목록.
# 키 열은 PK 첫 열(Settings는 Key), 값 열은 Settings만 Value. apply_state.ps1(워크북 패치)도 같은 파일을 읽는다 ----
_O = "ResponseOptions"
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "states.json"), encoding="utf-8") as _f:
    STATE_PATCHES = {s: [tuple(p) for p in v] for s, v in json.load(_f).items()}


def apply_patch(tables, patch):
    """패치 목록을 적용한 새 표 묶음을 돌려준다. 대상 행이 없으면 KeyError."""
    out = copy.deepcopy(tables)
    for table, key, col, val in patch:
        kc = PK[table][0]
        hit = [r for r in out[table] if r[kc] == key]
        if not hit:
            raise KeyError("%s.%s=%s 없음" % (table, kc, key))
        hit[0][col] = val
    return out


def build_golden(state):
    return apply_patch(GOLDEN_BASE, STATE_PATCHES[state])


# ---- 대체 스키마 (가정값: 열 이름·코드) ----
_COL_EXPLICIT = {("Events", "EventID"): "ProjectNo", ("Demand", "PartID"): "MaterialNo",
                 ("Inventory", "OnHandQty"): "StockQty"}
ALT_CODES = {  # (표, 열): {표준 값: 원천 코드(대문자)}
    ("Events", "Status"): {"Planned": "PLN", "Confirmed": "CNF", "Done": "DON", "Cancelled": "CAN"},
    ("Demand", "IsRequired"): {"Y": "1", "N": "0"},
    ("Inbound", "Status"): {"Open": "OPN", "Received": "RCV"},
    ("Inbound", "EtaStatus"): {"확정": "CFM", "미확정": "UNC", "지연이력": "DLY"},
    ("Returns", "InspectionStatus"): {"Pending": "PND", "Passed": "PAS", "Failed": "FAL"},
    ("ResponseOptions", "OptionType"): {"Transfer": "TRF", "Expedite": "EXP", "Reschedule": "RSC"},
    ("ResponseOptions", "EtaStatus"): {"확정": "CFM", "미확정": "UNC", "지연이력": "DLY"},
    ("ResponseOptions", "Status"): {"Proposed": "PRP", "Selected": "SEL", "Shipped": "SHP",
                                    "Received": "RCV", "Rejected": "REJ", "Cancelled": "CAN"},
}
DATA_TABLES = ["Settings", "Events", "Demand", "Inventory", "Inbound", "Returns", "CycleCount",
               "ResponseOptions"]


def _src_col(table, col):
    return _COL_EXPLICIT.get((table, col), "SRC_" + col.upper())


def build_alt(state="S0"):
    base = build_golden(state)
    out = {}
    for t in DATA_TABLES:
        out[t] = [{_src_col(t, c): ALT_CODES.get((t, c), {}).get(r.get(c, ""), r.get(c, ""))
                   for c in COLUMNS[t]} for r in base[t]]
    out["ColumnMap"] = [{"TableName": t, "StandardColumn": c, "SourceColumn": _src_col(t, c)}
                        for t in DATA_TABLES for c in COLUMNS[t]]
    out["ValueMap"] = [{"TableName": t, "Column": c, "SourceValue": s, "StandardValue": std}
                       for (t, c), m in ALT_CODES.items() for std, s in m.items()]
    return out


# ---- 무작위 데이터 (가정값 전부; 정답은 만들지 않는다) ----
def _d(base, n):
    return (dt.date.fromisoformat(base) + dt.timedelta(days=n)).isoformat()


def build_random(seed):
    rng = random.Random(seed)
    asof = "2026-12-07"
    parts = ["PART-%03d" % i for i in range(1, 11)]
    centers = ["CEN-P", "CEN-S", "CEN-T"]
    t = copy.deepcopy(GOLDEN_BASE)  # Settings는 골든 값 그대로
    t["Events"] = [{"EventID": "EV-%02d" % (i + 1), "EventName": "Install %d" % (i + 1),
                    "InstallDate": _d(asof, rng.randint(3, 13)), "Status": rng.choice(["Planned", "Confirmed"]),
                    "Priority": str(p)}
                   for i, p in enumerate([1, 1, rng.randint(1, 3), rng.randint(1, 4)])]  # EV-01·02 동률
    p1, p2, p3, p4, x1, x2 = rng.sample(parts, 6)
    nd0 = _d(asof, rng.randint(2, 6))  # EV-01·02 같은 필요일 -> 정렬 동률
    nd3, nd4 = _d(asof, rng.randint(2, 9)), _d(asof, rng.randint(2, 9))
    inv = [{"PartID": p, "CenterID": c, "OnHandQty": str(rng.randint(0, 30)), "ReserveQty": "0",
            "SnapshotDate": asof} for p in parts for c in centers]
    for r in inv:
        if r["CenterID"] != PRIMARY:
            r["ReserveQty"] = str(rng.randint(0, min(3, int(r["OnHandQty"]))))
    t["Inventory"] = inv
    onhand_p1 = next(int(r["OnHandQty"]) for r in inv if r["PartID"] == p1 and r["CenterID"] == PRIMARY)
    short = rng.randint(2, 8)  # 부족분 >= 2 이어야 sh-1 >= 1
    onhand_p3 = next(int(r["OnHandQty"]) for r in inv if r["PartID"] == p3 and r["CenterID"] == PRIMARY)
    # EV-03/p3 부족분을 2로 고정(#13): 선택된 Expedite OPT-05(수량 5)가 부족분을 넘겨 "활성 안 초과 충족"(Q05, 배정 min)이 생긴다.
    # randint는 값을 쓰지 않아도 호출해 난수열(다른 값)을 그대로 둔다.
    dem = [("EV-01", p1, onhand_p1 + short, nd0), ("EV-02", p2, rng.randint(1, 15), nd0),
           ("EV-03", p3, rng.randint(1, 15) and onhand_p3 + 2, nd3), ("EV-04", p4, rng.randint(1, 15), nd4),
           ("EV-03", x1, rng.randint(1, 15), nd3), ("EV-04", x2, rng.randint(1, 15), nd4)]
    t["Demand"] = [{"DemandID": "D-%02d" % (i + 1), "EventID": e, "PartID": p, "Qty": str(q),
                    "NeedDate": n, "IsRequired": "Y"} for i, (e, p, q, n) in enumerate(dem)]
    ib = []
    for i in range(6):
        ib.append({"InboundID": "IB-%03d" % (i + 1), "PartID": rng.choice(parts), "CenterID": rng.choice(centers),
                   "OpenQty": str(rng.randint(1, 12)), "ETA": _d(asof, rng.randint(1, 10)),
                   "EtaStatus": rng.choice(["확정", "미확정", "지연이력"]), "Status": "Open"})
    # ETA 공란: 주창고 + 수요 있는 자재(p1)의 부족분만큼, 다른 p1 로트는 없게 해 MissingEtaQty가 실제로 계산에 들어가게 한다(#13)
    ib[0].update(PartID=p1, CenterID=PRIMARY, OpenQty=str(short), ETA="", EtaStatus="미확정")
    for r in ib[1:5]:
        if r["PartID"] == p1:
            r["PartID"] = p4
    ib[1].update(PartID=p3, CenterID=PRIMARY, ETA=nd3, EtaStatus="확정")  # 필요일 == ETA
    ib[5].update(Status="Received", ReceivedQty=ib[5]["OpenQty"], ReceivedDate=_d(asof, -2))
    t["Inbound"] = ib
    t["Returns"] = []
    for i in range(3):
        st = rng.choice(["Pending", "Passed", "Failed"])
        t["Returns"].append({"ReturnID": "RET-%03d" % (i + 1), "PartID": rng.choice(parts), "CenterID": PRIMARY,
                             "Qty": str(rng.randint(1, 5)), "DueDate": _d(asof, rng.randint(-2, 5)),
                             "InspectionStatus": st, "PassedDate": _d(asof, -1) if st == "Passed" else ""})
    t["CycleCount"] = []
    for i, p in enumerate(parts):
        book = next(int(r["OnHandQty"]) for r in inv if r["PartID"] == p and r["CenterID"] == PRIMARY)
        t["CycleCount"].append({"CountID": "CC-%02d" % (i + 1), "PartID": p, "CenterID": PRIMARY,
                                "CountDate": _d(asof, -1), "BookQty": str(book),
                                "CountQty": str(max(0, book - rng.choice([0, 0, 1, 2])))})
    base = {"EventID": "EV-01", "PartID": p1, "Status": "Proposed", "EtaStatus": "확정"}
    t["ResponseOptions"] = [
        dict(base, OptionID="OPT-01", OptionType="Transfer", SourceCenterID="CEN-S", Qty=str(short - 1),
             ETA=_d(asof, 3), ShipDate=_d(asof, 2), TransportMode="Ground", TransitDays="1", CustomsDays="0",
             AddCost=str(rng.randint(10, 60))),  # 부분 수량
        dict(base, OptionID="OPT-02", OptionType="Expedite", Qty=str(short + 1), ETA=_d(asof, 4),
             ShipDate=_d(asof, 1), TransportMode="Air", Incoterm="DAP", TransitDays="2", CustomsDays="1",
             AddCost=str(rng.randint(80, 200))),  # 초과 충족
        dict(base, OptionID="OPT-03", OptionType="Reschedule", Qty="0", EtaStatus="", AddCost=str(rng.randint(30, 120)),
             RevisedNeedDate=_d(nd0, 5), RevisedInstallDate=_d(nd0, 6))]
    # spec_calc의 다른 규칙을 흔드는 구조적 경계(모든 seed에 항상 있다)
    avail = {(r["PartID"], r["CenterID"]): int(r["OnHandQty"]) - int(r["ReserveQty"]) for r in inv}
    ex = dict(Status="Selected", EtaStatus="확정", TransportMode="Air", Incoterm="DAP", TransitDays="2",
              CustomsDays="1", ETA=_d(asof, 5), ShipDate=_d(asof, 2))
    t["ResponseOptions"] += [
        # Q04: 선택된 이관 수량이 출발 센터 이관 가능량보다 2 많다
        dict(ex, OptionID="OPT-04", EventID="EV-02", PartID=p2, OptionType="Transfer", SourceCenterID="CEN-T",
             Qty=str(avail[(p2, "CEN-T")] + 2), AddCost="20", TransportMode="Ground"),
        # Q06: 같은 (이벤트, 자재)에 같은 계열(Expedite) 활성 2건
        dict(ex, OptionID="OPT-05", EventID="EV-03", PartID=p3, OptionType="Expedite", Qty="5", AddCost="90"),
        dict(ex, OptionID="OPT-06", EventID="EV-03", PartID=p3, OptionType="Expedite", Qty="2", AddCost="95"),
        # Received 이관(재고 풀로 들어가는 안)
        dict(ex, OptionID="OPT-07", EventID="EV-04", PartID=p4, OptionType="Transfer", SourceCenterID="CEN-S",
             Qty="1", AddCost="15", Status="Received", ReceivedDate=_d(asof, -1), ETA=_d(asof, -1),
             ShipDate=_d(asof, -2), TransportMode="Ground"),
        # 활성 Reschedule
        dict(OptionID="OPT-08", EventID="EV-04", PartID=p4, OptionType="Reschedule", Qty="0", AddCost="40",
             RevisedNeedDate=_d(nd4, 4), RevisedInstallDate=_d(nd4, 5), Status="Selected")]
    return t


def build_big(n, seed=1):
    """성능 측정용 큰 입력(#13). 수요 n줄(이벤트 n//4, 자재 n//2, 센터 3), 입고 n//2, 반납 n//10, 대응안 n//10.
    가정값 전부이며 정답은 만들지 않는다. 표준 스키마, Settings는 골든 값."""
    assert n >= 8
    rng = random.Random(seed)
    asof = "2026-12-07"
    ne, npart = max(4, n // 4), max(8, n // 2)
    parts = ["PART-%04d" % i for i in range(1, npart + 1)]
    centers = ["CEN-P", "CEN-S", "CEN-T"]
    t = copy.deepcopy(GOLDEN_BASE)
    t["Events"] = [{"EventID": "EV-%04d" % (i + 1), "EventName": "Install %d" % (i + 1),
                    "InstallDate": _d(asof, rng.randint(3, 30)), "Status": rng.choice(["Planned", "Confirmed"]),
                    "Priority": str(rng.randint(1, 4))} for i in range(ne)]
    pairs = set()
    while len(pairs) < n:  # (이벤트, 자재) 유일(같은 쌍 2줄이면 Q08)
        pairs.add((rng.randint(1, ne), rng.randint(1, npart)))
    t["Demand"] = [{"DemandID": "D-%05d" % (i + 1), "EventID": "EV-%04d" % e, "PartID": parts[p - 1],
                    "Qty": str(rng.randint(1, 15)), "NeedDate": _d(asof, rng.randint(2, 20)), "IsRequired": "Y"}
                   for i, (e, p) in enumerate(sorted(pairs))]
    t["Inventory"] = [{"PartID": p, "CenterID": c, "OnHandQty": str(rng.randint(0, 6)), "ReserveQty": "0",
                       "SnapshotDate": asof} for p in parts for c in centers]
    t["Inbound"] = [{"InboundID": "IB-%05d" % (i + 1), "PartID": rng.choice(parts),
                     "CenterID": PRIMARY if rng.random() < 0.8 else rng.choice(centers[1:]),
                     "OpenQty": str(rng.randint(1, 12)), "ETA": "" if rng.random() < 0.05 else _d(asof, rng.randint(1, 25)),
                     "EtaStatus": "미확정", "Status": "Open"} for i in range(n // 2)]
    t["Returns"] = [{"ReturnID": "RET-%05d" % (i + 1), "PartID": rng.choice(parts), "CenterID": PRIMARY,
                     "Qty": str(rng.randint(1, 5)), "DueDate": _d(asof, rng.randint(-2, 8)),
                     "InspectionStatus": "Pending"} for i in range(n // 10)]
    t["CycleCount"] = [{"CountID": "CC-%05d" % (i + 1), "PartID": p, "CenterID": PRIMARY, "CountDate": _d(asof, -1),
                        "BookQty": "1", "CountQty": "1"} for i, p in enumerate(parts)]
    dl = sorted(t["Demand"], key=lambda r: r["DemandID"])
    t["ResponseOptions"] = [
        {"OptionID": "OPT-%05d" % (i + 1), "EventID": d["EventID"], "PartID": d["PartID"], "OptionType": "Expedite",
         "Qty": str(rng.randint(1, 10)), "ETA": _d(asof, rng.randint(2, 15)), "EtaStatus": "확정",
         "ShipDate": _d(asof, 1), "TransportMode": "Air", "TransitDays": "2", "CustomsDays": "1",
         "AddCost": str(rng.randint(50, 200)), "Status": "Proposed"}
        for i, d in enumerate(rng.sample(dl, n // 10))]
    return t


# ---- 자체 점검과 쓰기 ----
def check(tables):
    """열 이름·허용 값·PK 유일·정수·날짜 형식을 assert로 점검한다."""
    for t, cols in COLUMNS.items():
        rows = tables[t]
        for r in rows:
            assert set(r) <= set(cols), "%s 알 수 없는 열 %s" % (t, set(r) - set(cols))
            for c in cols:
                v = r.get(c, "")
                assert isinstance(v, str), "%s.%s 문자열 아님" % (t, c)
                if (t + "." + c) in ALLOWED:
                    assert v in ALLOWED[t + "." + c], "%s.%s 허용 밖 %r" % (t, c, v)
                if c in INT_COLS.get(t, []) and v != "":
                    assert re.fullmatch(r"-?\d+", v), "%s.%s 정수 아님 %r" % (t, c, v)
                if (c.endswith("Date") or c == "ETA") and v != "":
                    assert DATE_RE.match(v), "%s.%s 날짜 형식 %r" % (t, c, v)
                    try:
                        dt.date.fromisoformat(v)
                    except ValueError:
                        raise AssertionError("%s.%s 없는 날짜 %r" % (t, c, v))
        keys = [tuple(r.get(k, "") for k in PK[t]) for r in rows]
        assert len(keys) == len(set(keys)), "%s PK 중복" % t


def write_tables(tables, folder, columns=COLUMNS):
    """columns: 표별 헤더(행 dict의 키와 같은 이름). 대체 스키마는 원천 열 이름을 넘긴다."""
    os.makedirs(folder, exist_ok=True)
    for t, cols in columns.items():
        with open(os.path.join(folder, t + ".csv"), "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(cols)
            for r in tables[t]:
                w.writerow([r.get(c, "") for c in cols])


def gen_golden(out):
    for s in STATE_PATCHES:
        tb = build_golden(s)
        check(tb)
        write_tables(tb, os.path.join(out, s))


def gen_alt(out, state="S0"):
    # state: 골든 상태를 대체 스키마로 바꿔 쓴다(#13, 통합문서 ALT 10상태). 대체 코드는 표준 허용 값과 달라 check 대상이 아님. 헤더는 원천 열 이름(ColumnMap.SourceColumn)
    cols = {t: [_src_col(t, c) for c in COLUMNS[t]] for t in DATA_TABLES}
    cols["ColumnMap"], cols["ValueMap"] = COLUMNS["ColumnMap"], COLUMNS["ValueMap"]
    write_tables(build_alt(state), out, cols)


def gen_big(n, seed, out):
    tb = build_big(n, seed)
    check(tb)
    write_tables(tb, out)


def gen_random(seed, out):
    tb = build_random(seed)
    check(tb)
    write_tables(tb, out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["golden", "alt", "random", "big", "all"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--state", default="S0", help="alt: 골든 상태 S0~S8(대체 스키마로 쓴다)")
    ap.add_argument("--rows", type=int, default=300, help="big: 수요 줄 수")
    a = ap.parse_args(argv)
    if a.cmd == "golden":
        gen_golden(a.out)
    elif a.cmd == "alt":
        gen_alt(a.out, a.state)
    elif a.cmd == "big":
        gen_big(a.rows, a.seed, a.out)
    elif a.cmd == "random":
        gen_random(a.seed, a.out)
    else:
        gen_golden(os.path.join(a.out, "golden"))
        gen_alt(os.path.join(a.out, "alt"))
        for s in range(1, 11):
            gen_random(s, os.path.join(a.out, "random", "seed%d" % s))
    return 0


if __name__ == "__main__":
    sys.exit(main())
