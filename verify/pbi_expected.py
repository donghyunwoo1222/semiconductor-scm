"""Power BI 측정값 7개의 기대값 표(docs/pbi-expected.md)를 파이썬으로 계산한다.
주의: 이 값은 파이썬 계산이며 Power BI 실행 결과가 아니다. 입력은 골든 상태 폴더를 spec_calc.py로 계산한 결과 표 CSV다
(Excel 쿼리 결과와 같음은 이슈 #12 회귀가 보였다). 사용법: python -I verify/pbi_expected.py [출력 md]"""
import csv
import os
import subprocess
import sys
import tempfile
from decimal import ROUND_HALF_UP, Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
STATES = ["S0", "S1", "S2", "S3", "S7a", "S7b"]


def rd(folder, name):
    with open(os.path.join(folder, name + ".csv"), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def r4(x):
    return "빈 값" if x is None else str(Decimal(x).quantize(Decimal("0.0001"), ROUND_HALF_UP))


def ratio(num, den):  # DAX DIVIDE(분자, 분모): 분모 0이면 빈 값
    return None if not den else Decimal(num) / Decimal(den)


def rmin(vals):  # DAX MIN: 빈 값은 건너뛰고 전부 빈 값이면 빈 값
    v = [Decimal(x) for x in vals if x not in ("", None)]
    return min(v) if v else None


def measures(folder, part=None, event=None):
    """측정값 7개 값. part/event는 슬라이서 선택(None=선택 없음)."""
    ls = rd(folder, "LineStatus")
    ev = rd(folder, "EventStatus")
    kpi = {(r["Metric"], r["Scope"]): r["Value"] for r in rd(folder, "Kpi")}
    rs = rd(folder, "ResidualSupply")
    sel = [r for r in ls if (part is None or r["PartID"] == part) and (event is None or r["EventID"] == event)]
    evs = [r for r in ev if event is None or r["EventID"] == event]
    scope = part or "ALL"  # KPI 측정값은 이벤트 슬라이서를 무시한다(DAX의 REMOVEFILTERS)
    k = lambda m: kpi.get((m, scope), "") or None  # noqa: E731
    return {
        "FillCurrent": r4(ratio(sum(int(r["CurrentQty"]) for r in sel), sum(int(r["Qty"]) for r in sel))),
        "FillOnTime": r4(ratio(sum(int(r["OnTimeQty"]) for r in sel), sum(int(r["Qty"]) for r in sel))),
        "ReadinessCurrent": r4(rmin(r["ReadinessCurrent"] for r in evs)),
        "ReadinessOnTime": r4(rmin(r["ReadinessOnTime"] for r in evs)),
        "KpiFillCurrent": r4(k("KpiFillCurrent")),
        "KpiInventoryAccuracy": r4(k("KpiInventoryAccuracy")),
        "ResidualQty": str(sum(int(r["ResidualQty"]) for r in rs)),
    }


def build(res):
    L = ["# Power BI 측정값 기대값 (이슈 #15)", "",
         "**이 표는 파이썬 계산이다. Power BI에서 실행한 결과가 아니다.** 골든 상태 S0·S1·S2·S3·S7a·S7b의 입력 폴더를 "
         "`verify/spec_calc.py`로 계산한 결과 표 CSV에서 측정값 정의(`pbi/` TMDL)와 같은 규칙으로 구했다(생성: `verify/pbi_expected.py`). "
         "Power BI에서 `.pbip`를 열어 새로 고침한 뒤 아래 값과 눈으로 대조한다(사용자 확인 항목 E2, `docs/powerbi-checklist.md`).", "",
         "읽는 법: 비율은 소수 4자리(화면은 % 소수 둘째 자리, 예 0.7742 = 77.42%), 정수는 정확 일치, 빈 값은 `빈 값`. "
         "결과 표 CSV는 `Excel 결과 표`와 같아야 하는 값이며, 불일치하면 Excel 쪽인지 모델 쪽인지 가려 기록한다.", ""]
    for s in STATES:
        f = res[s]
        L += [f"## {s}", "", "| 측정값 | 슬라이서 | 기대값 |", "|---|---|---|"]
        m = measures(f)
        for n in ("FillCurrent", "FillOnTime", "KpiFillCurrent", "KpiInventoryAccuracy", "ResidualQty"):
            L.append(f"| {n} | 선택 없음 | {m[n]} |")
        for e in rd(f, "EventStatus"):
            me = measures(f, event=e["EventID"])
            L.append(f"| ReadinessCurrent / ReadinessOnTime | EventID={e['EventID']} | {me['ReadinessCurrent']} / {me['ReadinessOnTime']} |")
        for p in sorted({r["PartID"] for r in rd(f, "LineStatus")}):
            mp = measures(f, part=p)
            L.append(f"| FillCurrent (교차 점검) / KpiFillCurrent | PartID={p} | {mp['FillCurrent']} / {mp['KpiFillCurrent']} |")
            L.append(f"| KpiInventoryAccuracy | PartID={p} | {mp['KpiInventoryAccuracy']} |")
        L.append("| ResidualSupply 표 행별 ResidualQty | 표 | " + "; ".join(
            f"{r['SupplyType']}/{r['SupplyID']}={r['ResidualQty']}" for r in rd(f, "ResidualSupply")) + " |")
        sev = {}
        for r in rd(f, "DQ_Issues"):
            sev[r["Severity"]] = sev.get(r["Severity"], 0) + 1
        q08 = sum(1 for r in rd(f, "DQ_Issues") if r["RuleID"] == "Q08")
        L.append(f"| 카드 DQ 오류 / 경고 / 격리(Q08) 건수 | 선택 없음 | {sev.get('오류', 0)} / {sev.get('경고', 0)} / {q08} |")
        rules = ", ".join(f"{r['RuleID']}({r['RowKey']})" for r in rd(f, "DQ_Issues")) or "없음"
        L.append(f"| DQ_Issues 행 | 표 | {rules} |")
        L += ["", "줄 상태(표 값, Excel 그대로): " + "; ".join(
            f"{r['DemandID']} {r['EventID']} {r['PartID']} Fill {r4(r['FillCurrent'])}/{r4(r['FillOnTime'])} {r['LineStatus']}"
            f"{' [DataIncomplete=Y]' if r['DataIncomplete'] == 'Y' else ''}" for r in rd(f, "LineStatus")), ""]
        L.append("OptionCompare TotalCost(만원, 가상 가정) / DelayDays / MarginDays / Badge: " + "; ".join(
            f"{r['OptionID']} {r['TotalCost']} / {r['DelayDays'] or '빈 값'} / {r['MarginDays'] or '빈 값'} / {r['Badge'] or '-'}"
            for r in rd(f, "OptionCompare")))
        L += ["", "Breakeven PerDay(만원/일) · Note: " + "; ".join(
            f"{r['OptionLow']} vs {r['OptionHigh']} → {r['PerDay'] or '빈 값'}{' · ' + r['Note'] if r['Note'] else ''}"
            for r in rd(f, "Breakeven")), ""]
    L += ["## 주의", "",
          "- `ReadinessCurrent`·`ReadinessOnTime`을 이벤트 선택 없이 보면 모든 이벤트의 최솟값이라 이벤트 준비율과 의미가 다르다. 위 표는 이벤트 하나씩 선택했을 때의 값이다.",
          "- `FillCurrent`(줄 합)와 `KpiFillCurrent`(Kpi 표 ALL 행)는 같은 정의라 선택 없음에서 같아야 한다(교차 점검).",
          "- 이 문서의 값은 가정값이 아니라 결과 표 기반 계산값이다. 단 비용·지연 일수는 `DelayCostPerDay=20`(가상 가정)에 의존한다.", ""]
    return "\n".join(L)


def main(argv):
    out = argv[0] if argv else os.path.join(ROOT, "docs", "pbi-expected.md")
    with tempfile.TemporaryDirectory() as t:
        res = {}
        for s in STATES:
            res[s] = os.path.join(t, s)
            r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "spec_calc.py"),
                                os.path.join(ROOT, "data", "csv", "golden", s), res[s]], capture_output=True, text=True)
            if r.returncode != 0:
                print(f"{s}: spec_calc 실패 {r.returncode} {r.stderr[:200]}", file=sys.stderr)
                return 1
        text = build(res)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("작성:", out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
