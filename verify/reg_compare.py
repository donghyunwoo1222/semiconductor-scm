"""회귀 대사 도구 (이슈 #12). 결과 표 CSV 두 폴더를 키로 맞춰 행 단위로 비교하고, 골든 기대값과도 비교한다.

  python -I verify/reg_compare.py --state S0 --query <쿼리 CSV 폴더> --spec <검증기 CSV 폴더> [--golden verify/golden.json]
         [--golden-state S0] [--label query-vs-spec] --out <summary 조각 CSV>
종료 코드: 모두 통과 0, 하나라도 실패 1, 입력 오류(파일·열 없음) 2.

이 파일은 쿼리(pq/)도 검증기(spec_calc.py)도 가져오지 않는다. COM이 내보낸 CSV를 파이썬이 읽는 경로가 이 파일이다.
비교 규칙(계약서 10장 2항): 문자열은 정규화 없이 그대로 비교한다(접두사·대소문자·공백 차이도 불일치로 보인다).
숫자 열만 허용오차가 있다: NUM_PLACES에 적은 자리까지 HALF_UP 반올림한 뒤 같으면 일치(null은 null끼리만).
키 정수 열(수량·일수·Stage)은 문자열 정확 일치다. DQ_Issues는 (RuleID, RowKey) 집합만 비교한다.
"""
import argparse
import csv
import json
import os
import sys
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

COLS = {  # 계약서 7장 열 순서
    "Allocation": "PartID DemandID EventID Stage SupplyType SupplyID AllocQty SupplyEta OnTime",
    "LineStatus": "DemandID EventID PartID Qty EffectiveNeedDate CurrentQty OnTimeQty MissingEtaQty FillCurrent "
                  "FillOnTime LineStatus DataIncomplete ShortQty DaysToNeed SpareOtherCenters NextAction",
    "EventStatus": "EventID ReadinessCurrent ReadinessOnTime EventStatus",
    "ResidualSupply": "SupplyType SupplyID PartID TotalQty AllocatedQty ResidualQty",
    "OptionCompare": "OptionID EventID PartID OptionType CoversShortfall DelayDays MarginDays AddCost TotalCost Badge ShipBy LowestCost",
    "Breakeven": "OptionLow OptionHigh PerDay Note",
    "Kpi": "Metric Scope Value",
    "DQ_Issues": "RuleID Severity TableName RowKey Detail",
}
COLS = {k: v.split() for k, v in COLS.items()}
KEYS = {"Allocation": ("DemandID", "Stage", "SupplyID"), "LineStatus": ("DemandID",), "EventStatus": ("EventID",),
        "ResidualSupply": ("SupplyType", "SupplyID"), "OptionCompare": ("OptionID",),
        "Breakeven": ("OptionLow", "OptionHigh"), "Kpi": ("Metric", "Scope"), "DQ_Issues": ("RuleID", "RowKey")}
# 숫자 열의 반올림 자리(검증기 출력 형식과 같다: 비율 4자리, 손익분기·비용 2자리). 여기 없는 열은 문자열 정확 일치.
NUM_PLACES = {("LineStatus", "FillCurrent"): 4, ("LineStatus", "FillOnTime"): 4,
              ("EventStatus", "ReadinessCurrent"): 4, ("EventStatus", "ReadinessOnTime"): 4,
              ("Kpi", "Value"): 4, ("Breakeven", "PerDay"): 2,
              ("OptionCompare", "AddCost"): 2, ("OptionCompare", "TotalCost"): 2}
TABLES = list(COLS)


class InputError(Exception):
    pass


def read_table(folder, table):
    path = os.path.join(folder, table + ".csv")
    if not os.path.isfile(path):
        raise InputError("파일 없음: " + path)
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    if not rows or rows[0] != COLS[table]:
        raise InputError("%s 열 불일치: 기대 %s 실제 %s" % (path, ",".join(COLS[table]), ",".join(rows[0]) if rows else "(빈 파일)"))
    return [dict(zip(COLS[table], r)) for r in rows[1:] if any(r)]


def same(table, col, a, b):
    """셀 하나 비교. 숫자 열이 아니면 문자열 그대로."""
    p = NUM_PLACES.get((table, col))
    if p is None or a == "" or b == "":
        return a == b  # null은 null끼리만 일치
    try:
        q = Decimal(1).scaleb(-p)
        return Decimal(a).quantize(q, ROUND_HALF_UP) == Decimal(b).quantize(q, ROUND_HALF_UP)
    except InvalidOperation:
        return a == b


def index(table, rows, problems, side):
    out = {}
    for r in rows:
        k = tuple(r[c] for c in KEYS[table])
        if k in out:
            problems.append("%s 키 중복 %s" % (side, k))
        out[k] = r
    return out


def fmt(k):
    return "(" + ", ".join(k) + ")"


def compare(table, left, right, ln="쿼리", rn="검증기"):
    """두 행 목록을 키로 맞춰 비교한다. 문제 목록(빈 목록이면 통과)을 돌려준다."""
    pr = []
    li, ri = index(table, left, pr, ln), index(table, right, pr, rn)
    miss = sorted(set(ri) - set(li))
    extra = sorted(set(li) - set(ri))
    if miss:
        pr.append("%s에 누락된 키 %d건: %s" % (ln, len(miss), " ".join(fmt(k) for k in miss)))
    if extra:
        pr.append("%s에만 있는 초과 키 %d건: %s" % (ln, len(extra), " ".join(fmt(k) for k in extra)))
    if table == "DQ_Issues":  # (RuleID, RowKey) 집합만 본다
        return pr
    for k in sorted(set(li) & set(ri)):
        for c in COLS[table]:
            if c in KEYS[table]:
                continue
            if not same(table, c, li[k][c], ri[k][c]):
                pr.append("%s %s.%s: %s=%r %s=%r" % (table, fmt(k), c, ln, li[k][c], rn, ri[k][c]))
    return pr


def compare_golden(table, qrows, grows, complete):
    """골든 행(대사 키 + 비교 열만 적음)과 쿼리 행을 비교한다. complete=True이면 골든에 없는 쿼리 행도 초과로 본다."""
    pr = []
    qi = index(table, qrows, pr, "쿼리")
    seen = set()
    for g in grows:
        k = tuple(g[c] for c in KEYS[table])
        seen.add(k)
        if k not in qi:
            pr.append("골든 행 %s 쿼리에 없음" % fmt(k))
            continue
        for c, v in g.items():
            if c in KEYS[table]:
                continue
            if c not in COLS[table]:
                pr.append("골든 열 %s.%s 계약서 7장에 없음" % (table, c))
            elif not same(table, c, qi[k][c], v):
                pr.append("%s %s.%s: 쿼리=%r 골든=%r" % (table, fmt(k), c, qi[k][c], v))
    if complete:
        ex = sorted(set(qi) - seen)
        if ex:
            pr.append("골든에 없는 쿼리 행 %d건: %s" % (len(ex), " ".join(fmt(k) for k in ex)))
    return pr


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", required=True)
    ap.add_argument("--query", required=True)
    ap.add_argument("--spec")
    ap.add_argument("--golden")
    ap.add_argument("--golden-state")
    ap.add_argument("--label", default="query-vs-spec")
    ap.add_argument("--left-name", default="쿼리")
    ap.add_argument("--right-name", default="검증기")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    rows = []  # (State, Table, Check, Result, Detail)

    def add(table, check, pr):
        rows.append((a.state, table, check, "FAIL" if pr else "PASS", " | ".join(pr[:6]) + (" | ... 외 %d건" % (len(pr) - 6) if len(pr) > 6 else "")))

    try:
        q = {t: read_table(a.query, t) for t in TABLES}
        if a.spec:
            s = {t: read_table(a.spec, t) for t in TABLES}
            for t in TABLES:
                add(t, a.label, compare(t, q[t], s[t], a.left_name, a.right_name))
        if a.golden:
            g = json.load(open(a.golden, encoding="utf-8"))["states"][a.golden_state or a.state]
            for t in TABLES:
                if t in g:
                    add(t, "query-vs-golden", compare_golden(t, q[t], g[t]["rows"], g[t].get("complete", False)))
                else:
                    rows.append((a.state, t, "query-vs-golden", "N/A", "골든에 이 표의 기대값 없음"))
    except InputError as e:
        rows.append((a.state, "-", "compare-input", "FAIL", str(e)))
        _write(a.out, rows)
        print("INPUT-ERROR", e, file=sys.stderr)
        return 2
    _write(a.out, rows)
    bad = [r for r in rows if r[3] == "FAIL"]
    for r in bad:
        print("FAIL %s %s %s: %s" % (r[0], r[1], r[2], r[4]))
    return 1 if bad else 0


def _write(path, rows):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["State", "Table", "Check", "Result", "Detail"])
        w.writerows(rows)


if __name__ == "__main__":
    sys.exit(main())
