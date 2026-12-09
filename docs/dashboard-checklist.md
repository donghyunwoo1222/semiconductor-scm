# 대시보드 캡처 체크리스트 (이슈 #14)

기준 화면은 Excel `Dashboard` 시트다(계약서 12장). 화면은 계산하지 않고 결과 표(계약서 7장)·Settings·Returns를 참조해 보여 준다.
만들기: `verify/build_dashboard.ps1`(inject 다음에 실행). 값 내보내기·점검: `verify/export_dashboard.ps1`(`verify/dash_lib.ps1`). 대사: `verify/dash_compare.py`. 한 번에: `run_regression.ps1 -DashExport`.

## 결정 사항 (가장 작은 변경으로 정한 것)

1. **표시용 집계 허용**: 반납 상태별 건수, `Q08` 격리 건수, 오류·경고·정보 건수, 위험 이벤트 수, 정상 아닌 줄 수는 결과 표에 열이 없어 화면에서 `COUNTIFS`로 센다(라벨 `[집계]`/`[계산]`). 쿼리·검증기·골든은 바꾸지 않았다.
2. **재고 정확도는 `66.67%`로만 표시**: Kpi 표에 분자·분모가 없어 `2/3`을 만들지 않는다.
3. **경고 점은 자재 단위**: DQ 행의 키를 `OptionCompare`의 (EventID, PartID)와 `CycleCount`의 PartID로 찾아 같은 자재의 위험 목록 줄에 `●Q04`처럼 붙인다(대응안은 같은 이벤트 줄에만). 앞의 2건만 보이고 같은 규칙이 두 행이면 두 번 보인다. 입고·반납 키(IB-…, RET-…)는 점으로 붙이지 않고 경고 목록·반납 현황에서 본다.
4. **리드타임 라벨은 정규화된 `stg_ResponseOptions`**를 읽는다. 계약서 7장의 결과 표가 아니다(화면에도 그렇게 적었다). 주창고 가용 재고도 보조 표 `AvailableNow`를 읽으며 7장 결과 표가 아니다.
5. **이 PC의 Excel에는 동적 배열 함수가 없다**(`LET`, `XLOOKUP`, `FILTER`, `SORTBY`, `SEQUENCE`, `TEXTJOIN`이 `#NAME?`; Excel 16.0 build 20625). 그래서 `INDEX/MATCH/SMALL/COUNTIFS`와 배열 수식만 쓴다. 정렬은 "순위 + 표 행 번호"를 키로 한 `SMALL`이다. 같은 상태 안의 순서는 결과 표 순서다.
6. **표시 용량 고정**: 이벤트 8, 잔여 공급 8, 위험 목록 10, 경고 목록 10, 대응안 8, 손익분기 4, 반납 5, 가용 6줄. 넘으면 "표시 N/M건"으로 밝힌다(조용히 자르지 않는다). 골든 상태는 모두 용량 안이다.
7. 결과 표의 표(ListObject) 이름을 `rt_<이름>`으로 바꿨다(`표_ExternalData_N`은 주입할 때마다 바뀌므로). `inject_queries.ps1`이 결과 표 시트를 지우고 다시 만들기 때문에 **순서는 반드시 inject → build**다.

## 화면 배치 (1080p 기준 초안, 배율 80%)

| 영역 | 위치 | 읽는 표·열 |
|---|---|---|
| 상단 띠 | B1:Z4 | Settings(AsOfDate, PrimaryCenter, DelayCostPerDay·CostUnit, BufferDays), DQ_Issues(Q08·심각도 건수) |
| 운영 요약(KPI 4개 + 자재 선택 B8) | B6:Q9 | Kpi(KpiFillCurrent, KpiInventoryAccuracy), EventStatus, LineStatus |
| 이벤트별 준비율 | B11:F21 | EventStatus 전체 4열 |
| 잔여 공급 | H11:M21 | ResidualSupply |
| 위험 목록 + 경고 점 | B23:O35 | LineStatus(정상 아닌 줄), DQ_Issues·OptionCompare·CycleCount(점) |
| 경고 레이어 | B37:M49 | DQ_Issues |
| 주창고 가용 | B51:D59 | AvailableNow(보조) |
| 대응 비교 | P10:Z20 | OptionCompare 10열 |
| 손익분기 | P22:Z28 | Breakeven |
| 리드타임 라벨 | P30:Z39 | stg_ResponseOptions(보조) |
| 반납 현황 | P41:Z52 | Returns, DQ_Issues(Q09) |
| 보조 열(회색) | AB:AI | 정렬 번호, DQ 점 매핑, 자재 목록, Kpi 행 번호 |

가정과 계산의 구분: 라벨에 `[가정]`(지연 단가), `[설정]`/`[입력]`(입력 표 값), `[계산]`(결과 표 값), `[집계]`(행 세기)를 적고 머리글 색도 다르게 했다(주황=가정, 회색=입력, 파랑=계산). 색만으로 구분하지 않는다.

## 자동 점검 결과

(아래 표는 실행 결과로 채운다.)

## 사용자 확인 항목 (직접 판단하지 않았다)

- [ ] 1080p 화면에서 가독성, 글자 크기, 배율 80% 적절성
- [ ] 색·배지·조건부 서식(위험·확인 필요·비필수 부족·정상, 데이터 불완전, 비교 불가, 준비율 막대)이 의도대로 보이는지
- [ ] 가정(지연 단가)과 계산값 라벨·색 구분이 읽히는지
- [ ] 자재 선택 칸(B8) 목록 클릭 → KPI가 바뀌는지(자동 시험은 값을 직접 넣어 확인)
- [ ] PNG 캡처 품질. **숨김 Excel에서는 그림이 비어 PNG를 만들지 못했다**(PDF `dashboard.pdf`는 만들어짐). 상태별 캡처(S0·S1·S2·S3·S7a·S7b)는 Excel을 열어 직접 한다
- [ ] 골든 `verified` 서명(사용자 몫)
