# TIL #10: 데이터 품질 규칙 Q01~Q10·I01과 `DataIncomplete` (Power Query)

## 목표
입력 데이터가 이상한 줄을 `DQ_Issues` 표(RuleID, Severity, TableName, RowKey, Detail)로 모으고, 격리(계산에서 빼고 따로 모아 둠) 행이 걸린 수요 줄에 `데이터 불완전` 표시(`DataIncomplete=Y`)를 붙인다. 후행 #12(검증기 대사), #14(경고 레이어)가 이 표를 읽는다.

## 한 일
- `pq/DQ_Rules.pq`: 규칙별 심각도·우선순위 표(계약서 8장). 심각도는 여기서만 정한다.
- `pq/DQ_Found.pq`: 규칙 10개의 위반 후보 `{RuleID, TableName, RowKey, Detail}`. 임계값은 `Cfg`(AsOfDate, ToleranceQty)만 쓰고 이관 가능량(`OptionActive`)·가산 후보(`AvailableNowDetail`)·배정(`Allocation`)·`Quarantine`·`OptionTransition`을 재사용한다.
- `pq/DQ_Issues.pq`: (RuleID, RowKey)로 합치고(같은 키는 한 건, Detail 이어 붙임) 심각도를 붙여 RuleID, RowKey 오름차순 정렬.
- `pq/LineIncomplete.pq`: `LineStatus.DataIncomplete`에 상태 전이 위반 Q08이 걸린 (이벤트, 자재) 줄을 더한 표.
- `verify/inject_queries.ps1`: 출력 목록 이름 4개 추가(1줄).
- 작업용(Git 제외, `work/s10/`): `run_state.sh`(적재→주입→검증기, 주입 실패 시 출력 폴더를 지우고 최대 3회), `cmp.py`, `mkcases.py`.
- 규칙별 구현: **필수 Q01·Q02·Q04·Q06·Q08·Q09 6개, 선택 Q05·Q07·Q10·I01 4개, 모두 구현**(줄이지 않았다).

## 결정과 이유 (버린 대안)
- 계약서 9.2 S3는 이미 Q09를 포함하도록 고쳐져 있어(이슈 본문의 "불일치"는 해소됨) 규칙 그대로 구현했고 S3에서 Q02·Q09·I01이 나온다.
- Q06 RowKey는 이슈 제안대로 `<EventID>/<PartID>` 한 줄, Detail에 안을 모두 적는다. 계약서는 RowKey를 정하지 않았고 검증기는 안마다 한 행이다(아래 차이 1). 계열은 Transfer+Expedite 한 계열, Reschedule 다른 계열(`OptionActive`와 같다).
- Q04는 이슈 제안대로 취소·거절이 아닌 모든 Transfer에 적용(Proposed 포함). 계약서 문구에는 상태 제한이 없다. 검증기는 Selected·Shipped·Received만 본다(차이 2).
- Q08 복합 키 구분자는 이슈 제안대로 `/`. 수집 단계의 `_K`는 `|`라서 `Text.Replace`로 바꾼다(차이 3). Q08은 `Quarantine` + `OptionTransition`을 합치고 PK 중복 행은 한 건으로 합쳐진다.
- Q01은 Open 입고와 취소·거절이 아닌 Transfer/Expedite만 본다(Received 입고는 ETA가 필요 없다고 해석). Q01·Q09·Q10은 센터 구분 없이 입력 표 전체, Q07은 6.2 가산 후보(주창고)만. 모두 계약서에 명시가 없는 해석이다.
- I01은 이벤트와 연결된 Received Transfer/Expedite만(Inbound는 이벤트·필요일 연결이 없어 비교 불가).
- Q05: ① 2단계에 투입된 안의 수량이 실제 배정량보다 큼, ② 같은 줄에 활성 Reschedule과 이관·긴급이 함께 있으면 관련 안마다 한 행.
- 계약서가 ID를 주지 않은 경고(음수 OnHand, 다른 센터 행 제외, 주창고 행 없음)는 임의 ID를 만들지 않고 구현하지 않았다.
- `LineStatus.pq`(#8)는 수정하지 않고 새 쿼리 `LineIncomplete`로 합쳤다(수정 허용 범위가 새 파일뿐). 버린 대안: `LineStatus`에 직접 조건 추가. 합치려면 한 줄 변경으로 가능하다.
- 버린 대안: 규칙마다 쿼리 파일 분리(Q 10개). 한 파일에 규칙 블록을 주석으로 나누는 편이 주입 순서·참조가 단순하다.

## 막힌 점과 해결
- 처음엔 `heredoc` 한 번으로 파일 4개를 만들려다 셸 따옴표 오류가 나서 파일을 하나씩 썼다.
- Excel 새로 고침 실패: 이번 실행에서는 0회(모든 주입 1회째 통과).
- 검증기 문서(`verify/README_spec_calc.md`)의 "계약서 해석" 목록을 구현 중에 읽었다(실행법을 보려다 함). 검증기 소스는 보지 않았고 쿼리는 계약서·이슈에서 먼저 설계했다. 위 차이 1~3은 문서를 읽고도 이슈 제안을 따라 일부러 다르게 둔 것이다.

## 검증 결과 (실행한 것만)
실행: 상태마다 `verify/load_csv.ps1 -Create` → `verify/inject_queries.ps1 -DumpDir`(종료 0) → `python -I verify/spec_calc.py`(종료 0) → `work/s10/cmp.py`(RuleID·RowKey 집합과 Severity·TableName 비교).
- **골든 S0~S6, S7a, S7b, S8 10개 상태: `DQ_Issues`가 검증기와 행 단위로 일치(차이 0).** S0·S1·S2·S4·S5·S7a·S7b = Q02(CC-2) 1건, S3 = Q02·Q09(RET-001)·I01(OPT-T), S6 = Q01(OPT-T)·Q02, S8 = Q02·Q04(OPT-T)(OPT-T는 배정 제외). 재고 정확도 2/3에 해당하는 Q02는 CC-2 1건.
- 오류 입력 사례 4개(`work/s10/cases/A~D`, 골든 S0 패치). 규칙별 개별 시험:
  - A(경계): 허용 오차 1에서 차이 1 없음·차이 2 Q02(CC-5, 같은 자재·센터의 오래된 실사 무시), Q09 DueDate=AsOfDate 없음/−1일 Q09, Q10 ETA=AsOfDate 없음/−1일 Q10, Q01 파생 가능 없음/통관일 null Q01. 검증기와 일치(IB-004의 파생 ETA 12-04도 Q10이 되는데 검증기도 같다).
  - B: Q04 이관 수량 = 가능량 없음 / +1 Q04, 다른 Selected Transfer 합산(5−3=2 < 3이라 두 건 모두 Q04), Q06(Transfer+Expedite 활성 2건). 검증기와의 차이는 아래 1·2뿐.
  - C: Q05(초과 충족·Reschedule 동시), Q06, Q07(미래 입고 OPT-E, 스냅샷 이전 반납 RET-002), Q08(Received인데 ReceivedDate 공란 IB-005, Reschedule이 Shipped인 OPT-Q). 차이는 아래 1뿐. `LineIncomplete`: PART-001 줄 D-01·D-02 Y(격리 IB-005, 같은 자재), D-04 Y(전이 위반 OPT-Q). 이때 `LineStatus.DataIncomplete`는 D-04가 N이라 새 표가 더 맞다.
  - D: PK 중복(IB-001 두 줄 → Q08 한 건), Qty 0 반납(RET-003), 형식 오류 재고(Inventory abc). 차이는 아래 3과 4.
- (RuleID, RowKey) 유일성: `DQ_Issues`가 그 키로 `Table.Group`하므로 구조상 유일(위 모든 출력에서 중복 없음).
- 하드코딩 검색: 새 파일 4개에서 날짜(`yyyy-mm-dd`)·ID(`PART-`, `EV-`, `OPT-` 등) 리터럴 `grep` 결과 0건.
- 검증기 시험 `python -I verify/test_spec_calc.py` 40개 통과. Excel 프로세스는 실행 뒤 0개.

## 쿼리와 검증기의 차이 (모두 계약서가 정하지 않은 부분, 샘플에 맞춰 고치지 않았다)
1. Q06 RowKey: 쿼리 `<EventID>/<PartID>` 1행(이슈 제안) vs 검증기 관련 안마다 `OptionID` 1행.
2. Q04 범위: 쿼리는 Proposed Transfer도 검사(OPT-W) vs 검증기는 Selected·Shipped·Received만.
3. Q08 복합 키 구분자: 쿼리 `/` vs 검증기 `|`(이슈는 `/`).
4. 사례 D의 `Q08 D-04`(Demand, REF_MISSING)는 #6의 `prep_Demand` 참조 검사가 낸 것이다. Inventory 줄이 격리되어 PART-003이 사라지자 Demand 참조가 깨진 것으로 본다. 검증기는 자재를 모든 입력 표(실사 포함)에서 찾으므로 내지 않는다. #6 규칙의 해석 차이이고 이번 이슈 범위 밖이다.

## 배운 점
- 이미 있는 중간 표(`OptionActive`의 이관 가능량, `AvailableNowDetail`의 가산 사유)를 재사용하면 DQ와 배정이 같은 판정을 쓰게 되어 어긋날 일이 없다.
- 같은 규칙도 RowKey를 어떻게 잡느냐에 따라 대사 결과가 달라진다. 키 형식은 #12 전에 합의해야 한다.

## 업무 지식
- 실사(CycleCount): 창고에서 실제로 세어 장부와 비교하는 재고 점검. ETA: 도착 예정일. 격리: 계산에서 빼고 따로 모아 둠. 이관(Transfer): 다른 센터에서 옮겨 오기, 긴급(Expedite): 빠른 운송으로 당겨 오기, 일정 조정(Reschedule): 필요일 자체를 미루기.

## 다음
- 오케스트레이터가 차이 1~3(키 형식·Q04 범위)을 결정하면 쿼리 또는 검증기 한쪽을 맞춘다(#12).
- 필요하면 `LineStatus`에 `LineIncomplete` 조건을 합친다.
- 미확인: 수천 줄 이상의 성능, 무작위 다센터 데이터에서의 대조, `RefreshAll` 단일 호출 경로, Power BI.
