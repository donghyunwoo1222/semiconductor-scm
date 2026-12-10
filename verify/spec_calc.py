"""독립 검증기: 설계 계약서(docs/P0_설계계약서.md)만 보고 만든 명세 계산기. 표준 라이브러리만 쓴다.

실행: python -I verify/spec_calc.py <입력폴더> <출력폴더>
종료 코드: 0 정상, 1 불변식 위반, 2 입력 오류(파일/필수 열/Settings 오류, 인자 오류, 예상 밖 예외). 2이면 이전 출력 파일을 지운다.
조항 번호(5.x, 6.x, 8장)는 계약서의 것이다. 계약서가 모호해 고른 해석은 verify/README_spec_calc.md.
"""
import csv
import datetime as dt
import os
import re
import sys
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

# ---------------------------------------------------------------- 스키마 (5장)
SCHEMA = {  # 표: (전체 열, 필수 열)
    "Events": ("EventID EventName InstallDate Status Priority", "EventID InstallDate Status Priority"),
    "Demand": ("DemandID EventID PartID Qty NeedDate IsRequired", "DemandID EventID PartID Qty NeedDate IsRequired"),
    "Inventory": ("PartID CenterID OnHandQty ReserveQty SnapshotDate", "PartID CenterID OnHandQty SnapshotDate"),
    "Inbound": ("InboundID PartID CenterID OpenQty ReceivedQty ETA EtaStatus Status ReceivedDate TransportMode "
                "Incoterm TransitDays CustomsDays ShipDate", "InboundID PartID CenterID OpenQty Status"),
    "Returns": ("ReturnID PartID CenterID Qty DueDate InspectionStatus PassedDate",
                "ReturnID PartID CenterID Qty InspectionStatus"),
    "CycleCount": ("CountID PartID CenterID CountDate BookQty CountQty", "CountID PartID CenterID CountDate BookQty CountQty"),
    "ResponseOptions": ("OptionID EventID PartID OptionType SourceCenterID Qty ETA EtaStatus ShipDate TransportMode "
                        "Incoterm TransitDays CustomsDays AddCost RevisedNeedDate RevisedInstallDate ReceivedDate "
                        "Owner ConfirmBy Status", "OptionID EventID PartID OptionType Qty AddCost Status"),
    "Settings": ("Key Value Note", "Key Value"),
    "ColumnMap": ("TableName StandardColumn SourceColumn", "TableName StandardColumn SourceColumn"),
    "ValueMap": ("TableName Column SourceValue StandardValue", "TableName Column SourceValue StandardValue"),
}
SCHEMA = {k: (v[0].split(), v[1].split()) for k, v in SCHEMA.items()}
OPTIONAL_FILES = ("ColumnMap", "ValueMap")

OUT_COLS = {
    "Allocation": "PartID DemandID EventID Stage SupplyType SupplyID AllocQty SupplyEta OnTime",
    "LineStatus": "DemandID EventID PartID Qty EffectiveNeedDate CurrentQty OnTimeQty MissingEtaQty FillCurrent "
                  "FillOnTime LineStatus DataIncomplete ShortQty DaysToNeed SpareOtherCenters NextAction",
    "EventStatus": "EventID ReadinessCurrent ReadinessOnTime EventStatus",
    "ResidualSupply": "SupplyType SupplyID PartID TotalQty AllocatedQty ResidualQty",
    "OptionCompare": "OptionID EventID PartID OptionType CoversShortfall DelayDays MarginDays AddCost TotalCost Badge ShipBy "
                     "LowestCost",
    "Breakeven": "OptionLow OptionHigh PerDay Note",
    "Kpi": "Metric Scope Value",
    "DQ_Issues": "RuleID Severity TableName RowKey Detail",
}
OUT_COLS = {k: v.split() for k, v in OUT_COLS.items()}
SORT_KEYS = {"Allocation": ("DemandID", "Stage", "SupplyID"), "LineStatus": ("DemandID",), "EventStatus": ("EventID",),
             "ResidualSupply": ("SupplyType", "SupplyID"), "OptionCompare": ("OptionID",),
             "Breakeven": ("OptionLow", "OptionHigh"), "Kpi": ("Metric", "Scope"), "DQ_Issues": ("RuleID", "RowKey")}

EV_STATUS = {"PLANNED": "Planned", "CONFIRMED": "Confirmed", "DONE": "Done", "CANCELLED": "Cancelled"}
IB_STATUS = {"OPEN": "Open", "RECEIVED": "Received"}
RET_STATUS = {"PENDING": "Pending", "PASSED": "Passed", "FAILED": "Failed"}
YN = {"Y": "Y", "N": "N"}
ETA_STATUS = {"확정": "확정", "미확정": "미확정", "지연이력": "지연이력"}
OPT_TYPE = {"TRANSFER": "Transfer", "EXPEDITE": "Expedite", "RESCHEDULE": "Reschedule"}
OPT_STATUS = {k.upper(): k for k in ("Proposed", "Selected", "Shipped", "Received", "Rejected", "Cancelled")}
SEVERITY = {"Q01": "경고", "Q02": "경고", "Q04": "오류", "Q05": "경고", "Q06": "오류", "Q07": "경고", "Q08": "오류",
            "Q09": "경고", "Q10": "경고", "I01": "정보", "I02": "정보"}
RANK = {"정상": 0, "비필수 부족": 1, "확인 필요": 2, "위험": 3}
ACTIVE_DELIVERY = ("Selected", "Shipped", "Received")  # 6.6 활성 상태
ZERO = Decimal(0)


class InputError(Exception):
    pass


# ---------------------------------------------------------------- 파싱 도구
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$", re.ASCII)
_INT = re.compile(r"^[+-]?\d+$", re.ASCII)
_DEC = re.compile(r"^[+-]?\d+(\.\d+)?$", re.ASCII)


def parse_date(s):
    if not _DATE.match(s):
        raise ValueError(s)
    return dt.date(int(s[:4]), int(s[5:7]), int(s[8:]))


class Ctx:
    """한 행의 값을 읽고 오류를 모은다. 오류가 하나라도 있으면 그 행은 Q08 격리."""

    def __init__(self, row):
        self.row, self.err = row, []

    def txt(self, c, req=False, up=False):
        v = (self.row.get(c) or "").strip()
        if v == "":
            if req:
                self.err.append(f"{c} 공란")
            return None
        return v.upper() if up else v

    def _num(self, c, req, rx, conv, kind, lo):
        v = self.txt(c, req)
        if v is None:
            return None
        if not rx.match(v):
            self.err.append(f"{c} {kind} 형식 오류: {v}")
            return None
        n = conv(v)
        if lo is not None and n < lo:
            self.err.append(f"{c} {lo} 미만: {v}")
        return n

    def int_(self, c, req=False, lo=None):
        return self._num(c, req, _INT, int, "정수", lo)

    def dec(self, c, req=False, lo=None):
        return self._num(c, req, _DEC, Decimal, "숫자", lo)

    def date(self, c, req=False):
        v = self.txt(c, req)
        if v is None:
            return None
        try:
            return parse_date(v)
        except ValueError:
            self.err.append(f"{c} 날짜 형식 오류: {v}")
            return None

    def enum(self, c, allowed, req=True):
        v = self.txt(c, req, up=True)
        if v is None:
            return None
        if v not in allowed:
            self.err.append(f"{c} 허용되지 않는 값: {v}")
            return None
        return allowed[v]


# ---------------------------------------------------------------- 로더
def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    if not rows:
        raise InputError(f"빈 파일: {path}")
    head = [h.strip() for h in rows[0]]
    body = [dict(zip(head, r + [""] * (len(head) - len(r)))) for r in rows[1:] if any(x.strip() for x in r)]
    return head, body


def norm(h):
    return h.strip().casefold()


def canon(head, rows, cols, rename=None):
    """원천 헤더를 표준 열 이름으로 바꾼다(7장 결정 7): 앞뒤 공백·대소문자 무시.
    rename = {표준열: 원천열}(ColumnMap). 표준 열이 이미 있으면 매핑하지 않는다."""
    std = {norm(c): c for c in cols}
    present = {norm(h) for h in head}
    via = {norm(r): std.get(norm(s), s.strip()) for s, r in (rename or {}).items()
           if norm(s) not in present and norm(r) in present}
    ren = {h: via.get(norm(h)) or std.get(norm(h), h) for h in head}
    return list(ren.values()), [{ren.get(k, k): v for k, v in r.items()} for r in rows]


def load_raw(folder):
    """표별 (행 목록). ColumnMap으로 열 이름을, ValueMap으로 값을 표준으로 바꾼다.
    tables["_i02"]: 원천에 통째로 없는 선택 열 (표, 열) 목록(8장 I02)."""
    raw = {}
    for name, (cols, req) in SCHEMA.items():
        path = os.path.join(folder, name + ".csv")
        if not os.path.isfile(path):
            if name in OPTIONAL_FILES:
                raw[name] = ([], [])
                continue
            raise InputError(f"파일 없음: {path}")
        raw[name] = read_csv(path)
    for name in OPTIONAL_FILES:
        if os.path.isfile(os.path.join(folder, name + ".csv")):
            head, rows = canon(*raw[name], SCHEMA[name][0])
            raw[name] = (head, rows)
            miss = [c for c in SCHEMA[name][1] if c not in head]
            if miss:
                raise InputError(f"{name}.csv 필수 열 없음: {miss}")
    colmap = defaultdict(dict)
    for r in raw["ColumnMap"][1]:
        colmap[r["TableName"].strip().upper()][r["StandardColumn"].strip()] = r["SourceColumn"].strip()
    valmap = defaultdict(dict)
    for r in raw["ValueMap"][1]:
        valmap[(r["TableName"].strip().upper(), norm(r["Column"]))][r["SourceValue"].strip().upper()] =             r["StandardValue"].strip()
    tables, i02 = {}, []
    for name, (cols, req) in SCHEMA.items():
        if name in OPTIONAL_FILES:
            continue
        head, rows = canon(*raw[name], cols, colmap.get(name.upper(), {}))
        miss = [c for c in req if c not in head]
        if miss:
            raise InputError(f"{name}.csv 필수 열 없음: {miss}")
        i02 += [(name, c) for c in cols if c not in head]  # 필수 열은 위에서 걸렸으니 남는 것은 선택 열
        for r in rows:
            r["_unmapped"] = []
        for (t, ncol), m in valmap.items():
            col = next((h for h in head if norm(h) == ncol), None)
            if t != name.upper() or col is None:
                continue
            for r in rows:
                v = (r.get(col) or "").strip()
                if v == "":
                    continue
                if v.upper() in m:
                    r[col] = m[v.upper()]
                else:
                    r["_unmapped"].append(f"{col} 값 매핑 없음: {v}")
        tables[name] = rows
    tables["_i02"] = i02
    return tables


def parse_settings(rows):
    kv = {}
    for r in rows:
        k = (r.get("Key") or "").strip().upper()
        if k in kv:
            raise InputError(f"Settings 키 중복: {k}")
        kv[k] = (r.get("Value") or "").strip()

    def need(k):
        if kv.get(k.upper(), "") == "":
            raise InputError(f"Settings 키 없음/공란: {k}")
        return kv[k.upper()]

    def num(k, rx, conv):  # int()/Decimal()은 "1_0"·"NaN"을 받으므로 정규식으로 먼저 거른다. 음수 불가
        v = need(k)
        if not rx.match(v) or conv(v) < 0:
            raise InputError(f"Settings {k}는 0 이상의 숫자 표기여야 함: {v}")
        return conv(v)

    try:
        S = dict(AsOfDate=parse_date(need("AsOfDate")), PrimaryCenter=need("PrimaryCenter").upper(),
                 PriorityOrder=need("PriorityOrder").capitalize(), BufferDays=num("BufferDays", _INT, int),
                 DelayCostPerDay=num("DelayCostPerDay", _DEC, Decimal), CostUnit=need("CostUnit"),
                 ToleranceQty=num("ToleranceQty", _INT, int), InboundPolicy=need("InboundPolicy"),
                 DefaultSnapshotDate=parse_date(need("DefaultSnapshotDate")))
    except ValueError as e:  # 존재하지 않는 날짜(2026-02-30) 포함
        raise InputError(f"Settings 값 형식 오류: {e}")
    if S["PriorityOrder"] not in ("Asc", "Desc"):
        raise InputError("PriorityOrder는 Asc/Desc")
    if S["InboundPolicy"].capitalize() != "Sequential":
        raise InputError("InboundPolicy는 Sequential만 지원")
    return S


# ---------------------------------------------------------------- 품질 이슈 수집
class DQ:
    def __init__(self):
        self.d = {}
        self.refs = []  # (EventID|None, PartID|None): Q08 격리 행마다 하나. 자재 또는 이벤트가 같은 줄이 DataIncomplete=Y

    def add(self, rule, table, key, detail):
        k = (rule, key)
        if k not in self.d:
            self.d[k] = [SEVERITY[rule], table, []]
        if detail not in self.d[k][2]:
            self.d[k][2].append(detail)

    def rows(self):
        return [dict(RuleID=r, Severity=v[0], TableName=v[1], RowKey=k, Detail="; ".join(v[2]))
                for (r, k), v in sorted(self.d.items())]


# ---------------------------------------------------------------- 표별 파서 (5장)
def p_events(c):
    return dict(EventID=c.txt("EventID", True, True), InstallDate=c.date("InstallDate", True),
                Status=c.enum("Status", EV_STATUS), Priority=c.int_("Priority"))


def p_demand(c):
    return dict(DemandID=c.txt("DemandID", True, True), EventID=c.txt("EventID", True, True),
                PartID=c.txt("PartID", True, True), Qty=c.int_("Qty", True, 1), NeedDate=c.date("NeedDate", True),
                IsRequired=c.enum("IsRequired", YN))


def p_inventory(c):
    return dict(PartID=c.txt("PartID", True, True), CenterID=c.txt("CenterID", True, True),
                OnHand=c.int_("OnHandQty", True), Reserve=c.int_("ReserveQty") or 0,
                SnapshotDate=c.date("SnapshotDate", True))


def derive_eta(c, d):
    """5장 6항: ETA 공란 + ShipDate·TransitDays·CustomsDays 모두 있으면 ETA 파생(Q01 없음)."""
    d["EtaSource"] = "Given" if d["ETA"] else None
    if d["ETA"] is None and None not in (d["ShipDate"], d["TransitDays"], d["CustomsDays"]):
        d["ETA"] = d["ShipDate"] + dt.timedelta(days=d["TransitDays"] + d["CustomsDays"])
        d["EtaSource"], d["EtaStatus"] = "Derived", "미확정"


def p_inbound(c):
    d = dict(InboundID=c.txt("InboundID", True, True), PartID=c.txt("PartID", True, True),
             CenterID=c.txt("CenterID", True, True), OpenQty=c.int_("OpenQty", True, 0),
             ReceivedQty=c.int_("ReceivedQty", False, 0), ETA=c.date("ETA"),
             EtaStatus=c.enum("EtaStatus", ETA_STATUS, False), Status=c.enum("Status", IB_STATUS),
             ReceivedDate=c.date("ReceivedDate"), TransitDays=c.int_("TransitDays", False, 0),
             CustomsDays=c.int_("CustomsDays", False, 0), ShipDate=c.date("ShipDate"))
    rq, st = d["ReceivedQty"] or 0, d["Status"]
    d["ReceivedQty"] = rq
    if rq > 0 and d["ReceivedDate"] is None:  # 8장 Q08: Open이든 Received든 수량만 있고 일자가 없으면 행 전체 격리
        c.err.append("ReceivedQty가 있는데 ReceivedDate 공란")
    if st == "Received" and d["ReceivedDate"] is None:
        c.err.append("Received인데 ReceivedDate 공란")
    if st == "Received" and rq == 0:
        c.err.append("Received인데 ReceivedQty 공란 또는 0")
    derive_eta(c, d)
    return d


def p_returns(c):
    d = dict(ReturnID=c.txt("ReturnID", True, True), PartID=c.txt("PartID", True, True),
             CenterID=c.txt("CenterID", True, True), Qty=c.int_("Qty", True, 1), DueDate=c.date("DueDate"),
             Status=c.enum("InspectionStatus", RET_STATUS), PassedDate=c.date("PassedDate"))
    if d["Status"] == "Passed" and d["PassedDate"] is None:
        c.err.append("Passed인데 PassedDate 공란")
    return d


def p_cycle(c):
    return dict(CountID=c.txt("CountID", True, True), PartID=c.txt("PartID", True, True),
                CenterID=c.txt("CenterID", True, True), CountDate=c.date("CountDate", True),
                Book=c.int_("BookQty", True), Count=c.int_("CountQty", True))


def p_options(c):
    d = dict(OptionID=c.txt("OptionID", True, True), EventID=c.txt("EventID", True, True),
             PartID=c.txt("PartID", True, True), Type=c.enum("OptionType", OPT_TYPE),
             Source=c.txt("SourceCenterID", False, True), Qty=c.int_("Qty", True, 0), ETA=c.date("ETA"),
             EtaStatus=c.enum("EtaStatus", ETA_STATUS, False), ShipDate=c.date("ShipDate"),
             TransitDays=c.int_("TransitDays", False, 0), CustomsDays=c.int_("CustomsDays", False, 0),
             AddCost=c.dec("AddCost", True, 0), RevisedNeedDate=c.date("RevisedNeedDate"),
             RevisedInstallDate=c.date("RevisedInstallDate"), ReceivedDate=c.date("ReceivedDate"),
             Status=c.enum("Status", OPT_STATUS))
    t, st = d["Type"], d["Status"]
    if t in ("Transfer", "Expedite"):
        if d["Qty"] is not None and d["Qty"] < 1:
            c.err.append("Qty 1 미만")
        if t == "Transfer" and d["Source"] is None:
            c.err.append("Transfer인데 SourceCenterID 공란")
        if st == "Received" and d["ReceivedDate"] is None:
            c.err.append("Received인데 ReceivedDate 공란")
        derive_eta(c, d)
    elif t == "Reschedule":
        if st in ("Shipped", "Received"):
            c.err.append(f"Reschedule에 허용되지 않는 상태: {st}")
        if st == "Selected" and d["RevisedNeedDate"] is None:
            c.err.append("Selected Reschedule인데 RevisedNeedDate 공란")
        d["ETA"] = None
    return d


def p_none(c):
    return {}


def ingest(name, rows, parse, pk, dq):
    """행 파싱 + PK 중복 검사. 반환: 오류 기록이 붙은 레코드 목록(`_err`, `_key`)."""
    recs = []
    for n, row in enumerate(rows, start=2):
        c = Ctx(row)
        d = parse(c)
        c.err.extend(row.get("_unmapped", []))
        try:
            k = "|".join(str(d[x].isoformat() if isinstance(d[x], dt.date) else d[x]) for x in pk)
            if any(d[x] is None for x in pk):
                raise KeyError
        except KeyError:
            k = f"행{n}"
        d["_key"], d["_err"], d["_table"] = k, c.err, name
        recs.append(d)
    cnt = defaultdict(int)
    for d in recs:
        cnt[d["_key"]] += 1
    for d in recs:
        if cnt[d["_key"]] > 1:
            d["_err"].append("PK 중복")
    return recs


def finalize(recs, dq):
    """Q08 격리: 오류 있는 행은 DQ에 남기고 제외. 반환: 유효 행."""
    ok = []
    for d in recs:
        if d["_err"]:
            dq.add("Q08", d["_table"], d["_key"], ", ".join(d["_err"]))
            dq.refs.append((d.get("EventID"), d.get("PartID")))
        else:
            ok.append(d)
    return ok


# ---------------------------------------------------------------- 수집 (5장)
def clean(tables, dq, S):
    ev = ingest("Events", tables["Events"], p_events, ("EventID",), dq)
    inv = ingest("Inventory", tables["Inventory"], p_inventory, ("PartID", "CenterID", "SnapshotDate"), dq)
    ib = ingest("Inbound", tables["Inbound"], p_inbound, ("InboundID",), dq)
    ret = ingest("Returns", tables["Returns"], p_returns, ("ReturnID",), dq)
    cc = ingest("CycleCount", tables["CycleCount"], p_cycle, ("CountID",), dq)
    dm = ingest("Demand", tables["Demand"], p_demand, ("DemandID",), dq)
    op = ingest("ResponseOptions", tables["ResponseOptions"], p_options, ("OptionID",), dq)
    for t, col in tables["_i02"]:  # 8장 I02(7장 결정 7): 선택 열이 통째로 없음
        dq.add("I02", t, f"{t}.{col}", "선택 열이 원천에 없어 null로 채움")
    for d in op:  # 8장 Q08(결정 1): 출발 센터가 주창고인 이관은 같은 재고를 두 번 센다
        if d["Type"] == "Transfer" and d["Source"] == S["PrimaryCenter"]:
            d["_err"].append(f"Transfer 출발 센터가 주창고: {d['Source']}")
    # 참조 검사(결정 5): 이벤트는 유효한 Events 행, 자재는 Demand를 뺀 모든 입력 표의 PartID 합집합(격리 행 포함)
    events_ok = {d["EventID"] for d in ev if not d["_err"]}
    parts_of = lambda *ts: {d["PartID"] for t in ts for d in t if d["PartID"]}  # noqa: E731
    parts = parts_of(inv, ib, ret, cc, op)
    pair = defaultdict(int)
    for d in dm:
        if d["EventID"] and d["PartID"]:
            pair[(d["EventID"], d["PartID"])] += 1
    for d in dm:
        if d["EventID"] and d["EventID"] not in events_ok:
            d["_err"].append(f"없는 EventID: {d['EventID']}")
        if d["PartID"] and d["PartID"] not in parts:
            d["_err"].append(f"없는 PartID: {d['PartID']}")
        if d["EventID"] and d["PartID"] and pair[(d["EventID"], d["PartID"])] > 1:
            d["_err"].append("같은 (EventID, PartID) 수요 2줄 이상")
    for d in op:
        if d["EventID"] and d["EventID"] not in events_ok:
            d["_err"].append(f"없는 EventID: {d['EventID']}")
        if d["PartID"] and d["PartID"] not in parts_of(inv, ib, ret, cc):  # 자기 표만으로는 존재를 보증하지 않는다
            d["_err"].append(f"없는 PartID: {d['PartID']}")
    return dict(events=finalize(ev, dq), inventory=finalize(inv, dq), inbound=finalize(ib, dq),
                returns=finalize(ret, dq), cycle=finalize(cc, dq), demand=finalize(dm, dq),
                options=finalize(op, dq))


# ---------------------------------------------------------------- 서식
def f_date(d):
    return d.isoformat() if d else ""


def ratio(a, b):
    return (Decimal(a) / Decimal(b)).quantize(Decimal("0.0001"), ROUND_HALF_UP)


def f_ratio(a, b):
    return "" if not b else str(ratio(a, b))


def f_money(x):
    return "" if x is None else str(Decimal(x).quantize(Decimal("0.01"), ROUND_HALF_UP))


# ---------------------------------------------------------------- 계산 (6장)
def compute(c, S, dq):
    asof, primary = S["AsOfDate"], S["PrimaryCenter"]
    events = {e["EventID"]: e for e in c["events"]}
    active = {k for k, e in events.items() if e["Status"] in ("Planned", "Confirmed")}
    options = sorted(c["options"], key=lambda o: o["OptionID"])

    # 6.1 활성 Reschedule(Selected): (이벤트, 자재)당 OptionID 첫 건
    resched = {}
    rs_groups = defaultdict(list)
    for o in options:
        if o["Type"] == "Reschedule" and o["Status"] == "Selected" and o["EventID"] in active:
            rs_groups[(o["EventID"], o["PartID"])].append(o)
    for k, g in rs_groups.items():
        resched[k] = g[0]
        if len(g) > 1:
            for o in g:
                dq.add("Q06", "ResponseOptions", o["OptionID"], f"같은 (이벤트, 자재) Reschedule 활성 {len(g)}건")

    lines = []
    for d in c["demand"]:
        if d["EventID"] not in active:
            continue
        ro = resched.get((d["EventID"], d["PartID"]))
        need = ro["RevisedNeedDate"] if ro else d["NeedDate"]
        lines.append(dict(d, Need=need, Prio=events[d["EventID"]]["Priority"]))
    sign = 1 if S["PriorityOrder"] == "Asc" else -1
    lines.sort(key=lambda l: (l["Need"], (1, 0) if l["Prio"] is None else (0, sign * l["Prio"]),
                              l["EventID"], l["DemandID"]))
    line_of = {(l["EventID"], l["PartID"]): l for l in lines}

    # 5장 2·3항: 최신 스냅샷, 주창고만
    latest = {}
    for r in c["inventory"]:
        if r["SnapshotDate"] > asof:  # 8장 Q07(결정 2): 미래 스냅샷은 최신 선택에서 제외
            dq.add("Q07", "Inventory", r["_key"], f"SnapshotDate {r['SnapshotDate'].isoformat()} > AsOfDate")
            continue
        k = (r["PartID"], r["CenterID"])
        if k not in latest or r["SnapshotDate"] > latest[k]["SnapshotDate"]:
            latest[k] = r

    def snap_of(p):
        r = latest.get((p, primary))
        return r["SnapshotDate"] if r else S["DefaultSnapshotDate"]

    parts = sorted({p for p, ctr in latest if ctr == primary} | {l["PartID"] for l in lines})
    avail = {p: (max(0, latest[(p, primary)]["OnHand"]) if (p, primary) in latest else 0) for p in parts}

    # 6.2 가산 항목: SnapshotDate < 일자 <= AsOfDate
    def addable(p, date, table, key, label):
        sd = snap_of(p)
        if sd < date <= asof:
            return True
        why = "AsOfDate 이후(미래 입고)" if date > asof else "SnapshotDate 이전·당일(이미 재고 포함 가능)"
        dq.add("Q07", table, key, f"{label} {date.isoformat()}: {why}")
        return False

    adds = defaultdict(int)
    for r in c["inbound"]:
        if r["CenterID"] == primary and r["ReceivedQty"] > 0 and addable(r["PartID"], r["ReceivedDate"], "Inbound",
                                                                         r["InboundID"], "ReceivedDate"):
            adds[r["PartID"]] += r["ReceivedQty"]
    for o in options:
        if o["Type"] in ("Transfer", "Expedite") and o["Status"] == "Received" and addable(
                o["PartID"], o["ReceivedDate"], "ResponseOptions", o["OptionID"], "ReceivedDate"):
            adds[o["PartID"]] += o["Qty"]
    for r in c["returns"]:
        if r["CenterID"] == primary and r["Status"] == "Passed" and addable(
                r["PartID"], r["PassedDate"], "Returns", r["ReturnID"], "PassedDate"):
            adds[r["PartID"]] += r["Qty"]
    total_stock = {p: avail[p] + adds.get(p, 0) for p in parts}

    # 8장 Q04: 이관 가능량 = 출발 센터 OnHand - Reserve - (자기 제외 같은 출발·자재의 활성 Transfer 합)
    transfers = [o for o in options if o["Type"] == "Transfer" and o["Status"] in ACTIVE_DELIVERY]
    q04 = set()
    for o in transfers:
        if o["Status"] == "Received":  # 결정 8: Received 이관은 검사 대상 아님(위 others 합에는 포함)
            continue
        src = latest.get((o["PartID"], o["Source"]))
        others = sum(x["Qty"] for x in transfers if x is not o and x["PartID"] == o["PartID"]
                     and x["Source"] == o["Source"])
        cap = (src["OnHand"] - src["Reserve"] if src else 0) - others
        if o["Qty"] > cap:
            q04.add(o["OptionID"])
            dq.add("Q04", "ResponseOptions", o["OptionID"], f"이관 수량 {o['Qty']} > 이관 가능량 {cap}")

    # 6.3 2단계 후보 / Q06 / Q05(동시 활성)
    dgroups = defaultdict(list)
    for o in options:
        if o["Type"] in ("Transfer", "Expedite") and o["Status"] in ACTIVE_DELIVERY and o["EventID"] in active:
            dgroups[(o["EventID"], o["PartID"])].append(o)
    chosen = {}
    for k, g in dgroups.items():
        if len(g) > 1:
            for o in g:
                dq.add("Q06", "ResponseOptions", o["OptionID"], f"같은 (이벤트, 자재) 활성 대응안 {len(g)}건")
        usable = [o for o in g if o["Status"] in ("Selected", "Shipped") and o["OptionID"] not in q04]
        if usable:
            chosen[k] = usable[0]
        if k in resched:
            for o in g + [resched[k]]:
                dq.add("Q05", "ResponseOptions", o["OptionID"], "같은 줄에 Reschedule과 이관·긴급 동시 활성")

    lots = defaultdict(list)
    for r in c["inbound"]:
        if r["CenterID"] == primary and r["Status"] == "Open":
            lots[r["PartID"]].append(dict(r, Left=r["OpenQty"]))
    for p in lots:  # ETA 순, 공란은 날짜 있는 로트 뒤에 InboundID 순
        lots[p].sort(key=lambda r: (r["ETA"] is None, r["ETA"] or dt.date.min, r["InboundID"]))

    alloc, lres = [], []

    def put(l, stage, stype, sid, qty, eta):
        ot = "Y" if stype == "Stock" else ("Unknown" if eta is None else ("Y" if eta <= l["Need"] else "N"))
        alloc.append(dict(PartID=l["PartID"], DemandID=l["DemandID"], EventID=l["EventID"], Stage=stage,
                          SupplyType=stype, SupplyID=sid, AllocQty=qty, SupplyEta=eta, OnTime=ot))

    pool = dict(total_stock)
    cur = {}
    for l in lines:  # 1단계
        take = min(pool[l["PartID"]], l["Qty"])
        pool[l["PartID"]] -= take
        cur[l["DemandID"]] = take
        if take > 0:
            put(l, 1, "Stock", l["PartID"], take, None)
    st2 = {}
    for l in lines:  # 2단계
        short = l["Qty"] - cur[l["DemandID"]]
        o = chosen.get((l["EventID"], l["PartID"]))
        st2[l["DemandID"]] = 0
        if not o:
            continue
        take = min(o["Qty"], short)
        st2[l["DemandID"]] = take
        if take > 0:  # 8장 Q05: 2단계에 실제 투입된 안만 대상
            if o["Qty"] > short:
                dq.add("Q05", "ResponseOptions", o["OptionID"], f"대응안 수량 {o['Qty']} > 부족분 {short}")
            put(l, 2, "Option", o["OptionID"], take, o["ETA"])
    for l in lines:  # 3단계
        short = l["Qty"] - cur[l["DemandID"]] - st2[l["DemandID"]]
        for lot in lots.get(l["PartID"], []):
            if short <= 0:
                break
            take = min(short, lot["Left"])
            if take > 0:
                lot["Left"] -= take
                short -= take
                put(l, 3, "Inbound", lot["InboundID"], take, lot["ETA"])

    # 6.4 줄 상태
    by_line = defaultdict(list)
    for a in alloc:
        by_line[a["DemandID"]].append(a)
    ref_set = set(dq.refs)

    def incomplete(l):
        return any((e and e == l["EventID"]) or (p and p == l["PartID"]) for e, p in ref_set)

    line_rows, ls = [], {}
    for l in lines:
        al = by_line[l["DemandID"]]
        ontime = cur[l["DemandID"]] + sum(a["AllocQty"] for a in al if a["Stage"] != 1 and a["OnTime"] == "Y")
        missing = sum(a["AllocQty"] for a in al if a["Stage"] != 1 and a["OnTime"] == "Unknown")
        q, cq = l["Qty"], cur[l["DemandID"]]
        if ontime >= q:
            status = "정상"
        elif ontime + missing >= q:
            status = "확인 필요"
        else:
            status = "위험" if l["IsRequired"] == "Y" else "비필수 부족"
        ls[l["DemandID"]] = (status, cq, ontime)
        line_rows.append(dict(DemandID=l["DemandID"], EventID=l["EventID"], PartID=l["PartID"], Qty=q,
                              EffectiveNeedDate=f_date(l["Need"]), CurrentQty=cq, OnTimeQty=ontime,
                              MissingEtaQty=missing, FillCurrent=f_ratio(cq, q), FillOnTime=f_ratio(ontime, q),
                              LineStatus=status, DataIncomplete="Y" if incomplete(l) else "N",
                              ShortQty=q - ontime, DaysToNeed=(l["Need"] - asof).days))

    ev_rows = []
    for eid in sorted(active):
        ml = [l for l in lines if l["EventID"] == eid]
        req = [l for l in ml if l["IsRequired"] == "Y"]
        # C4(이슈 #12): 유효 줄이 하나도 없으면 빈 값이 아니라 "자료 없음"(프로젝트 규칙, 계약서 6.4). 쿼리와 같은 값
        worst = max((ls[l["DemandID"]][0] for l in ml), key=RANK.get) if ml else "자료 없음"
        ev_rows.append(dict(
            EventID=eid,
            ReadinessCurrent=min((ratio(ls[l["DemandID"]][1], l["Qty"]) for l in req), default=None),
            ReadinessOnTime=min((ratio(ls[l["DemandID"]][2], l["Qty"]) for l in req), default=None),
            EventStatus=worst))
    for r in ev_rows:
        for k in ("ReadinessCurrent", "ReadinessOnTime"):
            r[k] = "" if r[k] is None else str(r[k])

    # ResidualSupply
    got = defaultdict(int)
    for a in alloc:
        got[(a["SupplyType"], a["SupplyID"])] += a["AllocQty"]
    res_rows = []

    def residual(stype, sid, p, total):
        a = got[(stype, sid)]
        res_rows.append(dict(SupplyType=stype, SupplyID=sid, PartID=p, TotalQty=total, AllocatedQty=a,
                             ResidualQty=total - a))

    for p in parts:
        residual("Stock", p, p, total_stock[p])
    for o in options:  # 결정 A2: Q06으로 밀린 둘째 이후 안은 행을 만들지 않는다(첫 건 chosen만)
        if chosen.get((o["EventID"], o["PartID"])) is o:
            residual("Option", o["OptionID"], o["PartID"], o["Qty"])
    for p in sorted(lots):
        for lot in lots[p]:
            residual("Inbound", lot["InboundID"], p, lot["OpenQty"])

    alloc_rows = [dict(a, SupplyEta=f_date(a["SupplyEta"])) for a in alloc]

    # 6.5 대응안 비교
    def ship_by(o, l):  # 6.7 5항: 유효 필요일 - 운송일 - 통관일. Reschedule·줄 없음·일수 공란은 빈 값
        if o["Type"] == "Reschedule" or not l or None in (o["TransitDays"], o["CustomsDays"]):
            return None
        return l["Need"] - dt.timedelta(days=o["TransitDays"] + o["CustomsDays"])

    comp = {}
    for o in options:
        if o["Status"] in ("Rejected", "Cancelled"):
            continue
        if o["Type"] == "Reschedule" and o["Status"] in ("Shipped", "Received"):
            continue  # 6.6: Reschedule의 활성 상태는 Selected뿐(Q08은 #10)
        l = line_of.get((o["EventID"], o["PartID"]))
        delay = covers = None
        if o["Type"] == "Reschedule":
            covers = "Y"  # 해석: 수량이 없는 일정 조정은 부족분을 전부 해소하는 안으로 본다
            if o["RevisedInstallDate"]:
                delay = max(0, (o["RevisedInstallDate"] - events[o["EventID"]]["InstallDate"]).days)
        else:
            covers = "Y" if l and o["Qty"] >= l["Qty"] - cur[l["DemandID"]] else "N"  # 줄이 없으면 N(7장 Y/N만)
            if l and o["ETA"]:
                delay = max(0, (o["ETA"] - l["Need"]).days)
        total = None if delay is None else o["AddCost"] + delay * S["DelayCostPerDay"]
        comp[o["OptionID"]] = dict(o=o, delay=delay, total=total, covers=covers)
    cmp_rows = []
    for oid, v in comp.items():
        o = v["o"]
        l = line_of.get((o["EventID"], o["PartID"]))
        margin = (l["Need"] - o["ETA"]).days if o["Type"] != "Reschedule" and l and o["ETA"] else None
        badge = []
        if v["covers"] == "N" and l:
            badge.append("미충족 %d" % (l["Qty"] - cur[l["DemandID"]] - o["Qty"]))  # N = 부족분 − 안 수량
        if v["delay"] is None:
            badge.append("비교 불가")
        if margin is not None and margin < 0:
            badge.append("지연")
        elif margin is not None and margin <= S["BufferDays"]:
            badge.append("여유 부족")
        cmp_rows.append(dict(OptionID=oid, EventID=o["EventID"], PartID=o["PartID"], OptionType=o["Type"],
                             CoversShortfall=v["covers"] or "", DelayDays="" if v["delay"] is None else v["delay"],
                             MarginDays="" if margin is None else margin, AddCost=f_money(o["AddCost"]),
                             TotalCost=f_money(v["total"]), Badge="; ".join(badge), ShipBy=f_date(ship_by(o, l)),
                             LowestCost=""))

    # 6.7 실무 조치 지원: 위 배정·상태·비용 결과에서만 계산한다
    spare = defaultdict(int)  # 3항: 주창고 외 센터별 max(0, OnHand - Reserve - 잡힌 이관)의 합
    for (p, ctr), r in latest.items():
        if ctr != primary:
            taken = sum(x["Qty"] for x in transfers if x["PartID"] == p and x["Source"] == ctr)
            spare[p] += max(0, max(0, r["OnHand"]) - r["Reserve"] - taken)
    infeasible = {k for (rule, k), v in dq.d.items() if rule in ("Q04", "Q08") and v[1] == "ResponseOptions"}
    lowest = {}  # 4항: (이벤트, 자재) -> 최저 총비용 OptionID
    for oid, v in comp.items():
        o = v["o"]
        l = line_of.get((o["EventID"], o["PartID"]))
        if (l and l["Qty"] - cur[l["DemandID"]] > 0 and v["covers"] == "Y" and v["total"] is not None
                and o["Status"] in ("Proposed", "Selected", "Shipped") and oid not in infeasible):
            k = (o["EventID"], o["PartID"])
            if k not in lowest or (v["total"], v["delay"], oid) < (comp[lowest[k]]["total"], comp[lowest[k]]["delay"],
                                                                     lowest[k]):
                lowest[k] = oid
    for r in cmp_rows:
        r["LowestCost"] = "Y" if lowest.get((r["EventID"], r["PartID"])) == r["OptionID"] else ""
    for r in line_rows:  # 6항: 순서대로 처음 맞는 것
        k = (r["EventID"], r["PartID"])
        r["SpareOtherCenters"] = spare[r["PartID"]]
        going = sorted(o["OptionID"] for o in (chosen.get(k), resched.get(k)) if o)
        if r["LineStatus"] == "정상" and r["DataIncomplete"] != "Y":
            act = ""
        elif r["DataIncomplete"] == "Y":
            act = "데이터 확인"
        elif r["LineStatus"] == "확인 필요":
            act = "ETA 확인"
        elif going:
            act = "대응안 추적: " + going[0]
        elif k in lowest:
            act = "대응안 선택: " + lowest[k]
        elif r["SpareOtherCenters"] >= r["ShortQty"]:
            act = "이관안 등록"
        else:
            act = "대응안 발굴"
        r["NextAction"] = act

    # 6.5 손익분기: 같은 (이벤트, 자재)에서 부족분을 채우고 비교 가능한 안끼리
    be_rows = []
    grp = defaultdict(list)
    for oid, v in comp.items():
        if v["covers"] == "Y" and v["total"] is not None:
            grp[(v["o"]["EventID"], v["o"]["PartID"])].append((oid, v))
    for g in grp.values():
        g.sort()
        for x in range(len(g)):
            for y in range(x + 1, len(g)):
                a, b = g[x], g[y]
                i, j = sorted((a, b), key=lambda t: (t[1]["o"]["AddCost"], t[0]))
                den = i[1]["delay"] - j[1]["delay"]
                per = (j[1]["o"]["AddCost"] - i[1]["o"]["AddCost"]) / den if den else None
                if per is not None and per > 0:
                    be_rows.append(dict(OptionLow=i[0], OptionHigh=j[0], PerDay=f_money(per), Note=""))
                else:
                    win = min((a, b), key=lambda t: (t[1]["total"], t[1]["delay"], t[0]))[0]
                    be_rows.append(dict(OptionLow=i[0], OptionHigh=j[0], PerDay="", Note=f"교차 없음, 우세안 = {win}"))

    # KPI (3장)
    kpi = []

    def fill_kpi(scope, ls_):
        q = sum(l["Qty"] for l in ls_)
        kpi.append(dict(Metric="KpiFillCurrent", Scope=scope,
                        Value=f_ratio(sum(cur[l["DemandID"]] for l in ls_), q)))

    fill_kpi("ALL", lines)
    for p in sorted({l["PartID"] for l in lines}):
        fill_kpi(p, [l for l in lines if l["PartID"] == p])
    cc_latest = {}
    for r in c["cycle"]:
        k = (r["PartID"], r["CenterID"])
        if k not in cc_latest or (r["CountDate"], r["CountID"]) > (cc_latest[k]["CountDate"], cc_latest[k]["CountID"]):
            cc_latest[k] = r
    tol = S["ToleranceQty"]
    pc = [r for (p, ctr), r in sorted(cc_latest.items()) if ctr == primary]
    kpi.append(dict(Metric="KpiInventoryAccuracy", Scope="ALL",
                    Value=f_ratio(sum(abs(r["Book"] - r["Count"]) <= tol for r in pc), len(pc))))
    for r in pc:
        kpi.append(dict(Metric="KpiInventoryAccuracy", Scope=r["PartID"],
                        Value="1.0000" if abs(r["Book"] - r["Count"]) <= tol else "0.0000"))
    for k, r in cc_latest.items():  # Q02: 자재·센터별 최신 실사
        if abs(r["Book"] - r["Count"]) > tol:
            dq.add("Q02", "CycleCount", r["CountID"], f"{k[0]}/{k[1]} 장부 {r['Book']} 실사 {r['Count']} "
                                                       f"허용 오차 {tol}")

    # 8장 나머지 규칙
    for r in c["inbound"]:
        if r["CenterID"] != primary or r["Status"] != "Open":
            continue
        if r["ETA"] is None:
            dq.add("Q01", "Inbound", r["InboundID"], "ETA 누락(파생 불가)")
        elif r["ETA"] < asof:
            dq.add("Q10", "Inbound", r["InboundID"], f"ETA {r['ETA'].isoformat()} 경과 미입고")
    for o in options:
        if o["Type"] in ("Transfer", "Expedite"):
            if o["Status"] in ("Proposed", "Selected", "Shipped") and o["ETA"] is None:
                dq.add("Q01", "ResponseOptions", o["OptionID"], "ETA 누락(파생 불가)")
            if o["Status"] in ("Selected", "Shipped") and o["ETA"] is not None and o["ETA"] < asof:
                dq.add("Q10", "ResponseOptions", o["OptionID"], f"ETA {o['ETA'].isoformat()} 경과 미입고")
            l = line_of.get((o["EventID"], o["PartID"]))
            if o["Status"] == "Received" and l and o["ReceivedDate"] > l["Need"]:
                dq.add("I01", "ResponseOptions", o["OptionID"],
                       f"입고일 {o['ReceivedDate'].isoformat()} > 유효 필요일 {l['Need'].isoformat()}")
    for r in c["returns"]:
        if r["CenterID"] == primary and r["Status"] == "Pending" and r["DueDate"] and r["DueDate"] < asof:
            dq.add("Q09", "Returns", r["ReturnID"], f"검사 대기, DueDate {r['DueDate'].isoformat()} 경과")

    out = dict(Allocation=alloc_rows, LineStatus=line_rows, EventStatus=ev_rows, ResidualSupply=res_rows,
               OptionCompare=cmp_rows, Breakeven=be_rows, Kpi=kpi, DQ_Issues=dq.rows())
    return {k: [{c_: str(r[c_]) for c_ in OUT_COLS[k]} for r in v] for k, v in out.items()}


# ---------------------------------------------------------------- 불변식 (출력 행만 보고 검사)
def check_invariants(res):
    v = []
    I = lambda x: int(x)  # noqa: E731
    for r in res["ResidualSupply"]:
        k = (r["SupplyType"], r["SupplyID"])
        t, a, s = I(r["TotalQty"]), I(r["AllocatedQty"]), I(r["ResidualQty"])
        if a > t:
            v.append(f"불변식1 {k}: AllocatedQty {a} > TotalQty {t}")
        if t != a + s or s < 0:
            v.append(f"불변식3 {k}: Total {t} != Allocated {a} + Residual {s} 또는 Residual < 0")
    by_supply, by_line, stage1 = defaultdict(int), defaultdict(int), defaultdict(int)
    seen = set()
    for r in res["Allocation"]:
        q = I(r["AllocQty"])
        key = (r["DemandID"], r["Stage"], r["SupplyID"])
        if q <= 0:
            v.append(f"불변식5 {key}: AllocQty {q} <= 0")
        if key in seen:
            v.append(f"불변식5 {key}: 키 중복")
        seen.add(key)
        by_supply[(r["SupplyType"], r["SupplyID"])] += q
        by_line[r["DemandID"]] += q
        if r["Stage"] == "1":
            stage1[r["DemandID"]] += q
    for r in res["ResidualSupply"]:
        k = (r["SupplyType"], r["SupplyID"])
        if by_supply.get(k, 0) != I(r["AllocatedQty"]):
            v.append(f"불변식3 {k}: Allocation 합 {by_supply.get(k, 0)} != AllocatedQty {r['AllocatedQty']}")
    ls_status = defaultdict(list)
    for r in res["LineStatus"]:
        d, q, c_, o = r["DemandID"], I(r["Qty"]), I(r["CurrentQty"]), I(r["OnTimeQty"])
        if not (c_ <= o <= q):
            v.append(f"불변식2 {d}: CurrentQty {c_} <= OnTimeQty {o} <= Qty {q} 위반")
        fc, fo = Decimal(r["FillCurrent"] or -1), Decimal(r["FillOnTime"] or -1)
        if not (0 <= fc <= fo <= 1):
            v.append(f"불변식2 {d}: 0 <= FillCurrent {fc} <= FillOnTime {fo} <= 1 위반")
        if by_line.get(d, 0) > q:
            v.append(f"불변식4 {d}: 배정 합 {by_line.get(d, 0)} > Qty {q}")
        if stage1.get(d, 0) != c_:
            v.append(f"불변식4 {d}: Stage 1 합 {stage1.get(d, 0)} != CurrentQty {c_}")
        ls_status[r["EventID"]].append(r["LineStatus"])
    seen = set()
    for r in res["DQ_Issues"]:
        k = (r["RuleID"], r["RowKey"])
        if k in seen:
            v.append(f"불변식6 {k}: DQ 키 중복")
        seen.add(k)
    for r in res["EventStatus"]:
        sts = ls_status.get(r["EventID"], [])
        want = max(sts, key=RANK.get) if sts else "자료 없음"  # C4: 줄이 없으면 "자료 없음"
        if r["EventStatus"] != want:
            v.append(f"불변식6 {r['EventID']}: EventStatus {r['EventStatus']!r} != 줄 중 최악 {want!r}")
    return v


# ---------------------------------------------------------------- 실행
def write_outputs(res, folder):
    os.makedirs(folder, exist_ok=True)
    for name, cols in OUT_COLS.items():
        rows = sorted(res[name], key=lambda r: tuple(r[k] for k in SORT_KEYS[name]))
        with open(os.path.join(folder, name + ".csv"), "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(cols)
            w.writerows([r[c] for c in cols] for r in rows)


def main(argv):
    if len(argv) != 2:
        print("사용법: python -I verify/spec_calc.py <입력폴더> <출력폴더>", file=sys.stderr)
        return 2
    try:
        tables = load_raw(argv[0])
        S = parse_settings(tables["Settings"])
        dq = DQ()
        res = compute(clean(tables, dq, S), S, dq)
    except Exception as e:  # InputError 외 예상 밖 예외(깨진 인코딩 등)도 입력 오류로 본다
        print(f"입력 오류: {e}" if isinstance(e, InputError) else f"입력 오류(예상 밖 {type(e).__name__}): {e}",
              file=sys.stderr)
        for name in OUT_COLS:  # 계약서에 규정 없음: 이전 실행 결과가 새 결과처럼 남지 않게 지운다
            try:
                os.remove(os.path.join(argv[1], name + ".csv"))
            except OSError:
                pass
        return 2
    write_outputs(res, argv[1])
    viol = check_invariants(res)
    if viol:
        print(f"불변식 위반 {len(viol)}건", file=sys.stderr)
        for x in viol:
            print("  " + x, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.stderr.reconfigure(encoding="utf-8")  # 콘솔 코드 페이지와 무관하게 UTF-8
    sys.exit(main(sys.argv[1:]))
