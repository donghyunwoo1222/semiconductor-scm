"""쿼리 <-> 검증기 불일치를 알려진 계약서 모호 항목별로 나눠 센다 (이슈 #13). 판정을 바꾸지 않는다: 원래 대사 결과는 그대로 두고, 아래 두 모호 항목만 뺀 "조정 후" 결과를 따로 보인다.

  python -I verify/classify_diffs.py <러너 출력 폴더> [--out classify.csv]     # <폴더>\\<사례>\\query 와 <사례>\\spec 을 쓴다

모호 항목(계약서가 정하지 않아 쿼리와 검증기가 다르게 읽은 것. 사용자 결정 필요):
 A1 Kpi 행 범위: 수요 줄이 없는 자재(재고만 있음)의 KpiFillCurrent 행을 쿼리는 Value 빈 값으로 내고 검증기는 안 낸다.
 A2 ResidualSupply Option 행 범위: Q06(같은 이벤트·자재에 같은 계열 활성 대응안 2건 이상)으로 쓰지 않는 둘째 이후 안을 검증기는 행으로 내고(Residual = Total) 쿼리는 안 낸다.
조정 후에도 남는 차이는 "기타"로 센다(모호 항목으로 설명되지 않는 불일치). 쿼리(pq/)는 보지 않는다.
"""
import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reg_compare as rc  # noqa: E402


def load(folder):
    return {t: rc.read_table(folder, t) for t in rc.TABLES}


def split(q, s):
    """(원래 문제 수 표별, 조정 후 문제 수 표별, A1 제외 행 수, A2 제외 행 수)"""
    raw = {t: rc.compare(t, q[t], s[t]) for t in rc.TABLES}
    qk = {tuple(r[c] for c in rc.KEYS["Kpi"]) for r in q["Kpi"]}
    sk = {tuple(r[c] for c in rc.KEYS["Kpi"]) for r in s["Kpi"]}
    a1 = [r for r in q["Kpi"] if r["Metric"] == "KpiFillCurrent" and r["Scope"] != "ALL" and r["Value"] == ""
          and (r["Metric"], r["Scope"]) not in sk]
    q6 = {r["RowKey"] for r in q["DQ_Issues"] if r["RuleID"] == "Q06"}
    qres = {(r["SupplyType"], r["SupplyID"]) for r in q["ResidualSupply"]}
    a2 = [r for r in s["ResidualSupply"] if r["SupplyType"] == "Option" and r["SupplyID"] in q6 and (r["SupplyType"], r["SupplyID"]) not in qres]
    q2 = dict(q)
    q2["Kpi"] = [r for r in q["Kpi"] if r not in a1]
    s2 = dict(s)
    s2["ResidualSupply"] = [r for r in s["ResidualSupply"] if r not in a2]
    adj = {t: rc.compare(t, q2[t], s2[t]) for t in rc.TABLES}
    return raw, adj, len(a1), len(a2), qk


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("run_out")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    rows = []
    for name in sorted(os.listdir(a.run_out)):
        qd, sd = os.path.join(a.run_out, name, "query"), os.path.join(a.run_out, name, "spec")
        if not (os.path.isdir(qd) and os.path.isdir(sd)):
            continue
        raw, adj, n1, n2, _ = split(load(qd), load(sd))
        nraw, nadj = sum(1 for t in raw if raw[t]), sum(1 for t in adj if adj[t])
        rows.append((name, nraw, n1, n2, nadj, "; ".join("%s: %s" % (t, adj[t][0][:120]) for t in adj if adj[t])))
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["Case", "RawFailTables", "A1_KpiRowsExcluded", "A2_ResidualOptionRowsExcluded", "AdjustedFailTables", "Detail"])
            w.writerows(rows)
    print("%-14s %6s %6s %6s %9s" % ("case", "raw", "A1", "A2", "adjusted"))
    for r in rows:
        print("%-14s %6d %6d %6d %9d  %s" % r)
    return 0 if all(r[4] == 0 for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
