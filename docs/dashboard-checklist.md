# 대시보드 캡처 체크리스트 (이슈 #14)

기준 화면은 Excel `Dashboard` 시트다(계약서 12장). 화면은 계산하지 않고 결과 표(계약서 7장)·Settings·Returns를 참조해 보여 준다.
만들기: `verify/build_dashboard.ps1`(inject 다음에 실행). 값 내보내기·점검: `verify/export_dashboard.ps1`(`verify/dash_lib.ps1`). 대사: `verify/dash_compare.py`. 한 번에: `run_regression.ps1 -DashExport`.

## 결정 사항 (가장 작은 변경으로 정한 것)

1. **표시용 집계 허용**: 반납 상태별 건수, `Q08` 격리 건수, 오류·경고·정보 건수, 위험 이벤트 수, 정상 아닌 줄 수는 결과 표에 열이 없어 화면에서 `COUNTIFS`로 센다(라벨 `[집계]`/`[계산]`). 쿼리·검증기·골든은 바꾸지 않았다.
2. **재고 정확도는 `66.67%`로만 표시**: Kpi 표에 분자·분모가 없어 `2/3`을 만들지 않는다.
3. **경고 점은 자재 단위**: DQ 행의 키를 `OptionCompare`의 (EventID, PartID)와 `CycleCount`의 PartID로 찾아 같은 자재의 위험 목록 줄에 `●Q04`처럼 붙인다(대응안은 같은 이벤트 줄에만). 앞의 2건만 보이고 같은 규칙이 두 행이면 두 번 보인다. 입고·반납 키(IB-…, RET-…)는 점으로 붙이지 않고 경고 목록·반납 현황에서 본다.
4. **리드타임 라벨은 정규화된 `stg_ResponseOptions`**를 읽는다. 계약서 7장의 결과 표가 아니다(화면에도 그렇게 적었다). 주창고 가용 재고도 보조 표 `AvailableNow`를 읽으며 7장 결과 표가 아니다.
5. **이 PC의 Excel에는 동적 배열 함수가 없다**(`LET`, `XLOOKUP`, `FILTER`, `SORTBY`, `SEQUENCE`, `TEXTJOIN`이 `#NAME?`; Excel 16.0 build 20625). 그래서 `INDEX/MATCH/SMALL/COUNTIFS`와 배열 수식만 쓴다. 정렬은 "순위 + 표 행 번호"를 키로 한 `SMALL`이다. 같은 상태 안의 순서는 결과 표 순서다. **이식성 한계**: 구버전 호환 수식으로 만들었으므로 더 새 Excel에서도 돌아갈 것으로 보이지만, 확인한 버전은 이 PC의 Excel 16.0 build 20625 하나뿐이다. 다른 Excel 버전(365 최신판 등)은 확인하지 못했다.
6. **표시 용량 고정**: 이벤트 8, 잔여 공급 8, 조치 목록 10, 경고 목록 10, 대응안 8, 손익분기 4, 반납 5, 가용 6줄. 넘으면 "표시 N/M건"으로 밝힌다(조용히 자르지 않는다). 골든 상태는 모두 용량 안이다.
7. 결과 표의 표(ListObject) 이름을 `rt_<이름>`으로 바꿨다(`표_ExternalData_N`은 주입할 때마다 바뀌므로). `inject_queries.ps1`이 결과 표 시트를 지우고 다시 만들기 때문에 **순서는 반드시 inject → build**다.

## 화면 배치 (1080p 기준 초안, 배율 80%)

| 영역 | 위치 | 읽는 표·열 |
|---|---|---|
| 상단 띠 | B1:Z4 | Settings(AsOfDate, PrimaryCenter, DelayCostPerDay·CostUnit, BufferDays), DQ_Issues(Q08·심각도 건수) |
| 운영 요약(KPI 4개 + 자재 선택 B8) | B6:Q9 | Kpi(KpiFillCurrent, KpiInventoryAccuracy), EventStatus, LineStatus |
| 이벤트별 준비율 | B11:F21 | EventStatus 전체 4열 |
| 잔여 공급 | H11:M21 | ResidualSupply |
| 조치 목록 + 경고 점 | B23:O35 | LineStatus(정상 아닌 줄과 다음 조치가 있는 줄: 남은 날·부족 수량·다음 조치, 계약서 6.7), DQ_Issues·OptionCompare·CycleCount(점) |
| 경고 레이어 | B37:M49 | DQ_Issues |
| 주창고 가용 | B51:D59 | AvailableNow(보조) |
| 대응 비교 | P10:AA20 | OptionCompare 12열(출고 마감일, 최저 총비용 포함, 계약서 6.7) |
| 손익분기 | P22:Z28 | Breakeven |
| 리드타임 라벨 | P30:Z39 | stg_ResponseOptions(보조) |
| 반납 현황 | P41:Z52 | Returns, DQ_Issues(Q09) |
| 보조 열(회색) | AB:AI | 정렬 번호, DQ 점 매핑, 자재 목록, Kpi 행 번호 |

가정과 계산의 구분: 라벨에 `[가정]`(지연 단가), `[설정]`/`[입력]`(입력 표 값), `[계산]`(결과 표 값), `[집계]`(행 세기)를 적고 머리글 색도 다르게 했다(주황=가정, 회색=입력, 파랑=계산). 색만으로 구분하지 않는다.

## 자동 점검 결과

실행 범위: `run_regression.ps1 -DashExport -Parallel 3`, 골든 10상태(S0~S8, S7a/S7b), 같은 실행의 결과 표 CSV와 화면 글자를 비교.

| 점검 | 결과 |
|---|---|
| 상태별 화면 ↔ 결과 표 ↔ golden.json 대사 | 10/10 상태 일치(S0 27, S1 21, S2 25, S3 22, S4 22, S5 23, S6 21, S7a 19, S7b 19, S8 21칸). 아래 주 참고 |
| 오류 셀 / `####` / TODAY·NOW / 숫자 상수 | 10상태 모두 0 / 0 / 0 / 0 (수식 626개) |
| S0 값: PART-001 75.00%, 재고 정확도 66.67%, 비용 T35/E120/R140, 손익분기 13.33 | 일치 |
| 없는 자재(ZZ-NONE) | KPI 칸 "자료 없음" |
| S0 두 번 새로 고침 | `dash_values.csv` 바이트 단위 동일 |
| Q08 중복 키(D-02 두 번) | 화면 Q08 건수 1, 대사 전부 PASS |
| 단위 시험 | `python -I verify/test_*.py` 전부 통과(`test_dash_compare` 17개) |
| 보호 파일 `git diff` (pq, spec_calc, 계약서, golden) | 변경 없음 |

주: 첫 10상태 실행에서 S3/S7a/S7b가 골든 `ResidualSupply`의 열 이름 차이(`TotalQty`) 때문에 대사 도구 입력 오류(종료 코드 2)로 실패했다. 대사 도구를 고친 뒤 Excel 새로 고침부터 처음부터 다시 돌려(`-DashExport -Parallel 3`, 935초, 10상태 모두 시도 1회·재시도 0회) 10/10 통과했다(상태별 화면 대사 20~28행, 0 FAIL).

추가 시험(후속):
- **상태별 새로 고침 사본 6개**(S0,S1,S2,S3,S7a,S7b): `work/dash/copies/<상태>.xlsx`(Git 제외). 각 사본을 열어 화면만 다시 계산(`export_dashboard.ps1 -Recalc`)해도 `dash_values.csv`가 새로 고침 실행 때와 바이트 단위로 같다(6/6), 오류 셀 0.
- **PDF**: S0·S2를 `out/dash/copy_S0|S2/dashboard.pdf`로 만들었다(각 약 158KB, 1쪽). PDF 내용 판독은 사용자 몫. **PNG는 사용자 캡처 항목**이다(숨김 Excel에서 빈 그림).
- **필수 줄 없는 이벤트 경계**: (A) EV-D의 DemandID D-04를 두 번 넣어 두 줄이 모두 Q08로 격리, (B) EV-D 줄을 아예 뺌. 두 경우 모두 화면 이벤트 표의 EV-D 준비율·상태 세 칸이 `자료 없음`(계약서 6.4와 일치), 결과 표 CSV와 화면 대사 52행 전부 PASS. 단 이 두 입력에서 기존 쿼리 ↔ 검증기 대사의 `Kpi` 행이 FAIL: 쿼리는 `(KpiFillCurrent, PART-003)` 행을 값 없이 내보내고 검증기는 그 행을 내보내지 않는다. 대시보드가 아닌 `pq/`와 `spec_calc.py`의 차이이며 이 이슈에서는 고치지 않았다(보고만).

## 사용자 확인 항목 (직접 판단하지 않았다)

- [ ] 1080p 화면에서 가독성, 글자 크기, 배율 80% 적절성
- [ ] 색·배지·조건부 서식(위험·확인 필요·비필수 부족·정상, 데이터 불완전, 비교 불가, 준비율 막대)이 의도대로 보이는지
- [ ] 가정(지연 단가)과 계산값 라벨·색 구분이 읽히는지
- [ ] 자재 선택 칸(B8) 목록 클릭 → KPI가 바뀌는지(자동 시험은 값을 직접 넣어 확인)
- [ ] PNG 캡처 품질(**PNG는 사용자 캡처 항목**). **숨김 Excel에서는 그림이 비어 PNG를 만들지 못했다**(PDF `dashboard.pdf`는 만들어짐). 상태별 캡처(S0·S1·S2·S3·S7a·S7b)는 Excel을 열어 직접 한다
- [ ] 골든 `verified` 서명(사용자 몫)
