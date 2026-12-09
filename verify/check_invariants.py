"""결과 표 CSV 폴더가 계약서 8장 말미의 불변식 3종을 지키는지 검사한다 (이슈 #13). 쿼리 출력에도, 검증기 출력에도 쓴다.

  python -I verify/check_invariants.py <결과 표 CSV 폴더>
종료 코드: 위반 0건 0 / 위반 있음 1 / 입력 파일 없음 2. 마지막 줄 `INVARIANTS violations=N`.

 ① 공급 로트별 배정 합 <= 공급 수량: Allocation을 (SupplyType, SupplyID)로 합한 값 <= ResidualSupply.TotalQty (ResidualQty >= 0도 본다)
 ② CurrentQty <= OnTimeQty <= Qty (LineStatus 줄마다)
 ③ 공급 총량 보존: TotalQty = AllocatedQty + ResidualQty (ResidualSupply 행마다), AllocatedQty = Allocation 합
 보조: Allocation의 줄별 합 = LineStatus.OnTimeQty가 아니라 CurrentQty+2·3단계 합이므로 여기서는 보지 않는다(계약서에 불변식으로 없다).
이 파일은 쿼리(pq/)도 검증기(spec_calc.py)도 가져오지 않는다.
"""
import csv
import os
import sys


def rd(folder, name):
    path = os.path.join(folder, name + ".csv")
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def violations(folder):
    alloc, res, lines = rd(folder, "Allocation"), rd(folder, "ResidualSupply"), rd(folder, "LineStatus")
    v = []
    got = {}
    for a in alloc:
        k = (a["SupplyType"], a["SupplyID"])
        got[k] = got.get(k, 0) + int(a["AllocQty"])
    total = {}
    for r in res:
        k = (r["SupplyType"], r["SupplyID"])
        t, al, rs = int(r["TotalQty"]), int(r["AllocatedQty"]), int(r["ResidualQty"])
        total[k] = t
        if got.get(k, 0) > t or rs < 0:
            v.append("① %s 배정 합 %d > 수량 %d (잔여 %d)" % (k, got.get(k, 0), t, rs))
        if t != al + rs:
            v.append("③ %s 총량 %d != 배정 %d + 잔여 %d" % (k, t, al, rs))
        if al != got.get(k, 0):
            v.append("③ %s ResidualSupply 배정 %d != Allocation 합 %d" % (k, al, got.get(k, 0)))
    for k in got:
        if k not in total:
            v.append("① %s 배정은 있는데 ResidualSupply에 공급 행이 없다" % (k,))
    for l in lines:
        c, o, q = int(l["CurrentQty"]), int(l["OnTimeQty"]), int(l["Qty"])
        if not (c <= o <= q):
            v.append("② %s CurrentQty %d <= OnTimeQty %d <= Qty %d 위반" % (l["DemandID"], c, o, q))
    return v


def main(argv=None):
    a = (argv if argv is not None else sys.argv[1:])
    if len(a) != 1:
        print(__doc__.split("\n")[0], file=sys.stderr)
        return 2
    try:
        v = violations(a[0])
    except FileNotFoundError as e:
        print("파일 없음:", e, file=sys.stderr)
        return 2
    for x in v[:20]:
        print(x)
    print("INVARIANTS violations=%d" % len(v))
    return 1 if v else 0


if __name__ == "__main__":
    sys.exit(main())
