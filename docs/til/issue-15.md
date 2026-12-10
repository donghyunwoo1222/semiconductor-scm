# TIL: Power BI 보조 보고서 (이슈 #15)

Power BI = Excel 결과 표를 읽어 그림으로 보여 주는 보조 화면. 계산은 하지 않는다(계산 단일 원천은 Excel Power Query).

## 목표
Excel 결과 표 8개를 읽는 모델, 관계 3개, 측정값 7개, 보고서 2~3쪽을 PBIP(텍스트 프로젝트)로 만들고, Power BI에서 열었을 때 값을 대조할 기대값 표와 사용자 확인 절차를 준비한다.

## 한 일
| 산출물 | 내용 |
|---|---|
| `pbi/SCM_Report.pbip` + `.SemanticModel` + `.Report` | TMDL 표 8개(시트 이름으로 읽음, 형식 지정만), 관계 3개(단방향), 측정값 7개, 매개변수 `ExcelPath`, PBIR 3쪽(운영 요약 / 위험 상세 / 대응 비교, 시각 요소 22개) |
| `verify/check_pbip.py`, `test_check_pbip.py` | 정적 점검. 열 이름은 계약서 7장 표에서 읽는다(복제하지 않음). 시험 11개(정상 + 변이 9: 스키마 버전, 열 누락, 공백 들여쓰기, 금지 DAX, DIVIDE 3번째 인수, 양방향 관계, 없는 필드, BOM, M 변환) |
| `verify/pbi_expected.py`, `test_pbi_expected.py` → `docs/pbi-expected.md` | 골든 S0·S1·S2·S3·S7a·S7b 결과 표 CSV(`spec_calc.py` 출력)에서 측정값 기대값을 계산. 시험 6개(이슈 본문 기준 숫자 포함) |
| `docs/powerbi-checklist.md` | 결정, 사용자 확인 절차, 판정표, 확인한/못 한 범위 |

`pq/`·`verify/spec_calc.py`·계약서·`golden.json`은 바꾸지 않았다.

## 근거 (공식 문서, 2026-12-09 확인)
- PBIP 개요: https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview (`.pbip`는 보고서 폴더를 가리키는 선택 파일, 외부 편집은 UTF-8 BOM 없음, 열 때 오류는 위치를 알려 줌)
- PBIR 보고서 폴더: https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report (`definition.pbir` 버전 4.0 이상이면 `definition/` 폴더 PBIR, `version.json`·`report.json`·`pages/`·`visual.json` 구조, 이름은 영문·숫자·`_`·`-`)
- 의미 모델 폴더: https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-dataset (`definition.pbism` 버전 4.0 이상이면 TMDL `definition/` 폴더)
- TMDL 문법: https://learn.microsoft.com/en-us/analysis-services/tmdl/tmdl-overview (탭 들여쓰기, `table/column/measure/partition ... = m`, `relationship` 블록의 `fromColumn/toColumn`, `ref table`, 공식 예시는 `relationship` 이름에 GUID)
- JSON 스키마 저장소(마이크로소프트 `json-schemas`, `gh api`로 폴더 목록을 읽어 확인한 최신): `pbipProperties 1.0.0`, `semanticModel/definitionProperties 1.0.0`, `report/definitionProperties 2.0.0`, `report/definition/report 3.3.0`, `page 2.1.0`, `pagesMetadata 1.1.0`, `visualContainer 2.13.0`(안에서 `visualConfiguration 2.8.0`, `semanticQuery 1.4.0`, `filterConfiguration 1.3.0`을 참조), `versionMetadata 1.0.0`. https://github.com/microsoft/json-schemas/tree/main/fabric
- 조건부 서식 식 `Conditional/Cases/Comparison`, `Aggregation.Function`(5 = null 아닌 값 개수) 형태는 같은 저장소 `semanticQuery 1.4.0` 스키마 정의에서 읽었다.

## 결정과 이유 (버린 대안)
- **텍스트로 직접 작성(PBIP/TMDL/PBIR)**: Desktop 화면 자동화가 금지라서. 대안 `.pbix` 단독은 Desktop을 클릭해야 만들 수 있어 못 한다. Desktop이 열지 못하면 사용자가 `.pbix`로 수동 구성(체크리스트 A-2).
- **측정값은 `Kpi` 표에**: 같은 이름의 열이 있는 표(`LineStatus[FillCurrent]`, `ResidualSupply[ResidualQty]`)에는 같은 이름의 측정값을 못 둔다. 측정값 표를 따로 만들면 모델이 9표가 된다. 버린 대안: 열 이름 바꾸기(계약서 열 이름 일치 깨짐).
- **시트 이름으로 읽기**: 결과 표의 표(ListObject) 이름이 실행마다/빌드마다 바뀌므로(`표_ExternalData_N`, `rt_<이름>`). 시트 맨 위 A1의 표만 있는 구조에 의존(#14 확인 구조).
- **카드 DQ 건수는 필터 시각 요소**, **Breakeven은 표**, **"자료 없음" 안내문 생략**: 측정값 7개 한정과 DAX 재계산 금지를 지키려고. 이슈 문구와 달라진 점이라 체크리스트 결정 사항에 적었다.
- **KPI 측정값의 자재 선택**: `SELECTEDVALUE(PartID, "ALL")` + 이벤트 필터 제거. 계약서에 없는 규칙이라 내가 정했고 사용자 확인이 필요하다.
- **쪽 수는 3쪽 유지**: 3쪽도 같은 방식의 표 2개라 추가 위험이 작다고 보았다. 단 Desktop에서 열어 보기 전이라 이 판단은 검증되지 않았다. 열기가 불안하면 3쪽 폴더(`response_compare`)를 지우고 `pages.json`의 `pageOrder`에서 빼면 2쪽이 된다(축소 방법만 기록, 축소하지는 않았다).
- **`themeCollection: {}`**: 기본 테마 리소스 파일을 만들지 않으려고. Desktop이 열 때 채우는지는 확인하지 못했다.

## 막힌 점과 해결
- 처음 만든 의미 모델에 `queryGroup`(정의 안 된 그룹)과 `discourageImplicitMeasures`(카드의 건수 집계를 막음)를 넣었다가 점검 설계 중 발견해 뺐다(점검기에 후자 검사 추가).
- 시험의 첫 기대값이 틀렸다: S0 `ResidualQty` 합은 0이 아니라 15(자재 재고 잔여 포함). 이슈의 "IB-001 잔여 0"은 행 단위 값이다. 기대값 표에 행별 잔여를 추가했다.
- 에이전트 도구가 한 줄에 `git`·`gh`가 섞인 복합 명령을 거부해 스크래치 스크립트로 나눠 실행했다.

## 검증 결과
- `python -I verify/check_pbip.py`: 위반 0건. `test_check_pbip.py` 11개, `test_pbi_expected.py` 6개 통과.
- 기대값 확인: S0 PART-001 KpiFillCurrent 0.7500, KpiInventoryAccuracy 0.6667, EV-B 0.5000/0.5000, EV-A 1.0000/1.0000, IB-001 잔여 0(S1에서 5), S1 EV-B 확보 전망 1.0000, S2 지연 1일·여유 -1·T 비용 55·손익분기 85.00, S3 EV-B 1.0000, S7a EV-C 0.6667, S7b 1.0000. 모두 이슈 본문 표와 같다. `FillCurrent`(줄 합)와 `KpiFillCurrent`(ALL)는 6개 상태 모두 같다(S0 0.7742).
- 이 값은 파이썬 계산이다. 아래 "Desktop 실측"에서 일부를 Power BI 화면과 대조했다.

### Desktop 실측 (2026-12-10, 사용자가 Power BI Desktop에서 확인, PR #48)
처음 열었을 때 정적 점검이 놓친 오류 4건이 나와 고쳤다.
1. `Excel.Workbook(File.Contents(ExcelPath), null, true)`: 두 번째 인수가 머리글 승격(`useHeaders`)이라 `true`여야 한다. `null`이면 첫 행이 열 이름이 되지 않아 "열을 찾을 수 없습니다"가 8개 표에서 났다.
2. 측정값 `KpiFillCurrent`·`KpiInventoryAccuracy`의 `Kpi[...]`: "'Kpi'의 구문이 잘못되었습니다". `'Kpi'[...]`로 따옴표 처리해 해결(다른 측정값은 `Kpi[...]` 참조가 없어 멀쩡했다).
3. 시각 요소 `stackedColumnChart`는 PBIR 이름이 아니다. 누적 세로 막대는 `columnChart`.
4. 표의 조건부 서식 규칙이 열을 집계 없이 참조해 "Projection at index 12 is invalid". 규칙의 열 참조를 `Aggregation`(Min)으로 감싸 해결.

열기·새로 고침·3쪽 렌더링이 되고 S0에서 화면 값이 기대값과 같았다: `KpiFillCurrent` 77.42%, `KpiInventoryAccuracy` 66.67%, EV-A 1.0, EV-B 0.5, EV-C 0.6667, EV-D 1.0, 손익분기 13.33, DQ 경고 1건.
**확인하지 못한 것**: 조건부 서식 색이 칠해지는지(첫 캡처에서 색이 없었다. 규칙의 `selector`에 `dataViewWildcard`를 보강해 다시 확인을 요청한 상태), 슬라이서 동작, S1~S8 상태, 영어 로캘.
- 사용한 스킬: `dataviz`, `ecc:dashboard-builder`를 읽고 적용(고정 색 순서·텍스트 라벨 병기·질문 중심 구성). `ui-ux-pro-max`는 읽지 않았다. `dataviz`의 색 검증 스크립트는 실행하지 않았다.

## 배운 점
- PBIP는 텍스트라 Git에서 보이지만 "형식이 맞다"와 "Desktop이 연다"는 다르다. 후자는 열어 봐야 안다.
- 측정값 이름과 열 이름은 같은 표 안에서 겹칠 수 없다.

## 업무 지식
- 확보율(현재) = 지금 가진 수량 ÷ 필요 수량. 확보 전망 = 필요일까지 들어올 것으로 보이는 수량 기준 비율. 이벤트 준비율 = 필수 줄 확보율의 최솟값(제일 못 갖춘 줄이 이벤트를 결정).
- 손익분기 단가 = 두 대응안의 총비용이 같아지는 하루 지연 손실액(가상 가정 20만원/일).

## 다음
- 사용자: `docs/powerbi-checklist.md` 절차(E2), 값 대조, 캡처, `.pbix` 내보내기, `KpiFillCurrent` 선택 규칙 확인.
- 오케스트레이터: PR 검토·머지.

3줄 요약
1. PBIP 프로젝트(표 8, 관계 3, 측정값 7, 3쪽)와 정적 점검기·기대값 표를 만들었다.
2. 정적 점검 위반 0건, 단위 시험 17개 통과, S0~S7b 기대값이 이슈 본문 숫자와 일치(파이썬 계산).
3. Desktop에서 열기·새로 고침·렌더링·값 대조는 확인하지 못했다(사용자 E2). 계약서에 없는 KPI 자재 선택 규칙을 내가 정했다.
