"""대시보드 화면 값 <-> 결과 표 CSV 대사 (이슈 #14).

  python -I verify/dash_compare.py --state S0 --dash <내보낸 폴더> --query <결과 표 CSV 폴더> --input <입력 CSV 폴더> \
         [--golden verify/golden.json] --out <조각 CSV>
종료 코드: 모두 통과 0, 하나라도 실패 1, 입력 오류 2.

- <내보낸 폴더>: export_dashboard.ps1 결과(dash_values.csv, dash_sel.csv). <결과 표 CSV 폴더>: refresh_export.ps1이 같은 실행에서 내보낸 8개 표(+선택 AvailableNow.csv).
- 화면의 글자(Text)를 결과 표 값에서 만든 기대 글자와 정규화 없이 그대로 비교한다. 숫자는 화면 표시 자리수로 HALF_UP 반올림해 글자로 만든 뒤 비교한다
  (비율 0.00%, 손익분기 0.00). 정수·글자는 원문 그대로. 빈 칸 규칙: 데이터 없음 "자료 없음", ETA 없음 "비교 불가", 리드타임 라벨 없음 "–".
- 조치 목록(옛 위험 목록)은 정상이 아니거나 다음 조치가 있는 줄을 줄 상태 순위(위험>확인 필요>비필수 부족>정상) 후 결과 표 순서, 경고 목록은 심각도 순위 후 결과 표 순서(DemandID·RuleID 순이 아니다).
- 같은 규칙(정렬·표시 용량)을 build_dashboard.ps1과 이 파일이 각자 갖는다. 계산이 아니라 표시 규칙이다.
- 골든(verify/golden.json, 읽기만): 해당 상태의 골든 행이 화면에 같은 값으로 보이는지(이벤트 준비율, 총비용·지연일, 손익분기, 잔여 공급, 경고 목록, 줄 상태).
  S7a·S7b의 B 줄은 골든에 없으므로 결과 표 대사로만 본다.
- 입력 CSV는 Settings·Returns·CycleCount·ResponseOptions(리드타임 라벨)를 읽는 데만 쓴다.
- 조치 목록(계약서 6.7): 남은 날은 DaysToNeed n을 "D-n"(지났으면 "D+n")으로, 최저 총비용 Y는 "최저"로 보인다. 출고 마감일이 없으면 "–".
"""
import argparse
import csv
import json
import os
import sys
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

NOD = "자료 없음"
CMP = "비교 불가"
DASH = "–"
CAP = {"events": 8, "resid": 8, "risk": 10, "dq": 10, "opts": 8, "be": 4, "lead": 8, "retlist": 5, "avail": 6}
RISK_RANK = {"위험": 0, "확인 필요": 1, "비필수 부족": 2, "정상": 3}  # 정상은 다음 조치가 있는 줄만(예: 데이터 확인)
SEV_RANK = {"오류": 0, "경고": 1, "정보": 2}
DQ_HELPER = 30  # 경고 점 매핑에 쓰는 DQ 앞쪽 행 수(보조 열 AD2:AD31)


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def table(d, name, required=True):
    p = os.path.join(d, name + ".csv")
    if not os.path.exists(p):
        if required:
            raise FileNotFoundError(p)
        return None
    return [r for r in read_csv(p) if any((v or "") != "" for v in r.values())]


def dec(s):
    try:
        return Decimal(s)
    except (InvalidOperation, TypeError):
        return None


def q(x, places):
    return x.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def pct(s):
    """결과 표의 0~1 값을 화면의 '66.67%'로. 빈 값은 자료 없음."""
    x = dec(s) if s not in (None, "") else None
    return NOD if x is None else f"{q(x * 100, 2)}%"


def num2(s):
    x = dec(s)
    return NOD if x is None else f"{q(x, 2)}"


def blank(s, alt=""):
    return alt if s in (None, "") else s


def dday(s):
    """DaysToNeed -> 'D-4' / 지났으면 'D+1'. 빈 값은 빈 칸."""
    if s in (None, ""):
        return ""
    n = int(s)
    return f"D-{n}" if n >= 0 else f"D+{-n}"


def load_dash(path):
    out = {}
    for r in read_csv(path):
        out.setdefault(r["Name"], {})[(int(r["Row"]), int(r["Col"]))] = r["Text"]
    return out


def block(dash, name, rows, cols):
    d = dash.get(name, {})
    return [[d.get((r, c), None) for c in range(1, cols + 1)] for r in range(1, rows + 1)]


def pad(rows, cap, ncols):
    rows = rows[:cap]
    return rows + [[""] * ncols for _ in range(cap - len(rows))]


def part_event_map(optcmp, cyc):
    """DQ RowKey -> (자재, 이벤트 또는 ''): 대응안은 (이벤트, 자재), 실사는 자재."""
    m = {}
    for r in optcmp:
        m[r["OptionID"]] = (r["PartID"], r["EventID"])
    for r in cyc:
        m.setdefault(r["CountID"], (r["PartID"], ""))
    return m


def expected(query, inp, avail):
    st = {r["Key"]: r["Value"] for r in table(inp, "Settings")}
    ev, line, res = table(query, "EventStatus"), table(query, "LineStatus"), table(query, "ResidualSupply")
    opt, be, kpi, dq = table(query, "OptionCompare"), table(query, "Breakeven"), table(query, "Kpi"), table(query, "DQ_Issues")
    ret, cyc, ro = table(inp, "Returns"), table(inp, "CycleCount"), table(inp, "ResponseOptions")
    E = {}
    E["dash_asof"] = [[st.get("AsOfDate") or NOD]]
    E["dash_center"] = [[st.get("PrimaryCenter") or NOD]]
    E["dash_delay"] = [[f"{st['DelayCostPerDay']} {st['CostUnit']}/일" if st.get("DelayCostPerDay") and st.get("CostUnit") else NOD]]
    E["dash_buffer"] = [[st.get("BufferDays") or NOD]]
    E["dash_q08"] = [[str(sum(1 for r in dq if r["RuleID"] == "Q08"))]]
    for nm, sv in (("nerr", "오류"), ("nwarn", "경고"), ("ninfo", "정보")):
        E[f"dash_{nm}"] = [[str(sum(1 for r in dq if r["Severity"] == sv))]]
    E["dash_sel"] = [["ALL"]]

    def kv(metric, scope="ALL"):
        for r in kpi:
            if r["Metric"] == metric and r["Scope"] == scope:
                return pct(r["Value"])
        return NOD

    E["dash_kpi_fill"] = [[kv("KpiFillCurrent")]]
    E["dash_kpi_acc"] = [[kv("KpiInventoryAccuracy")]]
    E["dash_kpi_evrisk"] = [[NOD if not ev else str(sum(1 for r in ev if r["EventStatus"] == "위험"))]]
    E["dash_kpi_lines"] = [[NOD if not line else str(sum(1 for r in line if r["LineStatus"] != "정상"))]]
    E["dash_events"] = pad([[r["EventID"], pct(r["ReadinessCurrent"]), pct(r["ReadinessOnTime"]), blank(r["EventStatus"], NOD)] for r in ev], CAP["events"], 4)
    E["dash_resid"] = pad([[r["SupplyType"], r["SupplyID"], r["PartID"], r["TotalQty"], r["AllocatedQty"], r["ResidualQty"]] for r in res], CAP["resid"], 6)

    pm = part_event_map(opt, cyc)
    dqh = dq[:DQ_HELPER]

    def dots(part, event):
        """같은 자재의 DQ 행(앞 30행)에서 앞의 2건. 중복 제거 없음(같은 규칙이 두 행이면 두 번 보인다)"""
        out = []
        for r in dqh:
            p, e = pm.get(r["RowKey"], ("", ""))
            if p == part and e in ("", event):
                out.append("●" + r["RuleID"])
        return (out + ["", ""])[:2]

    sick = [r for r in line if r["DemandID"] != "" and r["LineStatus"] in RISK_RANK and (r["LineStatus"] != "정상" or r["NextAction"] != "")]
    sick.sort(key=lambda r: RISK_RANK[r["LineStatus"]])  # 같은 상태는 결과 표 순서(안정 정렬)
    risk = []
    for r in sick:
        risk.append([r["DemandID"], r["EventID"], r["PartID"], r["Qty"], r["EffectiveNeedDate"], dday(r["DaysToNeed"]), r["ShortQty"], r["CurrentQty"],
                     r["OnTimeQty"], r["MissingEtaQty"], r["LineStatus"], r["NextAction"]] + dots(r["PartID"], r["EventID"]))
    E["dash_risk"] = pad(risk, CAP["risk"], 14)
    order = sorted([(SEV_RANK[r["Severity"]], i) for i, r in enumerate(dq) if r["Severity"] in SEV_RANK and r["RuleID"]])
    E["dash_dq"] = pad([[dq[i]["RuleID"], dq[i]["Severity"], dq[i]["TableName"], dq[i]["RowKey"], dq[i]["Detail"]] for _, i in order], CAP["dq"], 5)
    E["dash_opts"] = pad([[r["OptionID"], r["EventID"], r["PartID"], r["OptionType"], r["CoversShortfall"], blank(r["DelayDays"], CMP), blank(r["MarginDays"], DASH),
                           r["AddCost"], blank(r["TotalCost"], CMP), r["Badge"], blank(r["ShipBy"], DASH), "최저" if r["LowestCost"] == "Y" else ""] for r in opt],
                          CAP["opts"], 12)
    bel = []
    for r in be:
        v = dec(r["PerDay"]) if r["PerDay"] != "" else None
        bel.append([r["OptionLow"], r["OptionHigh"], num2(r["PerDay"]) if v is not None else blank(r["Note"], NOD)])
    E["dash_be"] = pad(bel, CAP["be"], 3)

    rom = {r["OptionID"]: r for r in ro}
    lead = []
    for r in opt:
        o = rom.get(r["OptionID"], {})
        eta, sts = o.get("ETA", ""), o.get("EtaStatus", "")
        if eta == "" and all(o.get(k, "") != "" for k in ("ShipDate", "TransitDays", "CustomsDays")):
            eta = (date.fromisoformat(o["ShipDate"]) + timedelta(days=int(o["TransitDays"]) + int(o["CustomsDays"]))).isoformat()
            sts = "미확정"
        lead.append([r["OptionID"]] + [blank(x, DASH) for x in (o.get("TransportMode", ""), o.get("Incoterm", ""), o.get("TransitDays", ""), o.get("CustomsDays", ""), eta, sts)])
    E["dash_lead"] = pad(lead, CAP["lead"], 7)

    for nm, s in (("pending", "Pending"), ("passed", "Passed"), ("failed", "Failed")):
        E[f"dash_ret_{nm}"] = [[str(sum(1 for r in ret if r["InspectionStatus"].lower() == s.lower()))]]
    E["dash_ret_q09"] = [[str(sum(1 for r in dq if r["RuleID"] == "Q09"))]]
    q09 = {r["RowKey"] for r in dq if r["RuleID"] == "Q09"}
    E["dash_retlist"] = pad([[r["ReturnID"], r["PartID"], r["Qty"], r["DueDate"], r["InspectionStatus"], "Q09 경고" if r["ReturnID"] in q09 else ""] for r in ret],
                            CAP["retlist"], 6)
    if avail is not None:
        E["dash_avail"] = pad([[r["PartID"], r["AvailableNow"]] for r in avail], CAP["avail"], 2)
    return E


def compare_state(dash, E):
    """[(이름, 칸, 화면, 기대, 결과)]"""
    rows = []
    for name, exp in E.items():
        if name not in dash:
            rows.append((name, "-", "(이름 없음)", "", "FAIL"))
            continue
        got = block(dash, name, len(exp), len(exp[0]))
        for r, (g, e) in enumerate(zip(got, exp), 1):
            for c, (gv, ev) in enumerate(zip(g, e), 1):
                if gv != ev:
                    rows.append((name, f"R{r}C{c}", gv, ev, "FAIL"))
    return rows


def compare_sel(sel_rows, kpi, avail_parts):
    """자재 선택: 각 자재 KPI 칸이 Kpi 표와 같은지, 없는 자재는 자료 없음인지."""
    out = []
    have = {r["Sel"] for r in sel_rows}
    need = {"ALL", "ZZ-NONE"} | {k["Scope"] for k in kpi if k["Metric"] == "KpiFillCurrent"}
    for m in sorted(need - have):  # 선택 시험이 빠지면 조용히 통과하지 않는다
        out.append((f"sel:{m}", "-", "(선택 시험 없음)", "내보내기 필요", "FAIL"))
    for r in sel_rows:
        scope, name, text = r["Sel"], r["Name"], r["Text"]
        metric = {"dash_kpi_fill": "KpiFillCurrent", "dash_kpi_acc": "KpiInventoryAccuracy"}.get(name)
        if metric:
            e = NOD
            for k in kpi:
                if k["Metric"] == metric and k["Scope"] == scope:
                    e = pct(k["Value"])
            out.append((f"sel:{scope}:{name}", "-", text, e, "PASS" if text == e else "FAIL"))
    return out


def golden_check(dash, state, golden, E, sel_rows):
    """골든(읽기만)의 행이 화면(E는 결과 표에서 만든 기대, dash는 화면)에 같은 값으로 보이는지."""
    g = golden["states"].get(state)
    out = []
    if g is None:
        return out

    def chk(label, got, exp):
        out.append((f"golden:{label}", "-", got, exp, "PASS" if got == exp else "FAIL"))

    ev = block(dash, "dash_events", CAP["events"], 4)
    for r in g.get("EventStatus", {}).get("rows", []):
        row = next((x for x in ev if x[0] == r["EventID"]), None)
        chk(f"EventStatus {r['EventID']}", None if row is None else row[1:4], [pct(r["ReadinessCurrent"]), pct(r["ReadinessOnTime"]), r["EventStatus"]])
    op = block(dash, "dash_opts", CAP["opts"], 12)
    for r in g.get("OptionCompare", {}).get("rows", []):
        row = next((x for x in op if x[0] == r["OptionID"]), None)
        shown = {"ShipBy": blank(r.get("ShipBy"), DASH), "LowestCost": "최저" if r.get("LowestCost") == "Y" else ""}
        for col, idx in (("TotalCost", 8), ("DelayDays", 5), ("MarginDays", 6), ("Badge", 9), ("ShipBy", 10), ("LowestCost", 11)):
            if col in r:
                chk(f"OptionCompare {r['OptionID']}.{col}", None if row is None else row[idx], shown.get(col, r[col]))
    be = block(dash, "dash_be", CAP["be"], 3)
    for r in g.get("Breakeven", {}).get("rows", []):
        row = next((x for x in be if x[0] == r["OptionLow"] and x[1] == r["OptionHigh"]), None)
        chk(f"Breakeven {r['OptionLow']}/{r['OptionHigh']}", None if row is None else row[2], num2(r["PerDay"]))
    rs = block(dash, "dash_resid", CAP["resid"], 6)
    for r in g.get("ResidualSupply", {}).get("rows", []):
        row = next((x for x in rs if x[0] == r["SupplyType"] and x[1] == r["SupplyID"]), None)
        for col, idx in (("TotalQty", 3), ("AllocatedQty", 4), ("ResidualQty", 5)):   # 골든 행마다 있는 열만(S3·S7은 TotalQty=가용 수량)
            if col in r:
                chk(f"Residual {r['SupplyID']}.{col}", None if row is None else row[idx], r[col])
    dqb = block(dash, "dash_dq", CAP["dq"], 5)
    shown = {(x[0], x[3]) for x in dqb if x[0]}
    want = {(r["RuleID"], r["RowKey"]) for r in g.get("DQ_Issues", {}).get("rows", [])}
    if g.get("DQ_Issues", {}).get("complete"):
        chk("DQ_Issues 집합", sorted(shown), sorted(want))
    else:
        chk("DQ_Issues 포함", sorted(want - shown), [])
    rk = block(dash, "dash_risk", CAP["risk"], 14)
    for r in g.get("LineStatus", {}).get("rows", []):
        row = next((x for x in rk if x[0] == r["DemandID"]), None)
        if "LineStatus" not in r:  # S7a·S7b의 B 줄: 6.7 열만 있다
            if r.get("NextAction", "") == "":
                chk(f"Line {r['DemandID']} 조치 없음은 목록에 없음", row is None, True)
            else:
                chk(f"Line {r['DemandID']}.NextAction", None if row is None else row[11], r["NextAction"])
        elif r["LineStatus"] == "정상":
            chk(f"Line {r['DemandID']} 정상은 조치 목록에 없음", row is None, True)
        else:
            chk(f"Line {r['DemandID']}", None if row is None else row[10], r["LineStatus"])
            for col, idx, val in (("NextAction", 11, r.get("NextAction")), ("ShortQty", 6, r.get("ShortQty")), ("DaysToNeed", 5, dday(r.get("DaysToNeed")))):
                if col in r:
                    chk(f"Line {r['DemandID']}.{col}", None if row is None else row[idx], val)
    for r in g.get("Kpi", {}).get("rows", []):
        name = {"KpiFillCurrent": "dash_kpi_fill", "KpiInventoryAccuracy": "dash_kpi_acc"}.get(r["Metric"])
        if name:
            got = next((s["Text"] for s in sel_rows if s["Sel"] == r["Scope"] and s["Name"] == name), None)
            chk(f"Kpi {r['Metric']}/{r['Scope']}", got, pct(r["Value"]))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", required=True)
    ap.add_argument("--dash", required=True)
    ap.add_argument("--query", required=True)
    ap.add_argument("--input", required=True)
    ap.add_argument("--golden")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    try:
        dash = load_dash(os.path.join(a.dash, "dash_values.csv"))
        avail = table(a.query, "AvailableNow", required=False)
        E = expected(a.query, a.input, avail)
        sel_path = os.path.join(a.dash, "dash_sel.csv")
        sel_rows = read_csv(sel_path) if os.path.exists(sel_path) else []
        res = compare_state(dash, E)
        npass = sum(len(v) * len(v[0]) for v in E.values()) - len(res)
        rows = [("화면값", f"{npass}칸 일치", "", "", "PASS")] if not res else []
        rows += res
        rows += compare_sel(sel_rows, table(a.query, "Kpi"), None)
        if a.golden:
            rows += golden_check(dash, a.state, json.load(open(a.golden, encoding="utf-8")), E, sel_rows)
    except (FileNotFoundError, KeyError, ValueError) as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2
    with open(a.out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["State", "Table", "Check", "Result", "Detail"])
        for name, cell, got, exp, ok in rows:
            w.writerow([a.state, "Dashboard", f"dash:{name}" + ("" if cell == "-" else f" {cell}"), ok, "" if ok == "PASS" and not exp else f"화면={got!r} 기대={exp!r}"])
    bad = [r for r in rows if r[4] == "FAIL"]
    print(f"{a.state}: 화면 대사 {len(rows) - len(bad)}/{len(rows)} 통과" + ("" if not bad else f", 실패 {len(bad)}: " + "; ".join(f"{r[0]} {r[1]} 화면={r[2]!r} 기대={r[3]!r}" for r in bad[:8])))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
