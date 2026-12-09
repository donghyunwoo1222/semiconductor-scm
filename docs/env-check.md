# 환경 점검 기록 (P0.5, 이슈 #2)

시험일 2026-12-08. 시험 PC는 Windows 11 한국어 로캘(ko-KR)이다. 시험용 임시 파일은 `work\env-check\`에 두었고(Git 제외) 저장소에 올리지 않는다.
실행한 것만 적었고, 실행하지 못한 것은 "확인하지 못했다"로 적었다.

## 요약

| 항목 | 내용 | 판정 |
|---|---|---|
| E1 | Power BI Desktop 첫 실행·빈 보고서 | 합격 |
| E2 | PBIP/TMDL 저장 | 미확인 |
| E3 | Excel COM 쿼리 주입·새로 고침·저장 (A 10 + B 5 = 15) | 합격 |
| E4 | 한글·공백 경로 UTF-8 (PowerShell → Python) | 합격 |
| E5 | M 날짜 invariant 파싱 (지역 설정 ko-KR / en-US 비교) | 미확인 (절반만 시험) |
| E6 | 화면 녹화 1080p 30초 | 미확인 |

합계: 합격 3, 불합격 0, 미확인 3.

후행 이슈에 주는 결론
- #5: COM 방식(E3)을 그대로 쓴다. 단, 새로 고침 직후 값을 읽거나 저장하려면 백그라운드 새로 고침을 끄고 `CalculateUntilAsyncQueriesDone`을 호출해야 한다(E3 음성 사례로 확인). 한글·공백 경로는 따옴표로 감싸고 파일은 UTF-8로 쓴다(E4). Python 출력의 콘솔 인코딩에 주의한다(E4).
- #15: PBIP 저장 여부는 확인하지 못했다. 사람이 `파일 > 다른 이름으로 저장`에서 `.pbip` 형식이 있는지 확인해야 한다. 확인 전에는 계약서 대안(보조 `.pbix` + `backup\` 복사)을 기본으로 가정한다.
- #16: 녹화 도구 동작은 확인하지 못했다. 사람이 Windows 캡처 도구 또는 Win+G로 30초를 녹화해 해상도를 확인해야 한다.

## 공통 환경 버전

| 구성 | 버전 | 확인 명령 |
|---|---|---|
| Excel | 16.0 (빌드 20625, Microsoft 365 설치형) | `(New-Object -ComObject Excel.Application).Version` / `.Build` |
| Power BI Desktop | 2.160.1233.0 (Microsoft Store판) | `(Get-AppxPackage Microsoft.MicrosoftPowerBIDesktop).Version` |
| PowerShell | 5.1.26100.9818 | `$PSVersionTable.PSVersion` |
| Python | 3.14.8 | `python --version` |
| 지역·화면 | 사용자 지역 ko-KR. 모니터 2개: 주 1707x1067, 보조 1920x1080 | `Get-Culture`, `[Windows.Forms.Screen]::AllScreens` |

시험 경로: 저장소 작업 폴더 하위 `work\env-check\`. 이슈가 지정한 `C:\dev\반도체 scm\work\env-check\`와 같은 한글·공백 루트(`반도체 scm`) 아래이며, 작업 폴더가 격리 워크트리라 중간에 `.claude\worktrees\<작업명>\`이 더 들어간다. 계약서 경로 자체(`C:\dev\반도체 scm\work\...`)에 직접 쓰는 시험은 하지 않았다.

---

### E1 Power BI Desktop 첫 실행·로그인
- 일시: 2026-12-08
- 버전: Power BI Desktop 2.160.1233.0 / Excel 16.0 / PowerShell 5.1.26100.9818 / Python 3.14.8
- 실행한 명령 또는 조작:
  - `Start-Process "shell:AppsFolder\<패키지 패밀리>!Microsoft.MicrosoftPowerBIDesktop"` 로 실행.
  - 5초 간격 12회(60초) `Get-Process PBIDesktop`으로 프로세스·창 제목·응답 여부 확인.
  - Windows UI 자동화(UIAutomation)로 창의 버튼·탭 이름만 읽음(클릭·입력은 하지 않음).
- 관찰 결과: 5초 시점부터 60초까지 프로세스가 있고 `Responding=True`, 창 제목 `제목 없음 - Power BI Desktop`. 리본(홈·삽입·모델링·보기·도움말), `데이터 가져오기`, `Excel 통합 문서`, `새 측정값`, 보고서 보기·테이블 보기·모델 보기·DAX 쿼리 보기·`TMDL 보기` 탭이 보였다. 로그인·약관·사용 통계 동의 창은 뜨지 않았고, 우측 상단에 `로그인` 버튼이 있으나 누르지 않았다(계정 입력은 하지 않음). 시험 후 앱을 닫고 프로세스를 정리했다.
- 판정: 합격
- 실패 시 대안 또는 범위 축소안: 해당 없음. 한계: 화면 캡처로 눈으로 본 것이 아니라 프로세스 상태와 UI 자동화 정보로 판단했다. 시험 중 새 보고서를 실제로 편집·저장하지는 않았다.

### E2 PBIP/TMDL 저장
- 일시: 2026-12-08
- 버전: Power BI Desktop 2.160.1233.0
- 실행한 명령 또는 조작:
  - UI 자동화로 `파일` 탭을 열어 메뉴를 읽음. `열기`, `저장`, `다른 이름으로 저장`, `내보내기`, `옵션 및 설정`, `정보` 항목이 있었다.
  - `다른 이름으로 저장` 선택까지는 했으나 이후 화면에 저장 대화 상자가 나타나지 않아(자동화로 잡히지 않음) 파일 형식 목록을 보지 못했다.
  - 키 입력을 보내 저장 창을 열려던 시도는, 대상 창에 포커스를 줄 수 없어(`SetFocus` 오류) 다른 앱 창으로 갈 위험이 있다고 판단해 중단했다. 이 시도의 키 입력은 포커스가 있던 다른 앱으로 한 번 전달되었다(보고서 저장과 무관).
- 관찰 결과: `.pbip` 파일, `*.SemanticModel`·`*.Report` 폴더, `.tmdl` 파일은 **하나도 만들어 보지 못했다**. 간접 증거로 이 버전에는 `TMDL 보기` 탭("TMDL로 모델 편집")이 있다. 이것은 PBIP 저장 지원의 증거가 아니라 TMDL 편집 기능이 있다는 정도다. `옵션 > 미리 보기 기능`의 PBIP 항목은 열어 보지 못했다.
- 판정: 미확인 (확인하지 못했다)
- 실패 시 대안 또는 범위 축소안: 사람이 직접 `파일 > 다른 이름으로 저장`에서 형식에 `Power BI 프로젝트(.pbip)`가 있는지 보고, 없으면 `파일 > 옵션 및 설정 > 옵션 > 미리 보기 기능`에서 프로젝트 저장 관련 항목을 켠 뒤 재시작해야 한다(이 경로는 일반 안내이며 이 PC에서 검증하지 않았다). 끝까지 안 되면 계약서 2장·11장의 대안(보조 `.pbix`만 쓰고 Git 추적은 `backup\` 복사)과 Power BI 2쪽 축소안을 따른다.

### E3 Excel COM 동작
- 일시: 2026-12-08
- 버전: Excel 16.0 (빌드 20625) / PowerShell 5.1.26100.9818
- 실행한 명령 또는 조작: `work\env-check\e3.ps1`(임시, 새 빈 통합문서만 사용, 날짜 사용 없음). 요지:
  ```
  $xl = New-Object -ComObject Excel.Application; $wb = $xl.Workbooks.Add()
  $wb.Queries.Add('S', 'let S = Table.FromRows({{"A",10},{"B",5}}, {"K","V"}) in S')
  $lo = $ws.ListObjects.Add(0, "OLEDB;Provider=Microsoft.Mashup.OleDb.1;Data Source=$Workbook$;Location=S;Extended Properties=""""", $true, 1, $ws.Range('A1'))
  $qt = $lo.QueryTable; $qt.CommandType = 2; $qt.CommandText = 'SELECT * FROM [S]'; $qt.BackgroundQuery = $false
  $qt.Refresh($false); $wb.RefreshAll(); $xl.CalculateUntilAsyncQueriesDone()
  $ws.Range('D1').Formula = '=SUM(B2:B3)'; $xl.Calculate()
  $wb.SaveAs("...\e3.xlsx", 51); $wb.Close($false); $xl.Quit()
  ```
- 관찰 결과(정상): `A1=K B1=V A2=A B2=10 A3=B B3=5 SUM=15`, `saved: True queries=1`. 즉 쿼리가 시트에 적재되었고 V 합계는 **15**였다. 통합문서가 저장되고 쿼리 1개가 들어 있었다.
- 음성 사례 1, 백그라운드 새로 고침 켬 + `CalculateUntilAsyncQueriesDone` 없음: 바로 읽으면 `A1=ExternalData_1: 데이터를 읽는 중... B1= A2= B2= A3= B3= SUM=0`. 값이 아직 갱신되지 않았다(대기 호출이 필요한 근거).
- 음성 사례 2, 같은 xlsx를 두 Excel 프로세스가 열기: 첫 프로세스 `ReadOnly=False`, 두 번째 프로세스 `ReadOnly=True`(오류 없이 읽기 전용으로 열림). 두 번째가 저장하면 덮어쓰기가 안 되므로 "한 세션만 저장" 규칙이 필요하다.
- 시험 후 Excel 프로세스가 `Quit` 뒤에도 잠시 남아 있어 강제 종료로 정리했다(스크립트는 `Quit` + `ReleaseComObject`를 호출했다).
- 판정: 합격
- 실패 시 대안 또는 범위 축소안: 해당 없음. 한계: 한 번의 단순 2행 합성 사례다. 쿼리 간 참조, 설정 표 연동, 대용량 새로 고침 시간은 시험하지 않았다. 일반적으로 새 인스턴스 `Quit` 후에도 프로세스가 남을 수 있으므로 #5의 스크립트는 종료 확인과 정리 단계를 포함한다.

### E4 한글·공백 경로 인코딩
- 일시: 2026-12-08
- 버전: PowerShell 5.1.26100.9818 / Python 3.14.8
- 실행한 명령 또는 조작(경로는 한글·공백 포함, 모두 따옴표 또는 변수 사용):
  ```
  [IO.File]::WriteAllText($f, "id,name`r`n1,반도체`r`n2,장비 설치`r`n", (New-Object Text.UTF8Encoding($false)))
  Get-Content -LiteralPath $f -Encoding UTF8
  python -I -c "import sys;t=open(sys.argv[1],encoding='utf-8',newline='').read();print(t.encode('unicode_escape').decode());print('반도체' in t)" $f
  ```
  추가로 Python이 쓰고 PowerShell이 읽는 반대 방향, 하위 폴더 `한글 공백 하위` 생성, 따옴표 없는 경로 사용도 시험했다.
- 관찰 결과:
  - 파일 바이트는 BOM 없는 UTF-8(`69 64 2C ... EB B0 98 EB 8F 84 EC B2 B4`, 즉 `반도체`가 `EB B0 98 EB 8F 84 EC B2 B4`).
  - PowerShell 읽기: `id,name | 1,반도체 | 2,장비 설치`.
  - Python(`-I`) 읽기: 코드포인트 `\ubc18\ub3c4\uccb4`, `'반도체' in t` 가 `True`. 즉 PowerShell → Python 왕복에서 한글이 같다.
  - Python이 쓴 파일(`k,v` / `반도체,1`)을 PowerShell이 `-Encoding UTF8`로 읽으면 `k,v | 반도체,1`로 같다.
  - 한글·공백 이름의 하위 폴더 생성 성공(`True`).
  - 주의: Python `stdout` 인코딩이 `cp949`(파일 시스템 인코딩은 `utf-8`)라서, 한글을 `print`하면 PowerShell 콘솔(UTF-8로 해석)에서 `�ݵ�ü`처럼 깨져 보인다. 파일 안의 값은 정상이고 화면 표시만 깨진 것이다. `-I` 옵션은 `PYTHONIOENCODING` 같은 환경 변수도 무시하므로 환경 변수로 고칠 수 없다.
  - 음성 사례, 따옴표 없는 공백 경로: `Get-Content C:\dev\반도체 scm\work\env-check\t.csv` → `A positional parameter cannot be found that accepts argument 'scm\work\env-check\t.csv'`로 실패.
- 판정: 합격
- 실패 시 대안 또는 범위 축소안: 해당 없음. 검증기와 스크립트 규칙: 파일은 항상 `encoding='utf-8'`(Python)·`-Encoding UTF8` 또는 BOM 없는 `UTF8Encoding`(PowerShell 5.1)으로 읽고 쓰며, 경로는 따옴표로 감싼다. 한글을 콘솔에 출력해 비교하지 말고 파일 안에서 비교하거나 `unicode_escape`로 출력한다. 한계: Excel COM이 만든 CSV(`SaveAs` 형식 62 UTF-8 CSV)를 한글 경로에서 Python이 읽는 시험은 하지 않았다. #5에서 확인한다.

### E5 M 날짜 invariant 파싱
- 일시: 2026-12-08
- 버전: Excel 16.0 (빌드 20625) / PowerShell 5.1.26100.9818
- 실행한 명령 또는 조작: `work\env-check\e5.ps1`(임시). E3과 같은 COM 방식으로 한 쿼리에 시험 사례 20개를 넣고, 결과는 `Date.ToText(..., [Format="yyyy-MM-dd", Culture="en-US"])`로 문자열화해 지역 설정의 영향을 받지 않게 읽었다. `try Date.FromText(...) otherwise "ERR"` 형태.
- 관찰 결과(시스템 지역 = ko-KR에서 실행):

  | 입력 | 옵션 | 결과 |
  |---|---|---|
  | `2026-12-07` | `Culture="en-US"` / `Culture=""` / `Culture="ko-KR"` / 인자 없음 | 모두 `2026-12-07` |
  | `2026-12-32` | `Culture="en-US"` / 인자 없음 | 모두 `ERR`(오류, `try ... otherwise`로 격리됨) |
  | 공란 | `Culture="en-US"` | `null`(`Date.FromText("")`가 `null`을 반환, 오류 아님) |
  | `2026/12/07` | `Culture="en-US"` / `Culture=""` | 모두 `2026-12-07`(파싱됨, 거부되지 않음) |
  | `12/07/2026` | en-US / `""` / ko-KR / 인자 없음 | 모두 `2026-12-07`(월/일/년 해석) |
  | `07/12/2026` | en-US / `""` / ko-KR / 인자 없음 | 모두 `2026-07-12`(월/일/년), fr-FR만 `2026-12-07`(일/월/년) |
  | `13/07/2026` | en-US / 인자 없음 | 모두 `ERR` |

  해석: 명시한 `Culture`가 결과를 정한다. 같은 `07/12/2026`이 culture에 따라 다른 날짜가 되므로 날짜 형식을 `yyyy-mm-dd`로 못 박는 근거가 된다. `yyyy-mm-dd`는 어떤 culture 값에서도 같았다.
- **시스템 지역 전환(영어로 바꾸기)은 시험하지 못했다.** `Set-Culture en-US`를 실행했으나 새 PowerShell 프로세스가 계속 `ko-KR`을 보고했고, 레지스트리 `LocaleName`만 `en-US`로 바뀌고 `Locale`(`00000412`)은 그대로인 어정쩡한 상태가 되었다. 그래서 en-US 실행분(`e5_en-US.txt`)도 사실은 ko-KR 상태에서 돈 것이다. 어정쩡한 상태는 `LocaleName`을 원래 값 `ko-KR`로 되돌려 복구했고(`Get-Culture`, 새 프로세스 모두 `ko-KR` 확인), 이후 더는 지역 설정을 건드리지 않았다.
- 판정: 미확인 (명시 culture 사용 시 결과 동일은 확인, 시스템 지역 전환 시험은 못 함)
- 실패 시 대안 또는 범위 축소안: 사람이 Windows 설정의 `시간 및 언어 > 언어 및 지역`에서 지역 형식을 영어(미국)로 바꾸고 로그아웃·재로그인한 뒤 `e5.ps1`을 다시 돌려 `e5_ko-KR.txt`와 비교하고 원래대로 돌려야 한다. 계약서 5장 규칙 1은 이 결과와 상관없이 `Culture="en-US"`(또는 `""`) 명시와 `yyyy-mm-dd` 고정 입력을 따르는 것이 안전하다(이번 시험에서 명시 culture는 모두 같은 결과였다). `Date.FromText`에 인자를 생략한 형태는 시스템 지역 의존 가능성이 있어 쓰지 않는다(이번엔 ko-KR에서만 시험해 차이를 보지 못했다).

### E6 화면 녹화 도구
- 일시: 2026-12-08
- 버전: 캡처 도구(`Microsoft.ScreenSketch` 11.2609.15.0), Xbox Game Bar(`Microsoft.XboxGamingOverlay` 7.326.11042.0) 설치 확인
- 실행한 명령 또는 조작: `Get-AppxPackage`로 도구 설치 확인, `[Windows.Forms.Screen]::AllScreens`로 화면 해상도 확인, 레지스트리 `GameDVR_Enabled` 확인, `Get-Command ffmpeg`.
- 관찰 결과: 도구는 설치되어 있고 `GameDVR_Enabled=1`. 화면은 두 개이며 주 모니터 1707x1067, 보조 모니터 1920x1080(보조만 1080p). `ffmpeg`는 없다(새로 설치하지 않았다). **녹화를 실제로 해 보지 않았다.** 캡처 도구·게임 바 녹화는 사람이 화면을 보며 조작해야 하고, 자동화로는 다른 창·개인 정보가 찍힐 위험이 있어 하지 않았다. 따라서 30초 녹화 파일, 해상도 1920x1080, 30fps 여부, 저장 위치와 파일 크기는 모두 확인하지 못했다.
- 판정: 미확인 (확인하지 못했다)
- 실패 시 대안 또는 범위 축소안: 사람이 시험용 창 하나(빈 Excel)를 보조 모니터 또는 1920x1080 창 크기로 놓고 캡처 도구 `녹화` 또는 Win+G로 30초 녹화한 뒤, 파일 속성의 프레임 너비·높이·프레임 속도와 저장 위치(보통 `%USERPROFILE%\Videos\Captures`)·크기를 기록한다. 주 모니터가 1707x1067이라 전체 화면 녹화는 1080p가 안 될 수 있다. 이 경우 1920x1080 보조 모니터에서 녹화하거나, 일부 창 녹화 후 편집에서 1080p로 맞추는 안을 쓴다. 영상은 저장소에 올리지 않는다.

---

## 변경 파일
- 신규: `docs/env-check.md`, `docs/til/issue-2.md`
- 임시, 저장소 제외(Git 무시): `work/env-check/` 아래 `e3.ps1`, `e5.ps1`, `e3.xlsx`, `t.csv`, `py.csv`, `e5_*.txt`, 한글·공백 하위 폴더
- `data/SCM_Workbench.xlsx`, `docs/P0_설계계약서.md`, `verify/`는 건드리지 않았다.

## 시험 중 건드린 PC 설정과 복구
- 사용자 지역 설정 `Set-Culture`를 시험하다 `LocaleName`이 `en-US`로 어긋났고, 원래 값 `ko-KR`로 복구했다(E5 참고).
- Excel·Power BI Desktop 프로세스는 시험 후 모두 정리했다.

---

## E5 보충: 지역 설정(ko-KR) 근거와 영어 지역 비교 절차서 (이슈 #13)

시험 PC는 지역 ko-KR이다. 이 프로젝트가 "지역에 따라 값이 달라지지 않는다"고 말하는 근거와, 아직 확인하지 못한 부분, 사용자가 직접 할 영어 지역 비교 절차를 정리한다. **에이전트는 PC 지역 설정을 바꾸지 않는다(이 절은 절차서이고 실행하지 않았다).**

### 지역에 의존하지 않도록 코드에 박아 둔 것(확인한 것)
| 항목 | 근거(파일) | 비고 |
|---|---|---|
| 날짜 파싱 | `pq/fn_ParseDate.pq`: 글자는 `yyyy-MM-dd` 모양(숫자·하이픈 위치)을 먼저 검사하고 `Date.FromText(..., [Format="yyyy-MM-dd", Culture="en-US"])`만 쓴다 | E5 표: 명시 culture는 ko-KR에서 모두 같은 결과 |
| 정수 파싱 | `pq/fn_ParseInt.pq`: 숫자만 허용하고 `Number.FromText(t, "en-US")` | 천 단위 구분·소수 쉼표는 형식 오류로 격리 |
| 대문자·숫자→글자 | `Text.Upper(x, "en-US")`, `Number.ToText(x, "G", "en-US")` (`fn_Norm`, `fn_ApplyMaps` 등 13개 파일에서 `en-US` 지정) | 터키어 I 문제 같은 지역별 대문자 규칙을 피한다 |
| 지역 의존 함수 | `pq/`에서 culture 없는 `Text.From`·`Date.ToText`·`Number.From`·`Date.From` 사용을 검색했으나 없다(`grep` 결과 0건) | 이 검색은 문자열 검색이라 암묵 변환까지 보증하지는 않는다 |
| 적재 | `verify/load_csv.ps1`: 날짜 `TryParseExact(..., 'yyyy-MM-dd', InvariantCulture)`, 정수 `InvariantCulture`. 대체 스키마는 전부 텍스트 | 셀 서식은 `yyyy-mm-dd`·`0`·`@` 고정 |
| 내보내기 | `verify/refresh_export.ps1`: 숫자 `ToString('R', InvariantCulture)`, 날짜 `yyyy-MM-dd` | |
| 검증기·대사 | Python `csv`·`decimal`·`datetime.date.fromisoformat` | 지역 설정을 읽지 않는다 |

### 확인하지 못한 것
- **시스템 지역을 영어(미국)로 바꿔 적재·쿼리 결과가 같은지**: 시험하지 못했다(E5 본 절 "시스템 지역 전환 시험은 못 함"). 지역 문제의 전형인 `Table.Sort`·`List.Sort`의 텍스트 정렬 규칙(M 기본 비교가 서수인지)은 이 PC에서 en-US 조건으로 확인하지 못했다.
- 엑셀 표시 언어(UI)와 지역 형식은 다르다. 이 절의 절차는 **지역 형식**(날짜·숫자 표기)만 바꾼다.

### 사용자가 직접 하는 E5 (영어 지역 비교) 절차
준비: 저장소 루트에서 작업 사본 통합문서가 `work\port\SCM_Workbench.xlsx`에 있어야 한다(`inject_queries.ps1`로 쿼리를 주입한 것). 다른 Excel은 모두 닫는다. 비교는 골든 2상태(S0, S5)와 무작위 seed 2개(1, 5)면 충분하다(약 20분).
1. **현재 설정 기록**: PowerShell에서 `Get-Culture | Select Name,DisplayName` 과 `(Get-WinUserLanguageList)[0].LanguageTag`, `Get-WinHomeLocation` 결과를 메모한다(복원 때 쓴다).
2. **ko-KR 기준 실행**:
   `powershell -NoProfile -File verify\run_regression.ps1 -States S0,S5 -Seeds 1,5 -Workbook work\port\SCM_Workbench.xlsx -OutDir out\locale\ko`
3. **지역 형식을 영어로**: Windows 설정 `시간 및 언어 > 언어 및 지역 > 지역 형식`을 `영어(미국)`으로 바꾸고 로그아웃 후 다시 로그인한다(에이전트의 이전 시도에서 `Set-Culture`만으로는 새 프로세스에 반영되지 않았다). 새 PowerShell에서 `Get-Culture`가 `en-US`인지 확인한다.
4. **en-US 실행**: 2번과 같은 명령에서 `-OutDir out\locale\en` 만 바꿔 실행한다.
5. **비교**: 두 실행의 `summary.csv`에서 (State, Table, Check, Result)가 같은지 본다. 그리고 결과 표 CSV를 직접 비교한다:
   `python -I verify\reg_compare.py --state S0 --query out\locale\ko\S0\query --spec out\locale\en\S0\query --left-name ko-KR --right-name en-US --label ko-vs-en --out out\locale\cmp_S0.csv` (S5, seed1, seed5도 폴더 이름만 바꿔 같은 방식으로).
   모두 PASS면 영어 지역에서도 같다. 다르면 어느 표·열인지 `cmp_*.csv`의 Detail을 기록한다.
6. **복원(꼭)**: 1번에서 적어 둔 값으로 `지역 형식`을 되돌리고 다시 로그인한다. `Get-Culture`가 `ko-KR`인지 확인한다.
7. 결과(ko-KR 대 en-US 일치 여부, 차이가 있었다면 표·열)를 이 절 끝에 적고 `docs/portability.md`의 "지역 설정" 항목을 갱신한다.
