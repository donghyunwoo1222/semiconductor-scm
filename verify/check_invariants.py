"""결과 표 CSV 폴더가 계약서 8장 말미의 불변식 3종을 지키는지 검사한다 (이슈 #13). 쿼리 출력에도, 검증기 출력에도 쓴다.

  python -I verify/check_invariants.py <결과 표 CSV 폴더>
종료 코드: 위반 0건 0 / 위반 있음 1 / 입력 오류 2(파일 없음, 열 이름 없음, 숫자 아님, LineStatus·ResidualSupply가 빈 표). 마지막 줄 `INVARIANTS violations=N`.
입력 오류는 위반(1)과 구분한다: 검사할 내용이 없거나 읽을 수 없으면 "통과"가 아니다. 위반으로 세는 것: 공급 키 중복, AllocQty 음수.

 ① 공급 로트별 배정 합 <= 공급 수량: Allocation을 (SupplyType, SupplyID)로 합한 값 <= ResidualSupply.TotalQty (ResidualQty >= 0도 본다)
 ② CurrentQty <= OnTimeQty <= Qty (LineStatus 줄마다)
 ③ 공급 총량 보존: TotalQty = AllocatedQty + ResidualQty (ResidualSupply 행마다), AllocatedQty = Allocation 합
 보조: Allocation의 줄별 합 = LineStatus.OnTimeQty가 아니라 CurrentQty+2·3단계 합이므로 여기서는 보지 않는다(계약서에 불변식으로 없다).
이 파일은 쿼리(pq/)도 검증기(spec_calc.py)도 가져오지 않는다.
"""
import csv
import os
import sys


class InputError(Exception):
    pass


NEED = {"Allocation": ("SupplyType", "SupplyID", "AllocQty"),
        "ResidualSupply": ("SupplyType", "SupplyID", "TotalQty", "AllocatedQty", "ResidualQty"),
        "LineStatus": ("DemandID", "CurrentQty", "OnTimeQty", "Qty")}


def rd(folder, name):
    path = os.path.join(folder, name + ".csv")
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    with open(path, encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        rows = list(r)
        cols = set(r.fieldnames or [])
    miss = [c for c in NEED[name] if c not in cols]
    if miss:
        raise InputError("%s.csv 열 없음: %s" % (name, ", ".join(miss)))
    if not rows and name != "Allocation":   # 배정이 하나도 없는 것은 있을 수 있다(부족 없음). 수요·공급이 하나도 없으면 검사가 아무것도 안 본 것이다
        raise InputError("%s.csv가 빈 표(머리글만)다. 검사할 행이 없다" % name)
    return rows


def num(row, col, table):
    try:
        return int(row[col])
    except (ValueError, TypeError):
        raise InputError("%s.%s 값이 정수가 아니다: %r" % (table, col, row[col]))


def violations(folder):
    alloc, res, lines = rd(folder, "Allocation"), rd(folder, "ResidualSupply"), rd(folder, "LineStatus")
    v = []
    got = {}
    for a in alloc:
        k = (a["SupplyType"], a["SupplyID"])
        q = num(a, "AllocQty", "Allocation")
        if q < 0:
            v.append("① %s AllocQty 음수 %d" % (k, q))
        got[k] = got.get(k, 0) + q
    total = {}
    for r in res:
        k = (r["SupplyType"], r["SupplyID"])
        t, al, rs = num(r, "TotalQty", "ResidualSupply"), num(r, "AllocatedQty", "ResidualSupply"), num(r, "ResidualQty", "ResidualSupply")
        if k in total:
            v.append("① %s ResidualSupply에 같은 공급 키가 두 번 나온다(앞 행을 덮어쓰면 위반이 가려진다)" % (k,))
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
        c, o, q = num(l, "CurrentQty", "LineStatus"), num(l, "OnTimeQty", "LineStatus"), num(l, "Qty", "LineStatus")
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
    except InputError as e:
        print("입력 오류:", e, file=sys.stderr)
        return 2
    for x in v[:20]:
        print(x)
    print("INVARIANTS violations=%d" % len(v))
    return 1 if v else 0


if __name__ == "__main__":
    sys.exit(main())
