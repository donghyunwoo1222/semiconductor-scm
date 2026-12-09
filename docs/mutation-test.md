# 변이 시험 기록 (이슈 #12)

변이 시험(mutation test) = 쿼리나 검증기에 일부러 결함을 1건씩 넣고, 회귀 실행기(`verify/run_regression.ps1`)가 불합격을 내는지 보는 시험이다. 불합격이 안 나면 검증 체계의 구멍이다.

- 실행: `powershell -NoProfile -File verify\mutation_test.ps1 -Mutants M1,M2 -Workbook work\mutbase\SCM_Workbench.xlsx -OutDir out\mutation`
- 결함은 `work\mut\<변이>\` 사본에만 넣는다. 쿼리 변이는 사본 pq를 통합문서 사본에 `inject_queries.ps1`로 주입(약 5~6분)한 뒤 그 변이가 잡혀야 할 상태만 돌린다. 검증기 변이는 `spec_calc.py` 사본을 `-SpecScript`로 넘기고 기준 실행의 쿼리 CSV를 `-QueryCsvRoot`로 재사용한다(Excel 안 씀).
- 원복 보장: 시험 시작과 끝에 `pq\*.pq`, `verify\spec_calc.py`의 SHA256을 비교하고 `git diff -- pq verify/spec_calc.py`가 비어 있는지 확인한다. 모든 실행에서 "해시 같음, git diff 비어 있음"이었다.
- 판정: 비교 단계(쿼리↔검증기, 쿼리↔골든)에서 FAIL이면 CAUGHT, 대상 상태가 전부 PASS이면 MISSED, 그 밖의 실패는 ERROR.

## 결과 (실제로 실행한 값)

| 변이 | 넣은 결함 | 실행 상태 | 결과 | 불합격 상태·위치 |
|---|---|---|---|---|
| M1 | `LineStatus.pq` 정시 판정 `ETA <= 유효 필요일`을 `<`로 | S5 | CAUGHT | S5 (OPT-E ETA = 필요일, B 전망 100%가 50%로) |
| M2 | `AvailableNowDetail.pq` 반납 검사 상태 무시(Pending도 가산) | S7a | CAUGHT | S7a (가용 4 → 6) |
| M3 | `DQ_Found.pq` Q04 판정 제거(DQ 행만 제거. 배정 제외는 `OptionActive`라 그대로) | S8 | CAUGHT | S8 DQ_Issues: 누락 키 (Q04, OPT-T) |
| M4 | `EventStatus.pq` 이벤트 준비율을 최솟값 대신 평균으로 | S0, S1, S5 | **MISSED** | 없음 |
| M5 | `DemandSorted.pq` 정렬 첫 키(유효 필요일)를 내림차순으로 | S0 | CAUGHT | S0 |
| M6 | `OptionBase.pq` 여유 부족 임계 `margin <= BufferDays`를 `<`로 | S5 | CAUGHT | S5 (OPT-E Badge) |
| V1 | 검증기 `spec_calc.py` 정시 판정 `<=`를 `<`로 | S4, S5 | CAUGHT | S4 만(S5는 불합격 안 남) |
| V2 | 검증기 여유 부족 임계 `<=`를 `<`로 | S5 | CAUGHT | S5 |
| V3 | 검증기 수요 정렬 첫 키를 내림차순으로 | S0 | CAUGHT | S0 |

**잡은 수 8 / 놓친 수 1 / 최종 오류 0** (쿼리 변이 6건 중 5건, 검증기 변이 3건 중 3건).

## 놓친 변이와 한계
- **M4(최솟값→평균)는 골든으로 못 잡는다.** 골든 이벤트는 필수 줄이 1개라 최솟값과 평균이 같다(이슈의 "골든의 한계"). S0, S1, S5 세 상태만 돌렸고 나머지 7상태는 돌리지 않았다(필수 줄 구조가 같아 결과가 같을 것으로 보이나 **확인하지 못했다**). 필수 줄이 2개 이상인 무작위 데이터에서 잡히는지는 #13에서 확인한다(이 이슈에서는 확인하지 못했다).
- **V1이 S5에서 불합격이 안 난 원인(#13에서 코드를 따라가 확인, 앞의 추정은 틀렸다)**: 검증기의 해당 줄(`put()` 안 `eta <= l["Need"]`)은 입고 로트(3단계)와 대응안(2단계) 정시 판정에 **둘 다** 쓰인다. V1 변이 검증기를 S5 입력에 직접 돌리면 Allocation(D-02, 2, OPT-E).OnTime이 Y에서 N으로, LineStatus D-02 OnTimeQty가 10에서 5로, EventStatus EV-B 준비율이 1.0에서 0.5로 바뀐다(S4와 같은 모양). 그러므로 원인은 검증기 코드가 아니라 **#12 당시 변이 시험 실행기의 상태 인자 결함**이다: `-States S4,S5`가 배열로 풀려 첫 상태(S4)만 실행됐다(`out/mutation_v/V1`에 S4 폴더만 있었다). 그 결함은 #12 막바지에 고쳤고, 고친 실행기로 V1·V2·V3을 다시 돌리니 V1 불합격 상태가 `S4 S5`로 나왔다(잡은 3 / 놓친 0 / 오류 0, 원복 확인 통과).
- 변이 M3은 DQ 행 제거만이다. 이슈가 말한 "대응안이 배정에 들어가는" 변이는 넣지 않았다.

## 실행 중 겪은 일 (숨기지 않고 기록)
- 첫 시도에서 M3·M4 주입이 `Worksheets.Add` 단계에서 Excel 오류 "이 응용 프로그램을 사용할 수 있는 라이선스가 만료되어…"로 실패했다(ERROR). 원인은 확인하지 못했다(그 시각에 Excel이 두 개 동시에 돌고 있었다). 다른 변이 M1·M2·M5·M6은 같은 조건에서 성공했고, 이후 M3은 다시 돌려 CAUGHT가 나왔다. 앞의 ERROR 2건은 위 표에 넣지 않았다.
- 변이 스크립트에서 상태 여러 개를 `-States`로 넘길 때 배열이 풀려 `states.json` 경로를 덮어쓰는 결함이 있어 고쳤다(M4 첫 재시도가 이것으로 ERROR).

## 경계·음성 사례 (러너 자체 시험)
| 사례 | 어디서 시험했나 | 결과 |
|---|---|---|
| 정수 1 차이 | `verify/test_reg_compare.py` | 해당 행만 불합격 |
| 비율 반올림 경계 0.66665 vs 0.6667 | 같은 파일 | 일치로 판정(0.66664는 불일치) |
| 행 누락 / 초과 | 같은 파일 | 누락·초과 키가 `(DemandID, Stage, SupplyID)` 형태로 표시 |
| DQ 초과(가짜 Q07) | 같은 파일 | 초과 키 `(Q07, Y)`로 표시, Detail 문구 차이는 무시 |
| null 대 0 | 같은 파일 | 불일치(null끼리만 일치) |
| 접두사·공백·대소문자 차이 | 같은 파일 | 문자열 정규화 없이 불일치로 표시 |
| 검증기 실패(입력에서 `Demand.csv` 삭제) | 실행기를 직접 실행(`-CsvRoot` 복사본) | 해당 상태 "검증기 오류(종료 코드 2)"로 FAIL, 다음 상태는 계속 실행 |
| 새로 고침 시간 초과(1초) | 실행기를 직접 실행 | 해당 상태 FAIL(시간 초과 사유 출력), Excel 프로세스 정리 확인 |
