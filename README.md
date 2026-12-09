# semiconductor-scm

반도체 장비 설치·업그레이드에 필요한 자재가 제때 모이는지 미리 확인하고, 부족이 생기면 센터 간 이관·긴급 조달·일정 조정 중 무엇이 나은지 비교하는 프로토타입입니다.

> **이 프로젝트의 모든 숫자·이름은 가상(시나리오) 데이터입니다.** 실제 회사·고객 데이터와 무관하며, 반도체 장비사의 가상 상황을 가정했습니다. 지연 손실 단가 20만원/일은 **가정값**(실측 아님)입니다.

```
Excel 입력 표 10개 → Power Query 순차 배정 → 위험 판정·대응안 비교 → Excel 대시보드(기준 화면) / Power BI(보조, 미확인)
                                      ↘ Python 검증기(별도 계산)가 같은 입력을 다시 계산해 표 8개를 행 단위로 대조
```

- 명세(기준 문서): [`docs/P0_설계계약서.md`](docs/P0_설계계약서.md) — 계산 규칙을 바꾸려면 이 문서를 먼저 고칩니다.
- 작업 규칙: [`CLAUDE.md`](CLAUDE.md)
- 시연 대본: [`docs/demo_script.md`](docs/demo_script.md) · 데이터 사전: [`docs/data_dictionary.md`](docs/data_dictionary.md) · 설명서: [`docs/explain/`](docs/explain/)

## 요구 환경

| 필요한 것 | 확인한 버전(이 저장소를 만든 PC) | 비고 |
|---|---|---|
| Windows + Microsoft Excel(데스크톱) | Excel 16.0 build 20625 | 새로 고침·대시보드가 Excel COM으로 동작. **다른 Excel 버전은 확인하지 못했다.** |
| Windows PowerShell 5.1 | 5.1 | 스크립트는 `powershell -NoProfile -File ...`로 실행 |
| Python 3 (표준 라이브러리만) | 3.14.8 | 추가 설치 패키지 없음. `python -I`로 실행. 다른 Python 버전은 확인하지 못했다. |
| Git | | 저장소 복제용 |
| Power BI Desktop (선택) | 실행만 확인(`docs/env-check.md` E1, 빈 보고서) | `pbi/` 프로젝트(PBIP)는 텍스트로 작성만 했고 **Desktop에서 열거나 새로 고친 적이 없다(E2 미확인).** |

경로에 한글·공백이 있어도 되도록 스크립트를 따옴표 경로로 작성했습니다. 시스템 지역은 ko-KR에서만 확인했습니다(영문 지역은 확인하지 못했다).

## 실행 방법

모든 명령은 저장소 루트에서 **PowerShell**로 실행합니다(Git Bash 실행은 확인하지 못했습니다). `.xlsx`는 Git으로 추적하지 않으므로(`.gitignore`) 저장소를 복제하면 통합문서가 없습니다. 제출용 `SCM_Workbench.xlsx`를 받았다면 1단계를 건너뛰고 2단계부터 하세요.

### 1. 통합문서 만들기 (저장소만으로, 약 3.5분: 새 폴더 재현 시험에서 쿼리 주입 204초 측정)

순서가 중요합니다: 입력 적재 → 쿼리 주입 → 대시보드(주입이 결과 표 시트를 지우고 다시 만들기 때문).

```powershell
New-Item -ItemType Directory -Force work\final | Out-Null
powershell -NoProfile -File verify\load_csv.ps1 -Workbook work\final\SCM_Workbench.xlsx -CsvDir data\csv\golden\S0 -Create
powershell -NoProfile -File verify\inject_queries.ps1 -Workbook work\final\SCM_Workbench.xlsx -PqDir pq
powershell -NoProfile -File verify\build_dashboard.ps1 -Workbook work\final\SCM_Workbench.xlsx
powershell -NoProfile -File verify\add_usage_sheet.ps1 -Workbook work\final\SCM_Workbench.xlsx
```


### 2. 열기와 새로 고침
1. `SCM_Workbench.xlsx`를 열고 "편집 사용"을 누릅니다. 첫 시트 `사용법`에 같은 안내가 있습니다.
2. 데이터 탭 → **모두 새로 고침**. 이 PC에서 한 번에 약 3.5분(203~238초 측정) 걸렸습니다. 끝날 때까지 다른 조작을 하지 않습니다.
3. `Dashboard` 시트에서 값을 봅니다. S0(기본 입력)의 기대 화면은 [`docs/demo_script.md`](docs/demo_script.md) 구간 1입니다.

### 3. 상태 전환 (S0 → S1 예)
- 손으로: `in_ResponseOptions` 시트에서 OPT-T 행(2행)의 `Status`(T열)를 `Selected`로 고치고 저장 → 모두 새로 고침 → `Dashboard`에서 EV-B 전망이 100%로 바뀌는지 확인.
- 스크립트로: 작업 사본에 상태 패치를 적용합니다(`verify\states.json`이 패치 원천).
  ```powershell
  New-Item -ItemType Directory -Force work\demo | Out-Null
  Copy-Item work\final\SCM_Workbench.xlsx work\demo\SCM_Workbench.xlsx
  powershell -NoProfile -File verify\apply_state.ps1 -Workbook work\demo\SCM_Workbench.xlsx -State S1
  ```
  그 뒤 위처럼 모두 새로 고침. **S0로 되돌리기**: `-State S0`로 같은 명령을 다시 실행(기본 입력 CSV를 다시 적재, 패치 없음)한 뒤 새로 고칩니다.
- 상태 목록(S0~S8)과 조작은 `사용법` 시트와 [`docs/demo_script.md`](docs/demo_script.md)에 있습니다.

### 4. 검증 재현
```powershell
# 단위 시험(Excel 불필요, 10개 파일)
Get-ChildItem verify\test_*.py | ForEach-Object { python -I $_.FullName }

# S0 하나만: 새로 고침 → 검증기 대사 → 대시보드 화면 대사 (작업 사본 필수, 약 3.5분)
New-Item -ItemType Directory -Force work\reg | Out-Null
Copy-Item work\final\SCM_Workbench.xlsx work\reg\SCM_Workbench.xlsx
powershell -NoProfile -File verify\run_regression.ps1 -States S0 -Workbook work\reg\SCM_Workbench.xlsx -OutDir out\regression -DashExport

# 골든 10상태 전부 + 대체 스키마(약 15~18분, 작업 사본 3개 병렬)
powershell -NoProfile -File verify\run_regression.ps1 -Workbook work\reg\SCM_Workbench.xlsx -OutDir out\regression -DashExport -Parallel 3
```
`run_regression.ps1`은 `-Workbook`에 준 파일을 직접 바꾸므로(상태 패치를 적용해 저장) **항상 작업 사본(`work\reg\`)을 넘깁니다.** 종료 코드 0이면 전부 통과, 1이면 하나라도 실패입니다. 결과는 `out\regression\summary.csv`와 콘솔 표입니다.

## 시연 흐름 (3분 본편, 상태별 분할 녹화)

| 구간 | 상태 | 보여 주는 것 |
|---|---|---|
| 도입 | S0 | 가상 시나리오 고지, 문제 한 줄 |
| 배정과 부족 | S0 | EV-A 100% 정상, EV-B 현재·전망 50% 위험, PART-001 합계 75%, 대응 비교 T 35 / E 120 / R 140 |
| 이관 선택 | S1 | OPT-T Selected → 새로 고침(실시간 1회) → EV-B 전망 100% |
| ETA 지연 | S2 | OPT-T ETA 12-12 → EV-B 위험 재발, 지연일 1, 여유일 −1, 손익분기 85 |
| 입고 완료 | S3 | AsOfDate 12-12, Received → EV-B 현재 100% |
| 반납 | S7a→S7b | EV-C 66.67% → 반납 검사 통과 후 100% |
| 마무리 | | 한계·검증 요약 |

상태를 바꿀 때마다 수정·저장·새로 고침이 필요해 영상은 상태별로 따로 녹화하고 기다리는 시간을 편집으로 잘랐습니다(자막으로 밝힘). 조작 단계·셀 위치·기대 수치는 [`docs/demo_script.md`](docs/demo_script.md)에 있습니다. 영상 파일(`out/demo/`)은 저장소에 넣지 않습니다.

## 검증 요약 (실제 실행한 값만)

2026-12-09에 이 PC에서 실행한 값입니다(실행하지 않은 것은 "확인하지 못했다"고 적었습니다).

| 검증 | 결과 |
|---|---|
| 단위 시험 `python -I verify/test_*.py` (Excel 불필요) | 10개 파일, 시험 202개 통과 |
| 골든 10상태 + 대체 스키마 회귀 `run_regression.ps1 -DashExport -Parallel 3` (최종 통합문서 사본) | 11/11 통과(골든 10 + 대체 스키마 검증기 1건), 요약 457행 중 PASS 423 / N/A 34 / FAIL 0. 상태별 새로 고침 1회 성공(재시도 0), 203~238초, 전체 929초 |
| 화면 ↔ 결과 표 ↔ 골든 대사 | 10상태 모두 일치(상태별 19~27칸), 오류 셀 0 |
| `사용법` 시트를 넣은 최종 통합문서로 S0 | 새로 고침 206초, 화면 대사 27/27 통과, 요약 49행 중 PASS 48 / N/A 1 / FAIL 0 |
| 변이 시험(일부러 결함을 넣어 검증이 잡는지, 이전 이슈 기록) | 9건 중 8건 잡고 1건 놓침(`docs/mutation-test.md`) |
| 이식성(이전 이슈 기록, 이번에 다시 실행하지 않음) | 골든 10 + 대체 스키마 10 = 20사례 통과. 무작위 seed 10개는 계약서 모호함 2유형만 다름(`docs/portability.md`) |

새 폴더 재현 시험: 저장소를 공백이 든 새 경로에 복제(`git clone`)해 이 README의 1·3·4단계 명령만 실행 → 통합문서 생성(약 3.5분), 단위 시험 10개 파일 통과, S0 회귀·화면 대사 통과(210초), S1 적용·새로 고침 후 EV-B 50.00%/100.00% 정상. 막힌 곳 없음(README에서 `work\demo` 폴더 생성 누락 1건은 미리 고침). 손으로 Excel을 여는 2단계는 하지 않았다.

확인하지 못한 것: 다른 Excel 버전, 영문 지역 설정, 다른 Python 버전, Power BI Desktop 열기, 대량 데이터 새로 고침 완료, 화면 육안 확인.

검증기(`verify/spec_calc.py`)는 쿼리(`pq/`)를 보지 않고 계약서만으로 작성한 독립 계산입니다. 골든 기대값(계약서 9.2)은 사용자 직접 검산 서명 전이라 `verified=false`입니다. 통과는 "계약서 9.2와 일치"이지 "서명된 정답"이 아닙니다.

## 한계
- 규칙 단순화(계약서 6.2, 6.3, 7장): 스냅샷 이후 소비·완료 이벤트 사용분 미반영, 도착한 대응안은 공용 재고, 늦은 로트가 앞 이벤트에 묶일 수 있음, 비필수 줄도 필수 줄과 같이 소진, 지연일은 "준비 간격 유지" 가정.
- 이식성은 열 이름·값을 1:1로 바꾸는 스키마까지입니다(계약서 1장). 조인·집계·단위 변환·BOM 등은 범위 밖입니다.
- 성능: 정상 크기 새로 고침 약 2~7분. 수요 300줄·1000줄 시험은 1800초 안에 끝나지 않았습니다(`docs/portability.md` 8장).
- 무작위 데이터 10개에서 쿼리와 검증기가 다른 곳이 2유형 있습니다(계약서가 한쪽을 강제하지 않음, 결정 대기: `docs/portability.md` 4장).
- 변이 시험 9건 중 8건을 잡고 1건(이벤트 준비율 최솟값→평균)은 골든 구조상 못 잡았습니다(무작위 데이터에서는 잡힘: `docs/mutation-test.md`, `docs/portability.md` 7장).
- Excel은 이 PC의 한 버전만 확인했습니다. Power BI는 열어 보지 못했습니다(`docs/powerbi-checklist.md`).
- 화면 가독성·색·PNG 캡처는 사용자 육안 확인 항목으로 남아 있습니다(`docs/dashboard-checklist.md`).

## 가정값과 실측값
| 구분 | 값 | 설명 |
|---|---|---|
| 가정(가상) | `DelayCostPerDay` = 20 (만원/일) | 입력값. 바꾸면 총비용만 변합니다. 대시보드에 `[가정]`으로 표시 |
| 가정(가상) | 지연일 = "필요일과 설치일의 준비 간격이 유지된다" | 계약서 6.5 |
| 입력(가상 샘플) | 재고, 수요, 입고, 반납, 대응안의 수량·날짜·비용 | 골든 입력(계약서 9.1) |
| 계산 | 준비율, 확보 전망, 총비용, 손익분기 | 쿼리가 계산하고 검증기가 다시 계산해 대조 |

날짜는 `yyyy-mm-dd`, 비율은 %(소수 둘째 자리), 비용은 만원(가상 가정)으로 표시합니다.

## 폴더 구조

| 경로 | 내용 | Git |
|---|---|---|
| `data/csv/golden/<상태>/` | 골든 입력 CSV(10상태) | 추적 |
| `data/csv/alt/`, `data/csv/random/seedN/` | 대체 스키마, 무작위 10개 | 추적 |
| `pq/` | Power Query M 텍스트(쿼리 44개 파일) | 추적 |
| `verify/` | 적재·주입·대시보드·회귀 스크립트, Python 검증기·시험, 골든 기대값 `golden.json`, 상태 패치 `states.json` | 추적 |
| `pbi/` | Power BI 프로젝트(PBIP/TMDL, 보조) | 추적 |
| `docs/` | 계약서, 시연 대본, 데이터 사전, 체크리스트, TIL(`til/`), 설명서(`explain/`) | 추적 |
| `work/` | 통합문서 작업 사본(`work/final`, `work/reg` 등) | 제외 |
| `backup/` | 최종 통합문서 백업 복사본 | 제외 |
| `out/` | 회귀 결과, 분할 녹화·최종 영상(`out/demo/`) | 제외 |
