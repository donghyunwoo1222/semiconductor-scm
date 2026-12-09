"""무작위 seed 입력이 계약서 10장 4항의 경계를 담았는지 검증기 출력으로 확인한다 (이슈 #13).

  python -I verify/seed_coverage.py <입력 폴더> <검증기 출력 폴더>    # seed 한 개
  python -I verify/seed_coverage.py --seeds 1-10 --csv-root data/csv/random --spec-root <폴더>   # <폴더>\\s<N> 에 검증기 출력

경계 5개(동률, ETA 공란, 초과 충족, 부분 수량, 센터 간 재고 분산)와, 변이 M4(이벤트 준비율 최솟값 대신 평균)를 잡을 수 있는
상태(M4: 필수 줄 2개 이상이고 줄 준비율의 최솟값 != 평균인 이벤트)를 seed마다 한 줄로 낸다. 종료 코드: 경계가 하나라도 빠진 seed가 있으면 1.
쿼리(pq/)는 보지 않는다. 입력 CSV와 검증기 출력 CSV만 읽는다.
"""
import argparse
import csv
import os
import sys
from decimal import ROUND_HALF_UP, Decimal


def rd(folder, name):
    with open(os.path.join(folder, name + ".csv"), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def coverage(inp, spec):
    ev = {r["EventID"]: r for r in rd(inp, "Events")}
    dem = {r["DemandID"]: r for r in rd(inp, "Demand")}
    lines = rd(spec, "LineStatus")
    opts = {r["OptionID"]: r for r in rd(inp, "ResponseOptions")}
    out = {}
    # 동률: 서로 다른 이벤트의 줄이 같은 유효 필요일 + 같은 Priority
    keys = {}
    for l in lines:
        keys.setdefault((l["EffectiveNeedDate"], ev[l["EventID"]]["Priority"]), set()).add(l["EventID"])
    out["동률"] = any(len(v) > 1 for v in keys.values())
    # ETA 공란: 입고 행의 ETA가 비어 있고 DQ Q01(Inbound)이 있다
    q01 = [r for r in rd(spec, "DQ_Issues") if r["RuleID"] == "Q01" and r["TableName"] == "Inbound"]
    out["ETA공란"] = any(r["ETA"] == "" and r["Status"] == "Open" for r in rd(inp, "Inbound")) and bool(q01)
    # 초과 충족/부분 수량: 비교 대상 이관·긴급 안의 수량과 줄 부족분(Qty-CurrentQty) 비교
    short = {(l["EventID"], l["PartID"]): int(l["Qty"]) - int(l["CurrentQty"]) for l in lines}
    exc = par = False
    for c in rd(spec, "OptionCompare"):
        if c["OptionType"] == "Reschedule":
            continue
        q, s = int(opts[c["OptionID"]]["Qty"]), short.get((c["EventID"], c["PartID"]))
        if s is None:
            continue
        exc |= q > s
        par |= 0 < q < s
    out["초과충족"], out["부분수량"] = exc, par
    # 센터 간 재고 분산: 어떤 자재가 둘 이상의 센터에 가용(OnHand-Reserve>0) 재고를 가진다
    cen = {}
    for r in rd(inp, "Inventory"):
        if int(r["OnHandQty"]) - int(r["ReserveQty"]) > 0:
            cen.setdefault(r["PartID"], set()).add(r["CenterID"])
    out["센터분산"] = any(len(v) > 1 for v in cen.values())
    # M4: 필수 줄 2개 이상 이벤트에서 최솟값 != 평균
    m4 = False
    for e in ev:
        ls = [l for l in lines if l["EventID"] == e and dem[l["DemandID"]]["IsRequired"].strip().upper() == "Y"]
        for col in ("FillCurrent", "FillOnTime"):
            v = [Decimal(l[col]) for l in ls if l[col] != ""]
            if len(v) >= 2 and min(v) != (sum(v) / len(v)).quantize(Decimal("0.0001"), ROUND_HALF_UP):
                m4 = True
    out["M4가능"] = m4
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("inp", nargs="?")
    ap.add_argument("spec", nargs="?")
    ap.add_argument("--seeds")
    ap.add_argument("--csv-root")
    ap.add_argument("--spec-root")
    a = ap.parse_args(argv)
    cases = []
    if a.seeds:
        lo, hi = a.seeds.split("-")
        for n in range(int(lo), int(hi) + 1):
            cases.append(("seed%d" % n, os.path.join(a.csv_root, "seed%d" % n), os.path.join(a.spec_root, "s%d" % n)))
    else:
        cases.append((os.path.basename(a.inp.rstrip("/\\")), a.inp, a.spec))
    names = ["동률", "ETA공란", "초과충족", "부분수량", "센터분산", "M4가능"]
    print("seed    " + " ".join(n.ljust(6) for n in names))
    bad = 0
    for label, i, s in cases:
        c = coverage(i, s)
        print(label.ljust(7) + " " + " ".join(("O" if c[n] else "-").ljust(6) for n in names))
        bad += not all(c[n] for n in names)   # M4가능 포함: 최솟값=평균인 seed만 있으면 M4 재시험이 무의미하다
    print("경계 누락 seed 수: %d / %d" % (bad, len(cases)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
