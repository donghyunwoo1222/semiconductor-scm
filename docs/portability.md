# 이식성 시험 결과 (이슈 #13)

가상 데이터 기준. 기준 문서는 `docs/P0_설계계약서.md` 10.4장(이식성 증거), 13장(한계). 쿼리(`pq/`)는 바꾸지 않았다(`git diff -- pq/` 비어 있음).

## 1. 실행 방법

```
powershell -NoProfile -File verify/run_regression.ps1 -Schema Both -Seeds 1..10 `
  -DataDirs work/neg/n1a_unmapped_event,work/neg/n1b_unmapped_return,work/neg/n2_colmap_missing,work/neg/n3_center_ws,work/neg/n4_dup_pk `
  -Parallel 3 -Workbook work/port/SCM_Workbench.xlsx -OutDir out/portability/full
python -I verify/classify_diffs.py out/portability/full
python -I verify/neg_cases.py judge out/portability/full out/portability/full/ALT-S0/spec
```

- `-Schema Alt`: 같은 의미의 다른 열 이름·값(대안 스키마)으로 적재하고 ColumnMap/ValueMap으로 맞춘다. `-Schema Both`는 표준과 대안을 함께 돌린다.
- `-Seeds`: `data/csv/random/seedN`(이슈 본문의 `data/random/seedNN`이 아니라 실제 경로) 사례를 돌린다.
- 새로 고침 전에 결과 표를 비우도록 `refresh_export.ps1`을 고쳤다(5장 참조).

## 2. 결과 표

| 구분 | 사례 | 검증기 비교(8표) | 골든 비교 | 불변식 위반 |
|---|---|---|---|---|
| 표준 골든 | S0~S8 (10개: S7a/S7b 포함) | 10/10 사례 8/8 일치 | 전부 일치 (N/A는 해당 상태에 기대값 없는 표) | 0 |
| 대안 스키마 (a) | ALT-S0~S8 (10개) | 10/10 사례 8/8 일치 | 전부 일치 | 0 |
| 무작위 seed (b) | seed1~10 | 0/10 원본 일치. Kpi, ResidualSupply 2표가 모든 seed에서 다름 | 해당 없음 | 0 |
| 음성 사례 | n1a, n1b, n3, n4 | 기대대로 (아래 3장) | - | - |
| 음성 사례 | n2 (필수 열 매핑 삭제) | 새로 고침 실패가 기대. 5장 참조 | - | - |

- 위 표는 ECC 검토 반영 후 실행기로 다시 돌린 전체 회귀(`-Schema Both -Seeds 1..10 -Parallel 3`, 출력 `out/portability/full2`)의 결과다. 골든 10 + 대안 10 = 20 사례 통과(각 21행 모두 PASS), 검증기 전용 ALT 1건 통과, seed 10개는 아래 4장 외 차이 0.
- 새로 고침 30회(재시도 0회, 오류 0건) 걸린 시간: 최소 212초, 최대 276초, 평균 248초. 3개 작업자 병렬 상태에서 잰 값이다(첫 실행의 137~400초와 다른 것은 병렬 부하 차이로 보이나 원인은 확인하지 못했다).
- 불변식(계약서 8장) 검사 30건 모두 위반 0.
- seed 10개는 계약서 10.4장 경계(동률, ETA 공란, 초과 충족, 부분 수량, 다센터 재고)를 모두 포함한다(`verify/seed_coverage.py`). "활성 안 초과 충족(Q05)" 경계를 넣은 새 seed로 Excel 전체를 다시 돌렸고, 10개 seed 쿼리 DQ에 `Q05 OPT-05 안 수량 5 > 부족분 2 (초과 충족)`가 나온다.
- 음성 사례 n1a~n4는 이 재실행에는 넣지 않았다(요청된 명령에 없음). 위 3장의 결과는 첫 전체 회귀(`out/portability/full`)와 n2 재실행의 것이다.

## 3. 음성 사례

| 사례 | 만든 방법 | 기대 | 결과 |
|---|---|---|---|
| n1a | 이벤트 유형 값 1개를 ValueMap에서 삭제 | 그 줄만 Q08, 다른 표는 그대로 | 통과 |
| n1b | 반품 값 1개 매핑 삭제 | 그 줄만 Q08 | 통과 |
| n3 | 센터 이름에 공백 | 정규화되어 같은 결과 | 통과 |
| n4 | 기본키 중복 | 기대한 DQ만 발생 | 통과 |
| n2 | 필수 열(Demand.Qty) 매핑 삭제 | 전체 새로 고침 실패 | 통과: `[Expression.Error] 필수 열 없음: Demand.Qty` (재실행 `out/portability/neg2`) |

## 4. 불일치 기록 (분류: 계약 모호함, 사용자 결정 필요)

seed 1~10에서 쿼리와 검증기가 다른 곳이 2군데 있다. 계약서가 어느 한쪽을 강제하지 않아 코드는 고치지 않았다.

- A1 (Kpi): 재고만 있고 수요가 없는 부품이 Kpi 부품별 행에 들어가는지. 쿼리는 포함, 검증기는 제외(seed당 4행).
- A2 (ResidualSupply): Q06 규칙의 첫 번째가 아닌 안(Option)이 ResidualSupply에 행으로 나오는지. 쿼리와 검증기가 다르다(seed당 1행).

`verify/classify_diffs.py`로 이 두 유형을 빼고 비교하면 10개 seed 모두 남는 차이 0건이다(재실행 `out/portability/full2`: seed마다 원본 불일치 2표, A1 4행, A2 1행, 조정 후 0). 즉 이 두 유형 외의 불일치는 없다. 제외 조건은 ECC 검토 후 좁혔다(11장): A1은 입력 Demand에 그 자재 줄이 없을 때만, A2는 배정 0·잔여=총량이고 입력에서 같은 (이벤트, 자재)·같은 계열의 다른 안이 쿼리 ResidualSupply에 있을 때만. A2의 Q06 근거는 쿼리 DQ 출력이라 검증기와의 독립성이 약하다(한계). 분류기 종료 코드는 원본 불일치가 있으면 1이고, 알려진 모호 항목뿐일 때 `--allow-known`을 줘야 0이다. 결정 요청: 계약서 5~7장에 두 경우의 기준을 적을지. 결정 전에는 골든 S0~S8과 대안 스키마는 영향이 없고 seed만 원본 불일치로 남는다.

## 5. 새로 고침 실패가 성공처럼 보이던 문제 (검증 도구 결함, 수정함)

RefreshAll은 쿼리 오류(필수 열 없음)를 예외로 내지 않고 이전 결과를 그대로 둔다. n2 첫 실행은 직전 사례 결과를 내보내 "성공"처럼 보였다. `refresh_export.ps1`이 새로 고침 전에 결과 표를 비우고 Kpi 표가 비면 실패로 보고 오류 문구를 로그에 남기게 했다. 그 뒤 n2는 위 문구로 실패한다.

## 6. 생성기 수정 (이 샘플에 맞춘 값)

- random seed에서 ETA 공란 로트가 6/10 seed에만 있었다. 모든 seed에 들어가게 고쳤다.
- "선택된 Expedite가 부족분을 넘기는" 경계가 없었다. EV-03의 부족분을 2, OPT-05 수량을 5로 고정해 모든 seed에 넣었다. 이 값은 경계를 만들기 위해 맞춘 값이다.

## 7. 변이 시험

- M4(이벤트 준비율 최솟값 대신 평균): 골든은 이벤트당 필수 줄이 1개라 #12에서 놓쳤다. 검증기 출력만 보고 최솟값과 평균이 다른 seed 1, 5를 골라 다시 시험하니 잡혔다(CAUGHT, 불합격 6건, 예: seed1 EV-03 ReadinessCurrent 쿼리 0.5 / 검증기 0.0000).
- V1(검증기 변이) 미검출 원인: 검증기 코드가 아니라 #12 시험 도구가 상태 배열을 풀어 S4만 돌린 결함이었다. `docs/mutation-test.md` 정정.

## 8. 성능 (U5)

`verify/gen_data.py big --rows N`으로 큰 데이터를 만들어 새로 고침 시간을 쟀다(수요 줄 수 N 기준 n300, n600, n1000, 단일 작업자, 시간 제한 1800초).

- n1000: 1800초 안에 끝나지 않음.
- n300: 1800초 안에 끝나지 않음(Excel 쿼리 Allocation 단계가 느린 것으로 추정되나 단계별 시간은 재지 않았다. 확인하지 못했다).
- n600: 잴 수 없었다(n300 뒤에 시작했으나 총 소요 시간 때문에 중단했다).

시간 초과는 실패가 아니라 측정값으로 기록한다. 정상 크기(수요 약 10줄 안팎)는 새로 고침 약 2~7분이다. 따라서 수요 300줄 이상은 현재 쿼리 구조(계약서 13장 한계)로 30분을 넘는다. 쿼리는 고치지 않았다. 더 큰 데이터가 필요하면 Allocation을 표 단위로 나누는 재설계가 필요하다(별도 이슈).

## 9. 범위 밖 / 어댑터가 필요한 것

계약서 1장 범위 밖 항목은 시험하지 않았다. 다음은 값 매핑만으로 안 되고 어댑터(앞단 변환)가 필요하다.

- 열 개수·의미가 표준과 다른 원본(로더가 열 개수가 같아야 한다고 검사한다).
- 날짜 형식이 다른 원본, 영문 로캘 Excel(E5): 절차는 `docs/env-check.md` E5에 있고 사용자가 직접 해야 한다. 이번에는 ko-KR 환경만 확인했다.
- Python 3.12와 3.14 재현성: 이번에는 검증기를 `python -I`로 한 버전에서만 돌렸다. 다른 버전은 확인하지 못했다.

## 10. 확인하지 못한 것

- 영문 로캘 Excel(E5), 다른 Python 버전.
- 음성 사례 n1a~n4를 ECC 검토 반영 후 실행기로 다시 돌리지는 않았다. M4 재시험도 새 seed로 다시 돌리지 않았다(검토 전 seed 1, 5로 CAUGHT였고 seed CSV는 바뀌지 않았다).
- 성능의 단계별 원인.

## 11. ECC 검토로 찾아 고친 것

ECC 검토 두 건(코드 읽기 기반)을 받아 항목마다 재현해 확인한 뒤 고쳤다. 재현은 Excel 없이 `verify/test_run_regression.py`(실행기 단계를 가짜 스크립트로 바꿈) 등으로 했고, 고치기 전 실행기로 돌리면 실패하는 것도 확인했다.

| # | 항목 | 재현 | 고친 것 |
|---|---|---|---|
| 1 | reg_compare 종료 코드를 버림, compare.csv 없어도 PASS | 재현됨: 가짜 reg_compare(종료 코드 5)로 이전 실행기는 종료 코드 0 | 종료 코드 2 이상이거나 compare.csv가 없으면 해당 상태에 compare FAIL 행 |
| 2 | 선택 0개 사례가 "0/0", 종료 0 | 재현됨: `-Schema Alt -States ALT` | 0개면 종료 코드 2 |
| 3 | 이전 ALT 통합문서 사본 재사용 | 재현됨: 시작 때 사본 폴더를 남겨 두면 지워지지 않음 | 시작 때 `.alt`, `.par` 삭제 |
| 4 | 병렬 요약에서 행 없는 사례가 조용히 빠짐, 작업자 종료 코드 무시 | 방어 코드로 추가. 행 누락 분기 자체는 재현하지 못했다(작업자는 끝에서만 summary를 쓰므로 실제로는 summary 없음 분기로 걸린다). 작업자 실패가 행과 종료 1로 남는 것은 가짜 스크립트로 확인 | 합친 뒤 행 없는 사례마다 FAIL 행, 작업자가 비정상 종료인데 FAIL 행이 없으면 FAIL, 작업자 대기에 시간 제한 |
| 5 | refresh_export의 `catch {}`가 결과 표 비우기 실패를 삼킴 | 코드 읽기로 확인. 실패하는 Excel 상황을 만들어 재현하지는 못했다 | 실패한 표를 모아 있으면 throw |
| 낮음 | load_csv/check_workbook/apply_state 호출에 시간 제한 없음, excel.pid 빈 값 [int] 캐스트 | 재현됨(가짜 apply_state가 60초 잠자도 끝까지 기다림) | `Invoke-Ps`로 같은 시간 제한과 프로세스 트리 종료, pid는 숫자일 때만 사용. 시간 초과 때 Excel(COM)은 남을 수 있어 끝에 직접 확인한다(한계) |
| 6 | A2 제외가 너무 넓음 | 재현됨(형제 안·배정 조건이 없는 행도 제외) | 위 4장의 좁힌 조건, 시험 추가 |
| 7 | classify 종료 코드가 조정 후만 봄 | 재현됨 | 원본 불일치가 있으면 기본 1, `--allow-known`일 때만 0, 요약에 원본·조정 건수를 따로 출력, 비교할 사례가 없으면 2 |
| 8 | A1 제외가 쿼리 값만 봄 | 재현됨 | 입력 Demand에 그 자재 줄이 없을 때만(입력을 못 찾으면 검증기 LineStatus) |
| 9 | check_invariants: 빈 표 통과, 중복 키, 음수, traceback | 재현됨 | 빈 LineStatus/ResidualSupply와 열·숫자 오류는 종료 코드 2, 공급 키 중복과 AllocQty 음수는 위반 |
| 10 | neg_cases n4가 약함, n1b StopIteration | 재현됨(Q08이 하나 더 있어도 통과) | n4는 Q08이 정확히 D-01 하나만 늘고 줄어든 것이 없을 때만, n1b는 D-03이 없으면 FAIL |

추가로 이 작업 중에 찾은 결함: 새 `Invoke-Ps`가 `Start-Process -RedirectStandardOutput`과 함께 쓰면 PowerShell 5.1에서 ExitCode가 빈 값이라 성공한 하위 스크립트도 실패로 읽혔다(첫 재실행이 30행 FAIL로 끝났다). 핸들을 미리 잡아 해결했고, 가짜 스크립트 정상 경로 시험(`test_stubbed_success_path...`)을 추가했다. 낮음 항목 중 gen_data의 `randint(...) and ...` 식은 `onhand_p3 + 2`와 같아 명시적으로 풀었고(난수열 유지, seed CSV 변화 없음), test_gen_data에 OPT-05 수량 5 검사를 넣었다. seed_coverage는 M4가능도 종료 코드에 넣었다.

새 시험: `verify/test_run_regression.py`(9), `test_neg_cases.py`(3), `test_classify_diffs.py`(7), `test_check_invariants.py`(9).
