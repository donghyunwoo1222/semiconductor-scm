# Power BI 보조 보고서 사용자 확인 체크리스트 (이슈 #15)

**Power BI Desktop 실측(2026-12-10, 사용자 확인 E2): 열림, 새로 고침, 3쪽 렌더링 확인.** `pbi/`는 PBIP(텍스트 프로젝트)를 직접 써서 만들었고, 처음 열었을 때 아래 4건이 나와 고쳤다. 정적 점검(`verify/check_pbip.py`)은 이 4건을 모두 놓쳤다.
1. `Excel.Workbook(..., null, true)`: 두 번째 인수가 머리글 승격(`useHeaders`)이라 `true`여야 한다(열 이름을 못 찾는 오류).
2. 측정값의 `Kpi[...]`: DAX가 표 이름 `Kpi`를 구문 오류로 본다. `'Kpi'[...]`로 따옴표 처리.
3. 시각 요소 `stackedColumnChart`: PBIR에서 누적 세로 막대는 `columnChart`.
4. 표 조건부 서식 규칙의 열 참조는 집계(`Aggregation`, Min)로 감싸야 한다(`Projection at index N is invalid`).

S0 상태에서 화면 값이 `docs/pbi-expected.md`와 일치했다(`KpiFillCurrent(ALL)` 77.42%, `KpiInventoryAccuracy` 66.67%, 이벤트 준비율 1.0/0.5/0.6667/1.0, 손익분기 PerDay 13.33). **확인하지 못한 것**: 조건부 서식 색이 실제로 칠해지는지(캡처에서 색이 보이지 않았다), 슬라이서 동작, S1~S8 상태, 영어 로캘.
아래는 실측 전에 쓴 사용자 확인 절차와 판정표다(남은 항목에 그대로 쓴다).
기준 화면은 Excel 대시보드(#14)이고 이 보고서는 보조 캡처용이다(계약서 12장). 안 되면 Excel 화면만으로 제출한다.

## 만든 것 (정적 점검 통과)

| 경로 | 내용 |
|---|---|
| `pbi/SCM_Report.pbip` | 프로젝트 진입 파일(`SCM_Report.Report`를 가리킴) |
| `pbi/SCM_Report.SemanticModel/` | `definition.pbism`(버전 4.2), TMDL: 표 8개(결과 표만), 관계 3개, 측정값 7개, 매개변수 `ExcelPath` |
| `pbi/SCM_Report.Report/` | PBIR: 1 운영 요약 / 2 위험 상세 / 3 대응 비교 (3쪽) |
| `docs/pbi-expected.md` | 측정값 기대값(**파이썬 계산, Power BI 실행 결과 아님**) |

모델: Excel 통합 문서의 시트 `Allocation`·`LineStatus`·`EventStatus`·`ResidualSupply`·`OptionCompare`·`Breakeven`·`Kpi`·`DQ_Issues`를 읽는다(Power Query 변환 없음, 형식 지정만). 표 이름이 아니라 **시트 이름**으로 읽는다(결과 표의 표 이름은 `표_ExternalData_N`/`rt_<이름>`으로 바뀌므로).
관계(단방향, 다:1): `LineStatus[EventID]`→`EventStatus[EventID]`, `Allocation[DemandID]`→`LineStatus[DemandID]`, `OptionCompare[EventID]`→`EventStatus[EventID]`. 나머지 표는 독립.

## 결정 사항 (가장 작은 변경으로 정한 것)

1. **측정값 7개는 `Kpi` 표에 둔다.** 별도 측정값 표를 만들면 모델 표가 9개가 되어 "결과 표 8개만"에 어긋난다. 또 같은 이름의 열이 있는 표(예: `LineStatus[FillCurrent]`, `ResidualSupply[ResidualQty]`)에는 같은 이름의 측정값을 둘 수 없다. `Kpi`에는 겹치는 열이 없다. 표시 폴더 `측정값`. 대안(열 이름 변경, 측정값 표 추가)은 열 이름 일치·8개 조건을 깨서 버렸다.
2. **KPI 측정값의 선택 규칙**: `KpiFillCurrent`·`KpiInventoryAccuracy`는 `LineStatus[PartID]` 슬라이서로 자재 하나를 고르면 그 자재 행(Scope=PartID), 안 고르거나 여러 개 고르면 `ALL` 행을 읽는다. 이벤트 슬라이서는 무시한다(Kpi 표의 자재별 값이 이벤트와 무관하므로 `REMOVEFILTERS(EventStatus)`). 이 규칙은 계약서에 없고 이슈의 "선택 범위"를 읽는 방식으로 내가 정했다.
3. **`DIVIDE` 세 번째 인수 없음**(분모 0 → 빈 값). 허용 함수는 `DIVIDE/SUM/MIN/MAX/CALCULATE/SELECTEDVALUE/REMOVEFILTERS`만(점검기가 검사). 배정·상태·비용을 DAX로 다시 계산하지 않는다.
4. **DQ 카드**(오류/경고/Q08)는 측정값이 아니라 `DQ_Issues[RowKey]`의 "개수(Count)" 집계에 시각 요소 필터(`Severity`/`RuleID`)를 건 것이다(측정값을 7개로 한정하려고).
5. **3쪽의 Breakeven은 카드 대신 표**: 옵션 쌍마다 한 행이라 PerDay를 합산·대표하는 카드는 오해를 부른다. 교차 없음이면 PerDay 빈 칸과 Note가 그대로 보인다.
6. **필터 0행 "자료 없음" 안내문은 만들지 않았다.** 표에 조건부 문구를 띄우려면 측정값 7개 밖의 측정값이 필요하다. 0행이면 카드는 빈 값, 표는 빈 표로 보이므로 "오류 대신 빈 값"만 확인 대상이다(아래 B 항목).
7. **연결 경로**: 매개변수 `ExcelPath` 기본값은 `data/SCM_Workbench.xlsx`(이슈 지정)이지만 Power Query의 `File.Contents`는 **절대 경로**가 필요하다. 처음 열면 매개변수 편집에서 `work\pbi\` 사본의 절대 경로로 바꿔야 한다(아래 절차 2). 이 저장소 세션은 `.xlsx`를 저장하지 않는다.
8. 보고서 `report.json`은 `themeCollection: {}`(기본 테마)로 두었다. 색은 파란 라벨 = Excel 계산값, 주황 라벨 = 가정값(텍스트로도 `[계산]`/`[가정]`을 적어 색만으로 구분하지 않는다). 상태 색: 위험 #F2B8B5, 확인 필요 #F8DFA0, 비필수 부족 #FBEFC4, 정상 #CDE7D2(텍스트 라벨이 함께 있다). 색 대비·색각 검사는 하지 않았다(사용자 판단).

## 사용자 확인 절차 (직접 해야 한다)

A. 열기
1. `pbi/SCM_Report.pbip`를 Power BI Desktop(현재 Store판 2.160)에서 연다. 사전 설정: `파일 > 옵션 및 설정 > 옵션 > 미리 보기 기능`에서 Power BI 프로젝트(.pbip) 저장·TMDL 형식 관련 항목이 있으면 켜고 다시 시작(이 PC에서 확인하지 않았다).
2. 열리지 않거나 오류가 뜨면(가장 가능성 높은 첫 오류는 `$schema` 버전을 Desktop이 모르는 경우다. 이때 `visualContainer 2.13.0`·`report 3.3.0`·`page 2.1.0`을 낮추고 `check_pbip.py`의 허용 URL도 같이 바꾼다. 이 PC에서 확인하지 못했다) **오류 문구와 파일 이름을 기록**한다(차단 오류는 보통 파일·위치를 알려 준다). 그 경우 이슈의 대안 ①: Desktop에서 새 보고서로 Excel 통합 문서의 8개 시트를 가져와 `.pbix`로 저장하고(`backup/` 복사), `pbi/`의 TMDL·측정값 DAX를 참고해 수동 구성한다.
3. 데이터 소스 설정: `변환 > 매개변수 편집`에서 `ExcelPath`를 `work\pbi\<S0 상태 사본>.xlsx`의 절대 경로로 바꾸고 새로 고침. 이 xlsx는 **읽기 전용**으로만 쓴다(Excel이 같은 파일을 열고 있으면 닫는다).
4. 모델 보기에서 표 8개만 있고(계산 열·입력 표 없음), 관계 3개가 단방향 다:1인지 확인하고 캡처(`out/pbi/`, 저장소 제외).
5. 측정값 7개가 `Kpi` 표 `측정값` 폴더에 있는지 확인(이름·DAX는 `pbi/SCM_Report.SemanticModel/definition/tables/Kpi.tmdl`).

B. 상태별 대조 (새로 고침 후 값을 아래 표에 적는다)
- 각 상태 사본 xlsx(S0, S1, S2, S3, S7a, S7b)로 `ExcelPath`를 바꾸고 새로 고침한다. 기대값은 `docs/pbi-expected.md`(파이썬 계산)다. 판정: 비율 소수 4자리(화면 % 소수 둘째 자리라 4자리가 안 보이면 DAX 쿼리 보기에서 `EVALUATE ROW("v", [KpiFillCurrent])`), 정수 정확 일치.
- 슬라이서 시험: PartID 하나 선택 시 `KpiFillCurrent`가 `pbi-expected.md`의 PartID 행과 같은지, EventID 하나 선택 시 막대·카드가 이벤트 값과 같은지.
- DQ 카드 3개(오류/경고/Q08 건수)도 `pbi-expected.md`의 "카드 DQ" 행과 대조한다(카드는 `Count`(null 아닌 값 개수, 스키마 코드 5) 집계라 규칙 둘이 같은 RowKey를 내면 둘 다 센다 — Desktop에서 확인하지 못함).
- 경계: 슬라이서에는 존재하는 값만 있으므로 0행은 PartID와 EventID를 겹치지 않게 골라 만든다(예: EV-B + PART-002). 이때 표·막대는 빈 표/빈 칸이어야 한다. KPI 카드 둘은 이벤트 슬라이서를 무시하므로 PART-002 값이 그대로 나오는 것이 정상이다. 오류 대신 빈 값/빈 표인지, 위험 줄에 `DataIncomplete=Y` 표식(붉은 칸)이 뜨는지(Q08 격리 입력으로 만든 상태 사본이 필요).
- 새로 고침 전후: Excel 상태 변경 후 저장 → Power BI 새로 고침 전 값은 낡은 것임을 캡처에 적는다.

| 상태 | 지표 | Excel 결과 표 값 | Power BI 값 | 일치 O/X |
|---|---|---|---|---|
| S0 | KpiFillCurrent(PART-001) | 0.7500 | (사용자 기입) | |
| S0 | KpiInventoryAccuracy | 0.6667 | | |
| S0 | EV-B ReadinessCurrent / OnTime | 0.5000 / 0.5000 | | |
| S0 | EV-A ReadinessCurrent / OnTime | 1.0000 / 1.0000 | | |
| S1 | EV-B ReadinessOnTime · IB-001 잔여 | 1.0000 · 5 | | |
| S2 | OPT-T DelayDays / MarginDays / TotalCost | 1 / -1 / 55 | | |
| S2 | Breakeven OPT-T vs OPT-E PerDay | 85.00 | | |
| S3 | EV-B ReadinessCurrent | 1.0000 | | |
| S7a | EV-C ReadinessCurrent | 0.6667 | | |
| S7b | EV-C ReadinessCurrent | 1.0000 | | |

(전체 기대값 표: `docs/pbi-expected.md`. 위 값은 그 표에서 옮겼다. 줄 상태 문자열 `위험/정상`은 LineStatus 표에서 대조.)

C. 판단·산출
- 렌더링과 색·배치·가독성, 조건부 서식(`LineStatus`·`DataIncomplete` 칸 색), 3쪽 구성 유지 여부 판단.
- 캡처 PNG `out/pbi/*.png`, `.pbix` 내보내기(`backup/yyyymmdd-hhmm_` 복사)는 사용자 몫. 불일치가 있으면 모델(관계·측정값) 문제인지 Excel 결과 문제인지 가려 기록하고 결과 표 오류는 #8~#10으로 돌려보낸다.

## 정적 점검으로 확인한 것 / 확인하지 못한 것

확인함(`python -I verify/check_pbip.py` 위반 0건, `python -I verify/test_check_pbip.py` 통과):
- 모든 JSON 파싱, UTF-8 BOM 없음, `$schema` URL·버전이 공식 저장소 최신 버전과 일치(근거: `docs/til/issue-15.md`).
- TMDL: 탭 들여쓰기, 표 8개·열이 계약서 7장 표와 같음, `sourceColumn` 일치, 측정값 7개(이름·허용 함수·참조 열), 관계 3개 단방향.
- 보고서: 쪽 3개, 시각 요소가 쓰는 표·열·측정값이 모델에 존재, 1쪽·2쪽 필수 요소 포함.

**확인하지 못함**: Desktop에서 열림, TMDL·PBIR 파싱 통과(스키마 `$ref` 전체를 유효성 검사하지 않았다), 새로 고침(Excel 시트 읽기), 측정값 실제 값, 시각 요소 렌더링·조건부 서식·필터 시각 요소(카드의 DQ 필터)의 동작, `version.json`의 `2.0.0` 값(공식 문서에 값 목록 없음, 스키마 패턴만 확인), `.platform` 파일 없음(선택 파일이라 만들지 않았다), 한글·공백 경로에서의 열림(`pbi` 경로 길이는 짧지만 저장소 폴더가 한글·공백).
위 항목이 실패하면 오류 위치를 알려 주면 텍스트를 고친다. 완료 조건 중 "S0…S7b에서 새로 고침 실행해 체크리스트에 기입", "필수 줄 없음·필터 0행 동작 확인", "모델 표 목록 캡처"는 **아직 안 됐다(사용자 확인 대기)**.

## 변경 파일
`pbi/**`(PBIP 프로젝트), `verify/check_pbip.py`, `verify/test_check_pbip.py`, `verify/pbi_expected.py`, `verify/test_pbi_expected.py`, `docs/pbi-expected.md`, `docs/powerbi-checklist.md`, `docs/til/issue-15.md`.
