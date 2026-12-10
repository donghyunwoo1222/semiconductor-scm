"""대체 스키마 음성 시험 입력 생성과 판정 (이슈 #13).

  python -I verify/neg_cases.py make  <출력 폴더>              # 사례 폴더 5개를 만든다(대체 스키마 S0를 조금씩 망가뜨린 것)
  python -I verify/neg_cases.py judge <러너 출력 폴더> <기준 검증기 출력 폴더>   # run_regression.ps1 -DataDirs 결과를 기대와 비교

사례(기준 = 대체 스키마 S0. 기대값은 아래 EXPECT):
  n1a_unmapped_event : Events에 상태 코드 XXX(ValueMap에 없음)인 새 이벤트 EV-X 한 줄 -> Q08(Events EV-X)만 늘고 나머지 7개 표는 기준과 같다
  n1b_unmapped_return: Returns RET-001의 검사 상태 코드를 ZZZ(ValueMap에 없음)로 -> Q08(Returns RET-001), 같은 자재 PART-002의 줄 D-03이 DataIncomplete=Y·NextAction=데이터 확인, 그 밖은 기준과 같다
  n2_colmap_missing  : ColumnMap에서 Demand.Qty 행 삭제 -> 새로 고침 전체 실패, 오류 메시지에 `Demand.Qty`
  n3_center_ws       : 센터 코드를 ' cen-p ' 로(공백·소문자) -> 8개 표 모두 기준과 같다(Trim·대문자 후 CEN-P)
  n4_dup_pk          : Demand에 같은 DemandID D-01 두 줄 -> Q08(Demand D-01), 쿼리 = 검증기
쿼리 결과는 검증기 결과와도 reg_compare 로 대사한다(러너가 한다). 이 파일은 쿼리(pq/)를 보지 않는다.
"""
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_data as g  # noqa: E402
import reg_compare as rc  # noqa: E402

CASES = ["n1a_unmapped_event", "n1b_unmapped_return", "n2_colmap_missing", "n3_center_ws", "n4_dup_pk"]


def alt_tables():
    tb = g.build_alt("S0")
    cols = {t: [g._src_col(t, c) for c in g.COLUMNS[t]] for t in g.DATA_TABLES}
    cols["ColumnMap"], cols["ValueMap"] = g.COLUMNS["ColumnMap"], g.COLUMNS["ValueMap"]
    return tb, cols


def make(out):
    for name in CASES:
        tb, cols = alt_tables()
        if name == "n1a_unmapped_event":
            tb["Events"].append({"ProjectNo": "EV-X", "SRC_EVENTNAME": "", "SRC_INSTALLDATE": "2026-12-20",
                                 "SRC_STATUS": "XXX", "SRC_PRIORITY": "4"})
        elif name == "n1b_unmapped_return":
            tb["Returns"][0]["SRC_INSPECTIONSTATUS"] = "ZZZ"
        elif name == "n2_colmap_missing":
            tb["ColumnMap"] = [r for r in tb["ColumnMap"] if not (r["TableName"] == "Demand" and r["StandardColumn"] == "Qty")]
        elif name == "n3_center_ws":
            for r in tb["Inventory"]:
                if r["SRC_CENTERID"] == "CEN-P":
                    r["SRC_CENTERID"] = " cen-p "
            for r in tb["Inbound"] + tb["Returns"] + tb["CycleCount"]:
                r["SRC_CENTERID"] = " cen-p "
        elif name == "n4_dup_pk":
            tb["Demand"].append(dict(tb["Demand"][0], SRC_QTY="3"))
        g.write_tables(tb, os.path.join(out, name), cols)


def table_rows(folder):
    return {t: rc.read_table(folder, t) for t in rc.TABLES}


def dq(rows):
    return {(r["RuleID"], r["RowKey"]) for r in rows}


def judge(run_out, base_spec):
    """사례마다 (이름, 통과 여부, 설명) 목록을 돌려준다."""
    base = table_rows(base_spec)
    res = []
    for name in CASES:
        d = os.path.join(run_out, "dir-" + name)
        why = []
        if name == "n2_colmap_missing":
            log = os.path.join(d, "refresh.log")
            text = open(log, encoding="utf-8").read() if os.path.isfile(log) else ""
            ok = "status=FAIL" in text and "Demand.Qty" in text
            why.append("새로 고침 실패 + 'Demand.Qty' 메시지" if ok else "기대한 실패가 아님: " + text.strip()[-200:])
            res.append((name, ok, "; ".join(why)))
            continue
        qd = os.path.join(d, "query")
        if not os.path.isdir(qd):
            res.append((name, False, "쿼리 결과 없음(러너 단계 실패)"))
            continue
        q = table_rows(qd)
        spec = table_rows(os.path.join(d, "spec"))
        bad_spec = [t for t in rc.TABLES if rc.compare(t, q[t], spec[t])]
        why.append("쿼리=검증기 8표 일치" if not bad_spec else "쿼리<>검증기: " + ",".join(bad_spec))
        ok = not bad_spec
        extra_q, extra_b = dq(q["DQ_Issues"]) - dq(base["DQ_Issues"]), dq(base["DQ_Issues"]) - dq(q["DQ_Issues"])
        other = [t for t in rc.TABLES if t not in ("DQ_Issues", "LineStatus") and rc.compare(t, q[t], base[t])]
        line_diff = rc.compare("LineStatus", q["LineStatus"], base["LineStatus"])
        if name == "n1a_unmapped_event":
            c = extra_q == {("Q08", "EV-X")} and not extra_b and not other and not line_diff
        elif name == "n1b_unmapped_return":
            d03 = next((r for r in q["LineStatus"] if r["DemandID"] == "D-03"), None)  # 없으면 기대 불충족(예외로 죽지 않는다)
            # D-03 줄에서 DataIncomplete와, 그 결과인 다음 조치(계약서 6.7: 데이터 확인)만 달라야 한다
            c = d03 is not None and extra_q == {("Q08", "RET-001")} and not extra_b and not other and d03["DataIncomplete"] == "Y" \
                and d03.get("NextAction") == "데이터 확인" and len(line_diff) == 2 \
                and all("(D-03)" in x for x in line_diff) and {x.split("(D-03).")[1].split(":")[0] for x in line_diff} == {"DataIncomplete", "NextAction"}
        elif name == "n3_center_ws":
            c = not extra_q and not extra_b and not other and not line_diff
        else:  # n4
            c = extra_q == {("Q08", "D-01")} and not extra_b  # Q08이 정확히 이것 하나만 늘고 줄어든 것은 없다
        why.append("기대 충족" if c else "기대와 다름: DQ 추가 %s 감소 %s 다른 표 %s 줄 차이 %s" % (sorted(extra_q), sorted(extra_b), other, line_diff[:2]))
        res.append((name, ok and c, "; ".join(why)))
    return res


def main(argv):
    if len(argv) >= 2 and argv[0] == "make":
        make(argv[1])
        return 0
    if len(argv) == 3 and argv[0] == "judge":
        r = judge(argv[1], argv[2])
        for n, ok, w in r:
            print("%s %s %s" % ("PASS" if ok else "FAIL", n, w))
        return 0 if all(ok for _, ok, _ in r) else 1
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
