# TIL #5: 입력 표 10개 통합문서와 CSV 적재·대조 스크립트

## 목표
Power Query(#6~)가 읽을 입력 표 10개를 가진 통합문서를 만들고, #4가 만든 CSV를 표에 적재(`verify/load_csv.ps1`)한 뒤 원본 CSV와 대조(`verify/check_workbook.ps1`)한다. 표 이름은 고정(`Events`, `Demand`, `Inventory`, `Inbound`, `Returns`, `CycleCount`, `ResponseOptions`, `Settings`, `ColumnMap`, `ValueMap`), 시트 이름은 `in_` 접두.

## 한 일
- `load_csv.ps1`: CSV 10개를 Excel을 열기 전에 먼저 읽고 헤더(열 이름·순서)를 검사한다. 하나라도 다르면 실패 종료(코드 1)하고 통합문서는 열지도 않는다. 통과하면 Excel(숨김)로 시트·표(ListObject = Excel '표' 기능)를 만들고(`-Create`) 값을 2차원 배열로 한 번에 쓴다.
- `check_workbook.ps1`: 통합문서를 읽기 전용으로 열어 표마다 시트·표 이름, 헤더, 행 수, 셀 값(날짜는 `yyyy-MM-dd`로 다시 글자로 바꿔 비교), 열 서식을 CSV와 대조해 `MATCH`/`MISMATCH`를 출력한다.
- 작업 사본은 `work/s5/SCM_Workbench.xlsx`(Git 제외). `data/SCM_Workbench.xlsx` 최종본은 만들지 않았다(오케스트레이터 몫).

## 결정과 이유 (버린 대안)
- **CSV 경로**: 이슈 본문의 `data/golden/`이 아니라 현재 저장소의 `data/csv/golden/<상태>/`를 썼다.
- **적재 전에 헤더 검증**: 검증을 Excel 열기 전에 하면 "실패하면 통합문서 미변경"이 쉽게 보장된다. 버린 대안: 열어서 쓰다가 실패하면 닫고 저장 안 함(부분 변경 위험).
- **멱등(여러 번 해도 같은 결과)**: 표를 지우고 다시 만들지 않고 `DataBodyRange.Delete()` 후 `Resize`로 행 수를 맞춘다. 표 객체가 유지되어 쿼리·참조가 보존된다.
- **날짜**: `TryParseExact('yyyy-MM-dd', InvariantCulture)`로 실제 날짜 값(OADate)을 쓰고 서식 `yyyy-mm-dd`. 실패 값은 원문 글자 그대로 적재(그 셀만 텍스트 서식)하고 경고만 낸다. 빈 문자열은 빈 셀.
- **형식 정의**: 날짜 열·정수 열 목록은 계약서 5장의 열 이름으로 판단했다(`ConfirmBy`는 날짜인지 계약서에 없어 텍스트로 뒀다 = 가정). Settings의 Value는 전부 텍스트 서식.
- **열 정의 복제**: 두 스크립트가 같은 열 정의를 각각 갖는다. 공통화하면 적재기 정의가 틀렸을 때 검사기도 같이 틀려서 못 잡기 때문에 일부러 독립으로 뒀다(검증기 독립성 원칙과 같은 이유). 열이 바뀌면 두 곳을 고쳐야 한다.
- 키 입력(SendKeys)은 쓰지 않았고 Excel은 `Visible=$false`. 끝나면 우리가 띄운 Excel PID만 정리한다.

## 막힌 점과 해결
- **2차원 배열 대입 오류**: 숫자가 든 `object[,]`를 `Range.Value2`에 대입하면 PowerShell 5.1에서 "Object[,]를 String으로 캐스트할 수 없다"로 실패했다(글자만 든 배열이나 셀 하나씩 쓰기, 별도 시험의 작은 배열은 성공). 원인은 끝까지 규명하지 못했다. `Range.Value`에 같은 배열을 대입하면 성공해서 그렇게 했다(결과는 대조로 확인). 버린 대안: 셀 단위 쓰기(느림), `InvokeMember`(0x800A03EC 실패).
- `ListColumns(i).DataBodyRange`가 Resize 직후 null일 때가 있어 열 서식은 `Range(...)`로 직접 지정한다.
- 스크립트 파일은 UTF-8 BOM으로 저장해야 PS 5.1이 한글 메시지를 안 깨뜨린다.

## 검증 결과 (실행한 것만)
- `load_csv.ps1 -Create`(S0) → 종료 0, 행 수 Events 4, Demand 4, Inventory 4, Inbound 1, Returns 1, CycleCount 3, ResponseOptions 3, Settings 9, ColumnMap 0, ValueMap 0. `check_workbook.ps1` → `RESULT ALL MATCH`, 종료 0.
- 멱등: 같은 S0를 2회 더 적재 → 행 수 동일.
- 10개 상태 S0~S6, S7a, S7b, S8 각각 적재 → 대조: 전부 load 0, check 0, MATCH 10/10 (S0→…→S8→S0 연속 교체). 무작위 seed1, seed2도 MATCH.
- 헤더 불일치(Demand의 NeedDate를 NeedDt로): 종료 1, 파일 해시 불변.
- 날짜 오류 `2026-12-32`: 경고 1건 후 원문 텍스트로 적재, 대조 MATCH.
- 검사기 탐지: 다른 상태 CSV와 대조하면 `MISMATCH`, 종료 1.
- 한글·공백 경로(`C:\dev\반도체 scm\...\work\s5\`, 공백 폴더 `bad hdr` 포함)에서 동작. 실행 후 남은 Excel 프로세스 없음.
- 소스 검색: 날짜·ID·센터 리터럴, `Get-Date`, `TODAY` 없음(`yyyy-MM-dd`는 형식 문자열).

## 배운 점
- COM 오류 메시지가 한글이라 콘솔 코드페이지로 깨져 보인다. 원인 찾기는 줄 번호를 같이 찍으면 빠르다.
- 값을 쓴 뒤 "다시 읽어 CSV와 비교"하는 검사기가 서식·변환 문제를 잡는 유일한 안전망이다.

## 업무 지식
- 입력 표 10개는 이후 모든 쿼리가 이름으로 참조하는 계약이라 이름·열 순서가 바뀌면 후행 이슈가 깨진다.
- 변환 실패 값을 숨기지 않고 원문으로 남겨 두면 이후 단계(#6)가 격리(Q08)할 수 있다.

## 다음
- #6 쿼리가 이 표를 읽는다. #12 회귀 러너는 `load_csv.ps1`(인자 `-Workbook`, `-CsvDir`, `-Create`)를 재사용한다.
- 확인하지 못한 것: Windows 지역 설정을 영어(미국)로 바꾼 재적재, 같은 파일을 둘째 Excel이 열고 있을 때의 동작, `backup/` 자동 복사(최종 저장 때 오케스트레이터가 한다).

## 3줄 요약
- 통합문서 입력 표 10개 생성, CSV 적재·대조 스크립트 2개 작성.
- 10개 상태 모두 적재 후 대조 MATCH(표 10/10), 멱등·헤더 실패·날짜 오류 사례 통과.
- 남음: 지역 설정 변경 시험 미실시, `Value2` 대신 `Value`를 쓴 원인 미규명.
