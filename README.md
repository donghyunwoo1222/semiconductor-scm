# semiconductor-scm: 장비 설치 자재 부족 조기 경보와 대응안 비용 비교

반도체 장비 설치·업그레이드 일정마다 필요한 자재가 **필요일까지 모이는지** 미리 확인하고, 부족하면 **센터 간 이관·긴급 조달·일정 조정** 중 무엇이 비용상 나은지 숫자로 비교하는 Excel 기반 프로토타입입니다.

> **모든 숫자·이름은 가상(시나리오) 데이터입니다.** 실제 회사·고객 데이터와 무관합니다. 지연 손실 단가 20만원/일은 **가정값**(실측 아님)입니다.

## 30초 요약: 이 도구가 내는 판단

| 단계 | 기본 시나리오(S0, 기준일 2026-12-07)에서 나온 값 |
|---|---|
| **상황** | 설치 EV-B는 12-11까지 PART-001이 10개 필요한데, 주창고 15개 중 10개는 먼저 잡힌 설치 EV-A로 가고 **5개만 확보**(현재 준비율 50%). 정기 입고 5개는 12-14 도착이라 필요일보다 3일 늦음 → **확보 전망도 50%, 위험** |
| **판단** | 부족 5개를 메울 대응안 3개를 같은 기준(총비용 = 추가 비용 + 지연일 × 지연 단가)으로 비교: 보조센터 이관 **35**, 긴급 조달 **120**, 설치 3일 연기 **140** (만원, 가상) |
| **권고** | **이관 선택** → EV-B 확보 전망 100%(정상). 이관 도착이 하루 밀리면(12-12, 시나리오 S2) 이관 총비용 55가 되고, **하루 지연 손실이 85만원을 넘을 때부터는 긴급 조달이 더 싸다**(손익분기). 가정 단가 20은 이보다 훨씬 작으므로 이관 유지 |

같은 내용을 상사 보고 형식(상황·영향·대응안·권고·다음 조치)으로 쓴 영문 상황 보고가 제출용 PDF 5쪽에 있습니다(원본 [`docs/summary/summary.md`](docs/summary/summary.md)).

### 대시보드 (Excel, 기준 화면)

**S0 기본 입력**: EV-B 현재 50% / 전망 50% **위험**, 대응안 총비용 이관 35 · 긴급 120 · 연기 140, 손익분기표

![S0 기본 입력 대시보드](docs/img/dashboard_S0.png)

**S1 이관(OPT-T) 선택 후 새로 고침**: EV-B 전망 100% **정상**(현재는 이관분 도착 전이라 50% 그대로)

![S1 이관 선택 후 대시보드](docs/img/dashboard_S1.png)

## SCM 업무로 보면

| 업무 질문 | 이 프로젝트가 하는 일 |
|---|---|
| 이 설치를 그날 시작할 수 있나? (결품 조기 경보) | 설치별로 필수 자재 줄의 충족률 중 **가장 낮은 값**을 준비율로 씁니다. 부품 하나만 없어도 설치는 멈추기 때문입니다. "지금 있는 것"(현재 준비율)과 "필요일까지 들어올 것"(확보 전망)을 나눠 봅니다. |
| 늦게 오는 입고는 어떻게 보나? | 입고예정도 배정하되 필요일보다 늦으면 **정시로 세지 않습니다**. 도착일(ETA)이 없는 물량은 "확인 필요"로 따로 표시합니다. |
| 이관·긴급·일정 조정 중 무엇을 고르나? | 세 안을 하나의 비용 기준으로 비교하고, **결론이 뒤집히는 지연 손실 단가(손익분기)**를 함께 보여 줍니다. 확률·준수율 같은 근거 없는 값은 만들지 않습니다. |
| 재고 숫자를 믿을 수 있나? (데이터 품질) | 규칙 10개(Q01~Q10)로 ETA 누락, 실사 차이, 이관 가능량 초과, ETA 경과 미입고, 검사 대기 반납 등을 잡아 **경고·오류·격리**로 표시합니다. 검사에 통과하지 않은 반납품은 가용 재고로 세지 않습니다. |
| 재고 정확도는? | 최신 실사(장부 vs 실물)가 허용 오차 안인 품목 비율을 KPI로 보여 줍니다(S0: 66.67%). |
| 다른 시스템 데이터에도 쓸 수 있나? | 열 이름·코드 값이 다른 입력도 매핑 표(`ColumnMap`, `ValueMap`)만 바꿔 같은 결과를 냅니다(쿼리 수정 없음). |

## 결과를 믿을 수 있는 이유

- **계산은 규칙이, 확인은 따로**: 화면 숫자는 Excel Power Query가 정해진 순서 규칙(재고 → 대응안 → 입고예정)으로 계산합니다. 같은 입력을 **명세서만 보고 따로 만든 Python 검증기**가 다시 계산해 결과 표 8개를 행 단위로 맞춰 봅니다(대사).
- **2026-12-10 실행 결과**: 손으로 계산한 기대값이 있는 시나리오 10개(골든) **10/10 일치**, 열 이름·코드가 다른 입력 **11/11 통과**, 무작위 데이터 10개 **10/10 일치(차이 0)**, 단위 시험 **202개 통과**. 일부러 결함을 넣은 시험(변이 시험)에서 검증이 결함을 잡는지도 확인했습니다([`docs/mutation-test.md`](docs/mutation-test.md)).
- **Power BI(보조 화면)**: Desktop에서 열고 새로 고쳐 3쪽이 표시되고, S0 값이 Excel과 같음을 확인했습니다(재고 정확도 66.67%, 현재 확보율 77.42%).
- AI는 코드·문서 작성을 도왔을 뿐, 화면의 어떤 숫자도 AI가 만들지 않습니다. 같은 입력이면 항상 같은 결과입니다.

## 실데이터로 확장하면 (한계)

- **규모**: 기본 시나리오는 설치 4건·자재 3종·수요 4줄입니다. 수요 300줄 이상은 새로 고침이 30분 안에 끝나지 않았습니다. 실무 규모에는 배정 단계를 나누는 재설계가 필요합니다.
- **연결**: ERP 등에서 꺼낸 데이터를 이 입력 표 형식으로 맞추는 변환(어댑터)이 필요합니다. 지금은 열 이름·코드 값을 1:1로 바꾸는 수준까지만 지원합니다(여러 표 조인, BOM, 로트·시리얼은 범위 밖).
- **규칙 단순화**: 기준일 이후 출고는 반영하지 않고, 도착한 대응안은 공용 재고가 되며, 지연일은 "준비 간격 유지"를 가정합니다(명세 6장).
- **확인하지 못한 것**: 다른 Excel·Python 버전, 영어 지역 설정, Power BI의 조건부 서식 색·슬라이서·S0 외 상태. 골든 기대값은 사용자 직접 검산 서명 전(`verified=false`)이라 통과는 "명세와 일치"입니다.

## 용어

| 용어 | 뜻 |
|---|---|
| 이벤트 | 설치·업그레이드 일정 한 건(EV-A 등) |
| 현재 준비율 | 지금 가진 재고로 채운 비율 |
| 확보 전망 | 필요일까지 들어올 물량(정시 입고·대응안)까지 넣은 비율 |
| 위험 / 확인 필요 | 필요일까지 못 채움 / 도착일 미정 물량을 넣으면 채워짐 |
| 손익분기 | 두 대응안의 총비용이 같아지는 하루 지연 손실 단가. 이 값을 넘으면 결론이 바뀜 |
| 골든 | 손으로 계산해 둔 기대값이 있는 시나리오 10개(S0~S8) |
| 대사 | 두 계산 결과를 행 단위로 맞춰 보는 일 |

## 문서

- 명세(계산 규칙의 기준): [`docs/P0_설계계약서.md`](docs/P0_설계계약서.md)
- 시연 대본(3분 영상): [`docs/demo_script.md`](docs/demo_script.md) · 면접 설명: [`docs/explain/`](docs/explain/) · 데이터 사전: [`docs/data_dictionary.md`](docs/data_dictionary.md)
- 단계별 작업 기록(TIL): [`docs/til/`](docs/til/) · Power BI 확인 기록: [`docs/powerbi-checklist.md`](docs/powerbi-checklist.md)

---

## 개발자용: 실행과 재현

```
Excel 입력 표 10개 → Power Query 순차 배정 → 위험 판정·대응안 비교 → Excel 대시보드(기준 화면) / Power BI(보조)
                                      ↘ Python 검증기(별도 계산)가 같은 입력을 다시 계산해 표 8개를 행 단위로 대조
```

### 요구 환경

| 필요한 것 | 확인한 버전(이 저장소를 만든 PC) | 비고 |
|---|---|---|
| Windows + Microsoft Excel(데스크톱) | Excel 16.0 build 20625 | 새로 고침·대시보드가 Excel COM으로 동작. **다른 Excel 버전은 확인하지 못했다.** 이 버전에는 동적 배열 함수가 없어 호환 수식(`INDEX`·`MATCH`)을 썼다. |
| Windows PowerShell 5.1 | 5.1 | 스크립트는 `powershell -NoProfile -File ...`로 실행 |
| Python 3 (표준 라이브러리만) | 3.14.8 | 추가 설치 패키지 없음. `python -I`로 실행. 다른 Python 버전은 확인하지 못했다. |
| Git | | 저장소 복제용 |
| Power BI Desktop (선택) | Store판 | `pbi/SCM_Report.pbip`를 열고 매개변수 `ExcelPath`를 통합문서의 **절대 경로**로 바꾼 뒤 새로 고친다([`docs/powerbi-checklist.md`](docs/powerbi-checklist.md)). |

경로에 한글·공백이 있어도 되도록 스크립트를 따옴표 경로로 작성했습니다. 시스템 지역은 ko-KR에서만 확인했습니다.

### 1. 통합문서 만들기 (저장소만으로, 약 3.5분)

`.xlsx`는 Git으로 추적하지 않으므로(`.gitignore`) 저장소를 복제하면 통합문서가 없습니다. 제출용 `SCM_Workbench.xlsx`를 받았다면 2단계부터 하세요. 순서가 중요합니다: 입력 적재 → 쿼리 주입 → 대시보드(주입이 결과 표 시트를 지우고 다시 만들기 때문).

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
3. `Dashboard` 시트에서 값을 봅니다. S0의 기대 화면은 [`docs/demo_script.md`](docs/demo_script.md) 구간 1입니다.

### 3. 상태 전환 (S0 → S1 예)
- 손으로: `in_ResponseOptions` 시트에서 OPT-T 행(2행)의 `Status`(T열)를 `Selected`로 고치고 저장 → 모두 새로 고침 → `Dashboard`에서 EV-B 전망이 100%로 바뀌는지 확인.
- 스크립트로: 작업 사본에 상태 패치를 적용합니다(`verify\states.json`이 패치 원천).
  ```powershell
  New-Item -ItemType Directory -Force work\demo | Out-Null
  Copy-Item work\final\SCM_Workbench.xlsx work\demo\SCM_Workbench.xlsx
  powershell -NoProfile -File verify\apply_state.ps1 -Workbook work\demo\SCM_Workbench.xlsx -State S1
  ```
  그 뒤 모두 새로 고침. **S0로 되돌리기**: `-State S0`로 같은 명령을 다시 실행한 뒤 새로 고칩니다.
- 상태 목록(S0~S8)과 조작은 `사용법` 시트와 [`docs/demo_script.md`](docs/demo_script.md)에 있습니다.

### 4. 검증 재현
```powershell
# 단위 시험(Excel 불필요, 10개 파일)
Get-ChildItem verify\test_*.py | ForEach-Object { python -I $_.FullName }

# S0 하나만: 새로 고침 → 검증기 대사 → 대시보드 화면 대사 (작업 사본 필수, 약 3.5분)
New-Item -ItemType Directory -Force work\reg | Out-Null
Copy-Item work\final\SCM_Workbench.xlsx work\reg\SCM_Workbench.xlsx
powershell -NoProfile -File verify\run_regression.ps1 -States S0 -Workbook work\reg\SCM_Workbench.xlsx -OutDir out\regression -DashExport

# 골든 10상태 + 대체 스키마(약 15~18분, 작업 사본 3개 병렬). 무작위 데이터는 -Seeds 1..10 추가
powershell -NoProfile -File verify\run_regression.ps1 -Workbook work\reg\SCM_Workbench.xlsx -OutDir out\regression -Schema Both -Parallel 3
```
`run_regression.ps1`은 `-Workbook`에 준 파일을 직접 바꾸므로(상태 패치를 적용해 저장) **항상 작업 사본(`work\reg\`)을 넘깁니다.** 종료 코드 0이면 전부 통과, 1이면 하나라도 실패입니다. 결과는 `<OutDir>\summary.csv`와 콘솔 표입니다.

### 검증 기록 (실제 실행한 값만)

| 검증 | 결과 | 실행일 |
|---|---|---|
| 단위 시험 `python -I verify/test_*.py` | 10개 파일, 202개 통과 | 2026-12-10 |
| 골든 S0~S8(S7a·S7b 포함) 회귀 | 10/10 통과 | 2026-12-10 |
| 대체 스키마(ALT-S0~S8 + 검증기 대조) | 11/11 통과 | 2026-12-10 |
| 무작위 seed 1~10 | 10/10 통과, 쿼리 ↔ 검증기 차이 0 | 2026-12-10 |
| 음성 사례(매핑 누락, 공백 코드, 기본키 중복 등) 5건 | 5/5 기대대로(매핑 누락은 의도한 새로 고침 실패) | 2026-12-10 |
| 변이 시험 | 골든만으로는 9건 중 8건 검출. 놓친 1건(준비율 최솟값→평균)은 무작위 seed 1·5에서 검출 | 2026-12-09, M4 재실행 2026-12-10 |
| 화면 ↔ 결과 표 ↔ 골든 대사(`-DashExport`) | 10상태 모두 일치, 오류 셀 0 | 2026-12-09 |
| 새 폴더 재현(공백 경로에 `git clone` 후 이 절의 명령만) | 통합문서 생성, 단위 시험, S0 회귀·화면 대사, S1 전환 통과 | 2026-12-09 |
| Power BI Desktop | 열림·새로 고침·3쪽 표시, S0 값 일치 | 2026-12-10 |

검증기(`verify/spec_calc.py`)는 쿼리(`pq/`)를 보지 않고 명세만으로 작성한 독립 계산입니다.

### 가정값과 실측값
| 구분 | 값 | 설명 |
|---|---|---|
| 가정(가상) | `DelayCostPerDay` = 20 (만원/일) | 입력값. 바꾸면 총비용만 변합니다. 대시보드에 `[가정]`으로 표시 |
| 가정(가상) | 지연일 = "필요일과 설치일의 준비 간격이 유지된다" | 명세 6.5 |
| 입력(가상 샘플) | 재고, 수요, 입고, 반납, 대응안의 수량·날짜·비용 | 골든 입력(명세 9.1) |
| 계산 | 준비율, 확보 전망, 총비용, 손익분기 | 쿼리가 계산하고 검증기가 다시 계산해 대조 |

날짜는 `yyyy-mm-dd`, 비율은 %(소수 둘째 자리), 비용은 만원(가상 가정)으로 표시합니다.

### 폴더 구조

| 경로 | 내용 | Git |
|---|---|---|
| `data/csv/golden/<상태>/` | 골든 입력 CSV(10상태) | 추적 |
| `data/csv/alt/`, `data/csv/random/seedN/` | 대체 스키마, 무작위 10개 | 추적 |
| `pq/` | Power Query M 텍스트 | 추적 |
| `verify/` | 적재·주입·대시보드·회귀 스크립트, Python 검증기·시험, 골든 기대값 `golden.json`, 상태 패치 `states.json` | 추적 |
| `pbi/` | Power BI 프로젝트(PBIP/TMDL, 보조) | 추적 |
| `docs/` | 명세, 시연 대본, 데이터 사전, 체크리스트, TIL(`til/`), 설명서(`explain/`), README 그림(`img/`) | 추적 |
| `work/` | 통합문서 작업 사본 | 제외 |
| `backup/` | 최종 통합문서 백업 복사본 | 제외 |
| `out/` | 회귀 결과, 제출용 PDF, 영상(`out/demo/`) | 제외 |
