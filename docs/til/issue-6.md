# TIL #6: Power Query 수집 단계 (매핑·정규화·격리·파생 ETA·최신 스냅샷)

## 목표
원천 표(Excel 표) 7개와 Settings를 "표준 스키마"로 바꾸고, 계산에 쓰면 안 되는 행을 격리(Quarantine)하는 Power Query(M, 엑셀의 데이터 변환 언어) 쿼리를 `pq/*.pq` 텍스트로 만든다. 후행 #7이 `Cfg`·`stg_*`를, #8~#10이 `Quarantine`·플래그 열을 읽는다. 기준일·주창고 등은 코드에 쓰지 않고 `Cfg`(Settings 표)에서만 읽는다.

## 한 일
- 쿼리 파일 24개(`pq/`): 이슈가 정한 13개(`Cfg`, `stg_*` 7, `Quarantine`, `fn_ParseDate`/`fn_ParseInt`/`fn_Norm`/`fn_ApplyMaps`)에 **보조 11개**를 더했다: `fn_Prep`(표 하나를 매핑→Trim→정규화→타입 파싱), `fn_AddErr`(행별 격리 사유 덧붙이기), `fn_DupKeys`(중복 키 찾기), `prep_*` 7개(표별 격리 사유 부여).
- 흐름: `prep_X`가 모든 행에 사유 목록 `_E`와 키 `_K`를 붙인다 → `stg_X`는 사유 없는 행만 표준 열로 내보내고, `Quarantine`은 사유 있는 행을 7개 표에서 모아 한 줄씩 낸다. 한 곳에서 사유를 계산하므로 stg와 Quarantine이 어긋나지 않는다.
- `verify/inject_queries.ps1`: 작업 사본에 쿼리를 주입·새로 고침·(선택) CSV 덤프하는 COM 스크립트. 이전 주입물을 지우고 다시 넣으므로 여러 번 돌려도 같다. 검증용 `-Diag`는 `Cfg` 값과 쿼리별 행 수·오류 메시지를 시트로 낸다(`pq/`에는 없는 임시 쿼리).
- 작업용(Git 제외, `work/s6/`): 시험 입력 생성(`mkcases.py`), 헤더가 다른 CSV를 표에 덮어쓰는 `put_tables.ps1`, 대조(`check.py`), 일괄 실행(`run_all.sh`).

## 결정과 이유 (버린 대안)
- **사유는 행당 한 줄(첫 사유)**. `Reason`은 첫 사유 코드, `Detail`에 전체 사유를 `;`로 이어 둔다. 순서: 열 단위(BLANK_REQUIRED, FORMAT/BAD_PRIORITY, UNMAPPED) → DUP_PK → DUP_DEMAND_LINE → QTY_LE_0 → REF_MISSING → DATE_BLANK. 버린 대안: 사유마다 한 줄(격리 건수가 행 수와 달라져 #14 "격리 건수"가 모호해진다).
- **Priority**: 계약서 표의 필수(*) 표기보다 규칙 4(null이면 최후순)를 따랐다. 빈 칸은 유효, 숫자 아니면 BAD_PRIORITY(이슈 권고).
- **상태 값**: 비교는 대문자, 저장은 허용 값 표기(`confirmed ` → `Confirmed`). 허용 목록은 계약서 5장 상수이며 M 코드에 둔다(날짜·ID·수량 리터럴은 아님).
- **참조 기준**: Demand의 EventID는 `prep_Events`의 유효 행, PartID는 `prep_Inventory`의 유효 행(어느 센터든). 형식 오류로 격리된 Inventory 행의 PartID는 참조로 인정하지 않는다(해석을 정한 것).
- **합성 행**: 합성 조건의 PartID는 `stg_Demand`(유효 Demand) 기준, `ReserveQty=0`으로 넣었다(계약서에 값이 없어 정한 값).
- **QTY_LE_0 적용 범위**: Demand.Qty, Returns.Qty, ResponseOptions.Qty(Reschedule 제외). 입고·재고 열(Inbound.OpenQty/ReceivedQty, Inventory, CycleCount)은 계약서 5장 문구대로 제외.
- **InScope**: 센터 열이 없는 Events·Demand에도 상수 `Y`로 넣었다(#7이 열을 기대해도 실패하지 않도록). Inventory에는 넣지 않았다(다른 센터 행도 이관 계산에 쓰므로 이슈 표에 없음).
- **CycleCount.IsLatest**: (PartID, CenterID)별 가장 늦은 CountDate 한 건, 같은 날이면 CountID가 큰 쪽(계약서에 동률 규칙이 없어 정한 것). 유효 행만 대상.
- **날짜·정수 파싱**: 날짜 값은 그대로, 글자는 길이·구분자·숫자 모양을 먼저 검사한 뒤 `Date.FromText(..., [Format="yyyy-MM-dd", Culture="en-US"])`. 숫자 셀이 날짜 열에 있으면 추측하지 않고 FORMAT. 버린 대안: 인자 없는 `Date.FromText`(env-check E5: 시스템 지역에 의존할 수 있음).
- **ValueMap 비교**: 양쪽 Trim·대문자(숫자 셀은 `G` 형식 글자)로 맞춘다. 매핑 후 값이 허용 목록에 없으면 해당 행만 UNMAPPED.

## 막힌 점과 해결
- **숨은 오류**: 처음 `Cfg`는 Settings 키가 없어도 오류 없이 만들어졌다. M 레코드 필드는 읽을 때까지 계산되지 않아서 `Record.FieldValues`를 세기만 해서는 강제되지 않았다. 값을 하나씩 비교(`x <> null`)해 강제했고, `stg_Inbound/Returns/CycleCount`는 `InScope` 칸에 오류가 숨지 않도록 `PC <> null`로 쿼리 전체가 실패하게 했다.
- **오류 메시지가 틀림**: 키 누락이 "형식 오류"로 나왔다(`try` 안에서 값을 읽었기 때문). 값을 `try` 밖에서 먼저 평가하도록 고쳤다.
- **Excel 1900년 날짜**: `DefaultSnapshotDate=1900-01-01`이 덤프에서 1899-12-31로 보였다. Excel의 1900-02-29 버그 때문에 일련번호 61 미만은 .NET OADate와 하루 차이다. M 결과가 아니라 내 덤프 코드의 문제여서 덤프만 보정했다(`diag_Cfg`는 처음부터 1900-01-01).
- 새로 고침 후 값을 읽으려고 백그라운드 새로 고침을 끄고 `CalculateUntilAsyncQueriesDone`을 불렀다(env-check E3).

## 검증 결과 (실행한 것만)
실행: `load_csv.ps1 -Create`(종료 0) → `inject_queries.ps1 -Diag -DumpDir ...` → `python -I work/s6/check.py`. 마지막 대조 **PASS 34 / FAIL 0**.
- **골든 S0**: stg 행 수 Events 4 / Demand 4 / Inventory 4 / Inbound 1 / Returns 1 / CycleCount 3 / ResponseOptions 3, Quarantine 0. `Cfg[AsOfDate]=2026-12-07`, EtaSource는 IB-001·OPT-T·OPT-E가 Given, OPT-R 빈 값, CycleCount 3건 모두 IsLatest=Y. 값 전체를 계약서 9.1과 눈으로 대조했다.
- **S6**: 행 수 같음, OPT-T의 ETA·ShipDate·EtaSource 모두 빈 값, Quarantine 0. **S3**: AsOfDate 2026-12-12, OPT-T Received·ReceivedDate 12-12. **S7b**: AsOfDate 12-08, RET-001 Passed·PassedDate 12-08(격리 안 됨).
- **오류 사례 한 통합문서(G1)**: 규칙 1~6과 N1·N2·N3·N4·N5·N6·N7·N8·N9·N10·N11·N12·N15를 서로 다른 행에 심어 한 번에 실행. Quarantine 19행이 표·키·사유 코드까지 기대값과 일치(Events 2, Demand 10, Inventory 2, Inbound 1, Returns 2, ResponseOptions 2). stg_Demand는 D-01(공백·소문자 PartID가 PART-001로)·D-04·D-12, stg_Inventory 7행(음수는 0·NegativeOnHand=Y, 최신 스냅샷 한 행, 합성 PART-006/CEN-P 0·1900-01-01·IsSynthetic=Y), IB-002 ETA 12-10 Derived 미확정, IB-003 ETA 빈 값.
- **N13 대체 스키마**(`gen_data.build_alt()`의 열명·코드로 ColumnMap·ValueMap을 채우고 모든 셀을 텍스트로 넣음): `stg_*` 7개와 `Cfg`가 S0 결과와 **완전히 같다**. 같은 대체 스키마에 코드 `ZZZ`인 Events 행을 더하면 그 행만 UNMAPPED 격리.
- **N14**: Demand에서 Qty 열을 빼면 `필수 열 없음: Demand.Qty`로 `stg_Demand`, `stg_Inventory`(Demand를 씀), `Quarantine`이 실패(종료 코드 1). Events·Inbound·Returns·CycleCount·ResponseOptions·Cfg는 그대로 새로 고쳐진다. **Settings 키 누락**(AsOfDate 없음): `Settings 키 없음: AsOfDate`로 `Cfg`와 이를 쓰는 stg 4개 실패.
- **검색**: `pq/`에서 `TODAY`·`LocalNow`·`20\d\d-` 0건, PART-/EV-/CEN- ID 리터럴 0건(`"DemandID="` 오류 문구만 일치).
- 마지막 `Cfg` 오류 메시지 수정 뒤 재실행한 것: S0, G1, ALT, NOKEY. S6·S3·S7b·ALT2·NOQTY는 그 수정 전 `pq/`로 실행했다(수정은 오류 경로만 바꿨다).

## 확인하지 못한 것
- **시스템 지역 변경 시험(단계 11)**: 하지 않았다. 사용자가 PC를 쓰는 중이고, env-check E5에서 지역 설정 변경이 어정쩡한 상태를 만든 적이 있어 건드리지 않았다. 대신 모든 파싱이 `Culture="en-US"`·고정 `yyyy-MM-dd`·숫자 직접 검사라서 이론상 지역과 무관하다(시험은 ko-KR에서만).
- 대용량 성능, Excel 외 환경(Power BI)에서의 동작.
- 시험 한 번(ALT, 첫 실행)에서 `Worksheets.Add`가 null을 돌려줘 실패했다. 재실행하면 성공했고 원인은 모른다(Excel 프로세스가 직전 작업에서 덜 내려갔을 가능성).

## 배운 점
- M에서 오류는 게으르다: 레코드 필드·`AddColumn` 칸의 오류는 읽기 전까지 드러나지 않고, 표로 적재하면 칸 단위 오류로 조용히 남을 수 있다. "전체 실패"가 필요하면 값을 직접 강제로 평가해야 한다.
- 격리 사유를 표 단위로 한 번만 계산하고 stg와 Quarantine이 같이 쓰게 하면 두 결과가 어긋날 수 없다.

## 업무 지식
- **격리(Quarantine)**: 계산에 쓰면 안 되는 입력 행을 계산 표에서 빼고 이유와 함께 따로 모아 두는 것. 빼는 것이지 고치는 것이 아니다.
- **스냅샷**: 특정 날짜 기준 재고 현황. 같은 자재·센터에 여러 날짜가 있으면 가장 최근 것만 쓴다.
- **파생 ETA**: 도착 예정일이 비어도 출고일 + 운송일 + 통관일이 있으면 수집 단계에서 계산해 채운다. 값의 출처는 `EtaSource`(Given=원래 있음, Derived=계산함)로 구분한다.

## 계약서·이슈와 어긋나거나 모호한 지점
1. 계약서 5장 표는 Priority를 필수(*)로, 규칙 4는 null을 허용(최후순)한다 → 규칙 4를 따름(#1에서 확정 권장).
2. 참조 기준(PartID는 Inventory), Events InScope 상수 Y, 합성 행의 ReserveQty 0, CycleCount 동률 규칙, 행당 첫 사유 한 줄: 계약서에 없어 내가 정한 해석이다.
3. 이슈 "전체 실패" 문구: 필수 열 누락은 그 열을 쓰는 쿼리(와 그것을 쓰는 Quarantine·stg_Inventory)만 실패하고 다른 표는 새로 고쳐진다. 모든 쿼리를 한꺼번에 실패시키려면 모든 쿼리가 모든 표에 의존하도록 바꿔야 해서 하지 않았다.
4. `data/csv/alt/*.csv`(`gen_data.py alt` 산출물)는 데이터 행이 비어 있다. `write_tables`가 표준 열명으로 원천 열명 딕셔너리를 읽어서 생기는 것으로 보인다(`verify/gen_data.py`는 이 이슈 범위 밖이라 고치지 않음, #4 후속 확인 필요). 이 이슈의 N13은 `build_alt()` 결과를 직접 써서 시험했다.
5. 이슈 본문의 작업 폴더는 `work/issue6/`, 지시는 `work/s6/`라서 지시를 따랐다. 브랜치는 이 세션이 만든 `claude/issue-6-ingest-e3e31e`다.

## 다음
- #7: `Cfg`, `stg_*`로 정렬·배정. `stg_Inbound`·`stg_ResponseOptions`의 ETA는 이미 파생이 반영돼 있다.
- #10: `Quarantine`의 Reason 코드를 `Q08`로, `NegativeOnHand`·`IsSynthetic`·`EtaSource` 빈 값을 Q01 등으로 보고.
- 오케스트레이터: 최종 통합본(`data/SCM_Workbench.xlsx`)에 `inject_queries.ps1`로 주입. 지역 변경 시험은 사람이 PC 지역을 영어로 바꿔 `work/s6/run_all.sh` 방식으로 다시 돌려 비교.

## 변경 파일
- 신규: `pq/*.pq` 24개, `verify/inject_queries.ps1`, `docs/til/issue-6.md`
- Git 제외(`work/s6/`): `mkcases.py`, `put_tables.ps1`, `check.py`, `run_all.sh`, `rerun.sh`, 사례별 통합문서·덤프·로그
- `data/SCM_Workbench.xlsx`, `docs/P0_설계계약서.md`, `verify/spec_calc.py` 등 기존 파일은 건드리지 않았다.
