# TIL #8: 확보 전망·줄/이벤트 상태·KPI·잔여 공급 (Power Query)

## 목표
#7의 `Allocation`(공급을 줄에 나눈 결과)을 사람이 읽는 판단으로 바꾼다. 줄마다 "지금 몇 %, 필요일까지 몇 % 확보되는가, 위험한가", 이벤트 준비율, 남은 공급, KPI를 `pq/`의 쿼리 4개(`LineStatus`, `EventStatus`, `ResidualSupply`, `Kpi`)로 만든다. 이 이슈로 결과 표 5개(Allocation 포함)가 갖춰진다.

## 한 일
- `pq/LineStatus.pq`: 줄별 `CurrentQty`(재고 배정), `OnTimeQty`(재고 + ETA가 필요일 이내인 대응안·입고, 당일 포함), `MissingEtaQty`(ETA 공란 배정), 비율, 상태 ①정상 ②확인 필요 ③위험 ④비필수 부족(순서 평가), `DataIncomplete`(Quarantine의 같은 자재 공급 표 행).
- `pq/EventStatus.pq`: 활성 이벤트마다 필수 줄 `FillCurrent`·`FillOnTime`의 최솟값, 상태는 줄 중 가장 나쁜 것. 줄이 없으면 `자료 없음`.
- `pq/ResidualSupply.pq`: Stock·Inbound·Option 행의 `TotalQty − AllocatedQty`.
- `pq/Kpi.pq`: `KpiFillCurrent`(ALL·자재별), `KpiInventoryAccuracy`(ALL·자재별), 분모 0이면 null.
- `verify/inject_queries.ps1`: 새 쿼리 4개를 시트 표로 적재하도록 출력 목록에 이름만 추가(1줄).
- 작업용(Git 제외, `work/s8/`): 상태별 실행(`run_state.sh`), 대조(`cmp.py`), 불변식(`inv.py`), 경계 사례 생성(`mkcases.py`).

## 결정과 이유 (버린 대안)
- **Cfg 외 하드코딩 없음**: 허용 오차는 `Cfg[ToleranceQty]`, 날짜·수량·ID 리터럴과 `TODAY` 없음.
- **Scope 값**: 이슈 제안대로 `ALL` 또는 PartID 그대로(`PART-001`). 검증기는 `PART:PART-001`로 낸다(계약서에 목록 없음).
- **KpiFillCurrent 자재 행**: `LineStatus` 자재 ∪ `AvailableNow` 자재. 수요가 없는 자재는 null(N10).
- **정확도 범위**: `IsLatest=Y` 그리고 `InScope=Y`(주창고). 이슈 문구는 IsLatest만이나 계약서 5장 3항(타 센터 계산 제외)을 따랐다. 골든은 전부 주창고라 값이 같다.
- **ResidualSupply Option 행**: 이슈대로 `OptionActive.IsActive=Y`만. Q04로 제외된 안은 행이 없다(버린 대안: 검증기처럼 포함).
- **Q04와 DataIncomplete**: 계약서 6.4·9.3(고친 값 8)대로 Q04는 플래그를 바꾸지 않는다. 격리(Q08)된 행만 Y.
- 이벤트 상태 우선순위는 리스트 위치(`위험, 확인 필요, 비필수 부족, 정상`)의 최소 인덱스로 고른다.

## 막힌 점과 해결
- 처음 대조에서 불일치가 났으나 값이 아니라 비교 스크립트가 `1`과 `1.0000`을 다른 문자열로 본 탓이었다. 비율 열을 소수 4자리로 맞춰 비교하도록 고쳤다(쿼리는 바꾸지 않음).
- 한 상태를 돌리는 데(새 통합문서 만들기·주입·새로 고침) 약 40초에서 2분이 걸려 10개 상태와 경계 사례 9개를 순차 실행했다.

## 검증 결과 (실행한 것만)
실행: 상태마다 `verify/load_csv.ps1 -Create`(종료 0) → `verify/inject_queries.ps1 -DumpDir ...`(종료 0, 새로 고침 오류 0) → `python -I verify/spec_calc.py`(종료 0) → `work/s8/cmp.py`(행 단위, 비율 소수 4자리).
- **골든 S0~S8, 표 4개 × 10상태 = 40개 중 38개 행 단위 일치.** 불일치 2건은 모두 S8:
  1. `LineStatus` D-02의 `DataIncomplete`: 쿼리 `N`, 검증기 `Y`. 검증기는 Q04로 무시된 안의 줄을 Y로 보지만(검증기 README 해석 11) 계약서 6.4는 "Q04이면 DataIncomplete는 바꾸지 않는다"이다. 쿼리는 계약서를 따랐다.
  2. `ResidualSupply`: 검증기는 Q04 제외 안 OPT-T(6, 배정 0)를 `Option` 행으로 낸다(README 해석 15). 이슈는 `IsActive=Y`만이라 쿼리엔 없다.
  둘 다 샘플에 맞춰 고치지 않았다. 계약서 6.4 / 7장에 확정 문구를 넣을지는 오케스트레이터가 정해야 한다.
- **기준 숫자**(쿼리 결과): S0 B 현재 50%·정시 50%·위험, A 100% 정상, PART-001 `KpiFillCurrent` 0.75, `ALL` 0.7742(24/31), PART-002 0.6667, 정확도 `ALL` 0.6667, 잔여 IB-001 0 / S1 50%→100% 정상, 잔여 5 / S2 50%/50% 위험, 잔여 5 / S3 100%/100%, `ALL` 0.9355, PART-001 1 / S4 50%→100%, 잔여 0 / S5 50%→100%, 잔여 5 / S6 확인 필요(MissingEtaQty 5), 잔여 5 / S7a C 66.67% 위험 / S7b C 100% 정상, `ALL` 0.8387 / S8 B 위험, 잔여 IB-001 0.
- **S0 이벤트**: EV-A 정상(1)·EV-B 위험(0.5)·EV-C 위험(0.6667)·EV-D 정상(1).
- **불변식**: S0~S8 전부 `CurrentQty ≤ OnTimeQty ≤ Qty`, 공급별 `Allocated + Residual = Total`, 공급 합계 = Allocation 합 위반 0건.
- **경계·음성**(S0 입력을 고친 사본, 검증기와도 대조): N1(필수 줄 없음 → Readiness null, 상태 정상), N3(비필수 30/20 → 줄·이벤트 `비필수 부족`), N4(20+MissingEta 5 = 25 → `확인 필요`), N7(EV-D 줄이 전부 Q08 → `자료 없음`·null), N8(Done 이벤트 → 행 없음), N9(실사 표 비어 있음 → 정확도 null, 오류 없음), N10(PART-009 수요 없음 → null), N11(PART-001 재고 행 Q08 → PART-001 줄 Y, 다른 자재 N), N12(Tolerance 1 → 정확도 1.0). 검증기와 다른 것은 N7·N8·N10의 `자료 없음`·null 행뿐(이슈가 요구, 검증기는 안 냄).
- N2(필수 100%·50% → 최솟값)와 N5·N6은 이 샘플로 별도 사본을 만들지 않았다. N2는 S0 EV-B/C 줄과 코드의 `List.Min`, N5는 S5·S4(ETA 당일 정시), N6은 계약서 규칙과 코드 기준이다. 직접 실행해 확인하지 못했다.
- Excel 프로세스: 실행 뒤 0개.

## 확인하지 못한 것
- 이슈 "통과 N/22"의 22개 항목 정의가 없어 세지 않았다. 위 목록으로 대체.
- N2·N6의 별도 입력 실행, 무작위 대량 입력 성능(`Allocation`이 이미 제곱 시간이라 #13에서 측정), Power BI.

## 배운 점
- 두 구현이 갈리는 지점(Q04와 DataIncomplete, 잔여 공급 Option 범위)은 계약서 한 줄로 정하지 않으면 계속 어긋난다. 숫자 대조는 이런 해석 차이를 드러내는 데 쓴다.
- M에서 `List.Min({})`은 null이라 "필수 줄 없음 → null"이 분기 없이 나온다.

## 업무 지식
- **현재 준비율**: 지금 확보한 수량 ÷ 필요 수량. **확보 전망**: 필요일까지 도착할 것까지 센 비율.
- **이벤트 준비율**: 필수 자재 줄 중 가장 낮은 값(병목 기준, 평균 아님).
- **잔여 공급**: 공급 − 배정. 남은 입고·재고를 보여 준다.

## 다음
- #9 대응안 비교가 `LineStatus`의 부족분을 쓴다. #10 `DQ_Issues`가 `DataIncomplete` 규칙을 쓴다.
- 오케스트레이터 결정 필요: ① Q04와 DataIncomplete ② ResidualSupply Option 범위 ③ Kpi.Scope 형식(`PART-001` vs `PART:PART-001`) ④ `자료 없음` 값을 계약서에 확정.
