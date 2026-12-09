"""쿼리 <-> 검증기 불일치를 알려진 계약서 모호 항목별로 나눠 센다 (이슈 #13). 판정을 바꾸지 않는다: 원래 대사 결과는 그대로 두고, 아래 두 모호 항목만 뺀 "조정 후" 결과를 따로 보인다.

  python -I verify/classify_diffs.py <러너 출력 폴더> [--out classify.csv] [--csv-root data/csv] [--allow-known]
  <폴더>/<사례>/query 와 <사례>/spec 을 쓴다. 입력 CSV는 사례 이름으로 찾는다(seedN -> <csv-root>/random/seedN, S0.. -> <csv-root>/golden/S0..).
  종료 코드: 원본 불일치가 하나라도 있으면 1. 알려진 모호 항목(A1·A2)뿐이라 조정 후 0이면 --allow-known 을 줄 때만 0. 조정 후에도 남으면 항상 1. 비교할 사례가 없으면 2.

모호 항목(계약서가 정하지 않아 쿼리와 검증기가 다르게 읽은 것. 사용자 결정 필요):
 A1 Kpi 행 범위: 수요 줄이 없는 자재(재고만 있음)의 KpiFillCurrent 행을 쿼리는 Value 빈 값으로 내고 검증기는 안 낸다.
 A2 ResidualSupply Option 행 범위: Q06(같은 이벤트·자재에 같은 계열 활성 대응안 2건 이상)으로 쓰지 않는 둘째 이후 안을 검증기는 행으로 내고(Residual = Total) 쿼리는 안 낸다.
조정 후에도 남는 차이는 "기타"로 센다(모호 항목으로 설명되지 않는 불일치). 쿼리(pq/)는 보지 않는다.
제외 조건(넓게 잡으면 진짜 오류가 가려진다):
 A1: 쿼리 Kpi 행이 Value 빈 값, 검증기에 같은 (Metric, Scope) 행이 없고, 그 자재가 입력 Demand에 한 줄도 없을 때만(입력을 못 찾으면 검증기 LineStatus로 대신 확인).
 A2: 검증기 Option 행이 AllocatedQty=0 이고 ResidualQty=TotalQty 이며, 쿼리 DQ에 Q06 행이 있고 쿼리 ResidualSupply에 없고, 입력 ResponseOptions에서 같은 (이벤트, 자재)·같은 계열(Transfer/Expedite 또는 Reschedule)의 다른 안이 쿼리 ResidualSupply에 있을 때만(입력을 못 찾으면 제외하지 않는다).
 한계: A2의 Q06 근거는 쿼리 DQ 출력이라 검증기와의 독립성이 약하다. 입력 CSV와 검증기 출력만으로는 "어느 안이 첫째인가"를 계약서가 정하지 않아 가릴 수 없다.
"""
import argparse
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reg_compare as rc  # noqa: E402


def load(folder):
    return {t: rc.read_table(folder, t) for t in rc.TABLES}


def read_input(indir, name):
    path = os.path.join(indir, name + ".csv") if indir else None
    if not path or not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def family(t):
    return "Reschedule" if t == "Reschedule" else "TransferExpedite"


def split(q, s, indir=None):
    """(원래 문제 수 표별, 조정 후 문제 수 표별, A1 제외 행 수, A2 제외 행 수)"""
    raw = {t: rc.compare(t, q[t], s[t]) for t in rc.TABLES}
    qk = {tuple(r[c] for c in rc.KEYS["Kpi"]) for r in q["Kpi"]}
    sk = {tuple(r[c] for c in rc.KEYS["Kpi"]) for r in s["Kpi"]}
    dem = read_input(indir, "Demand")
    dparts = {r["PartID"] for r in dem} if dem is not None else {r["PartID"] for r in s["LineStatus"]}
    a1 = [r for r in q["Kpi"] if r["Metric"] == "KpiFillCurrent" and r["Scope"] != "ALL" and r["Value"] == ""
          and (r["Metric"], r["Scope"]) not in sk and r["Scope"] not in dparts]
    opts = read_input(indir, "ResponseOptions")
    q6 = {r["RowKey"] for r in q["DQ_Issues"] if r["RuleID"] == "Q06"}
    qres = {(r["SupplyType"], r["SupplyID"]) for r in q["ResidualSupply"]}
    qopt = {r["SupplyID"] for r in q["ResidualSupply"] if r["SupplyType"] == "Option"}
    byid = {o["OptionID"]: o for o in opts} if opts is not None else {}

    def sibling_in_query(oid):
        o = byid.get(oid)
        return o is not None and any(x["OptionID"] != oid and x["OptionID"] in qopt and x["EventID"] == o["EventID"] and x["PartID"] == o["PartID"]
                                     and family(x["OptionType"]) == family(o["OptionType"]) for x in opts)

    a2 = [r for r in s["ResidualSupply"] if r["SupplyType"] == "Option" and r["SupplyID"] in q6 and (r["SupplyType"], r["SupplyID"]) not in qres
          and r["AllocatedQty"] == "0" and r["ResidualQty"] == r["TotalQty"] and sibling_in_query(r["SupplyID"])]
    q2 = dict(q)
    q2["Kpi"] = [r for r in q["Kpi"] if r not in a1]
    s2 = dict(s)
    s2["ResidualSupply"] = [r for r in s["ResidualSupply"] if r not in a2]
    adj = {t: rc.compare(t, q2[t], s2[t]) for t in rc.TABLES}
    return raw, adj, len(a1), len(a2), qk


def input_dir(csv_root, case):
    m = re.match(r"^seed(\d+)$", case)
    if m:
        return os.path.join(csv_root, "random", case)
    if re.match(r"^S\d+[ab]?$", case):
        return os.path.join(csv_root, "golden", case)
    return None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("run_out")
    ap.add_argument("--out")
    ap.add_argument("--csv-root", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "csv"))
    ap.add_argument("--allow-known", action="store_true", help="원본 불일치가 알려진 모호 항목(A1·A2)뿐이라 조정 후 0이면 종료 코드 0")
    a = ap.parse_args(argv)
    rows = []
    for name in sorted(os.listdir(a.run_out)):
        qd, sd = os.path.join(a.run_out, name, "query"), os.path.join(a.run_out, name, "spec")
        if not (os.path.isdir(qd) and os.path.isdir(sd)):
            continue
        raw, adj, n1, n2, _ = split(load(qd), load(sd), input_dir(a.csv_root, name))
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
    n_raw, n_adj = sum(1 for r in rows if r[1]), sum(1 for r in rows if r[4])
    print("cases=%d  원본 불일치 사례=%d  조정 후 불일치 사례=%d" % (len(rows), n_raw, n_adj))
    if not rows:
        print("비교할 사례(query+spec 폴더)가 없다", file=sys.stderr)
        return 2
    if n_adj:
        return 1
    return 0 if (n_raw == 0 or a.allow_known) else 1


if __name__ == "__main__":
    sys.exit(main())
