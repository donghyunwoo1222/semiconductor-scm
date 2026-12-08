# TIL #9: 대응안 비교·손익분기·상태 전이 검사 (Power Query)

## 목표
부족분을 메우는 대응안 3종(이관 Transfer, 긴급 Expedite, 일정 조정 Reschedule)을 지연일·총비용·여유일·배지로 비교하는 결과 표 `OptionCompare`, 두 안의 총비용이 같아지는 하루 지연 손실을 구하는 `Breakeven`, 허용되지 않는 상태 전이를 `Q08`로 내보내는 `OptionTransition`을 `pq/`에 만든다. 후행 #12(회귀 대사), #14·#15(화면)가 이 표를 읽는다.

## 한 일
- `pq/OptionBase.pq`: 대응안(Rejected·Cancelled 제외)에 부족분·유효 필요일(`LineStatus`)·설치일을 붙여 지연일, `CoversShortfall`, 여유일, 배지, 총비용을 계산. 리드타임 값(모드·Incoterm·운송일·통관일·ETA·EtaStatus)은 보존하고 `EtaLabel`(확정/미확정/지연이력 + 파생 여부, 확률 없음)과 `DelayCostAssumption`("가정: 20만원/일")을 붙인다.
- `pq/OptionCompare.pq`: `OptionBase`에서 계약서 7장의 10개 열을 순서대로 선택.
- `pq/Breakeven.pq`: 같은 (이벤트, 자재)에서 `CoversShortfall=Y`이고 총비용이 있는 안의 모든 쌍.
- `pq/fn_TransitionOk.pq`, `pq/OptionTransition.pq`, `pq/prep_StatusLog.pq`: 전이 허용 판정 함수, Q08 목록(값 수준 + 시험용 `StatusLog`).
- `verify/inject_queries.ps1`: 출력 목록에 `OptionBase, OptionCompare, Breakeven, OptionTransition` 이름만 추가(1줄).
- 작업용(Git 제외, `work/s9/`): 상태별 실행 `run_state.sh`, 대조 `cmp.py`, 경계 사례 생성 `mkcases.py`, StatusLog 시험 `statuslog.ps1`.

## 결정과 이유 (버린 대안)
- `DelayCostPerDay`·`BufferDays`·`CostUnit`은 `Cfg`에서만 읽는다. 날짜·ID·수량·20 리터럴 0건(코드 줄 `grep` 결과 0건).
- 계약서 6.5에 따라 Reschedule은 `CoversShortfall=Y` 고정, `MarginDays` 빈 값. 이슈 본문의 "OnTimeQty ≥ Qty이면 Y" 제안은 계약서가 우선이라 쓰지 않았다.
- 배지 구분자는 이슈 문구대로 `; `(검증기는 ` / `).
- 같은 상태끼리(예: Received → Received)는 전이가 아니므로 허용. 계약서에 없는 해석이다.
- `Excel.CurrentWorkbook()`은 다른 쿼리를 참조하는 쿼리와 섞으면 `Formula.Firewall`에 막혀(처음 `OptionTransition`이 이 오류로 실패) 읽기만 하는 `prep_StatusLog`로 분리했다. 버린 대안: 방화벽 수준 끄기(설정 변경이라 하지 않음).
- `PerDay`는 소수 둘째 자리, 0.5는 올림(`RoundingMode.AwayFromZero`).
- 버린 대안: 손익분기를 대표 2안만 계산(계약서 11장 축소 규정). 모든 쌍 구현이 되어 쓰지 않았다.

## 막힌 점과 해결
- `OptionTransition`의 Firewall 오류 → `prep_StatusLog` 분리.
- Excel 새로 고침이 간헐적으로 실패했다(`HRESULT 0x80040E4E` 또는 통합문서 열기 실패). 골든 S4·S5, 경계 사례 N1·N6, StatusLog 주입에서 한 번씩 났고 같은 입력으로 다시 돌리면 통과했다. 원인은 확인하지 못했다(직전 Excel 정리와 겹쳤을 가능성만 추정).

## 검증 결과 (실행한 것만)
실행: 상태마다 `verify/load_csv.ps1 -Create`(종료 0) → `verify/inject_queries.ps1 -DumpDir ...`(종료 0) → `python -I verify/spec_calc.py`(종료 0) → `work/s9/cmp.py`(행 단위, 숫자는 소수 4자리 비교).
- **골든 S0~S6, S7a, S7b, S8 10개 상태 × (OptionCompare, Breakeven) = 20개 표 전부 행 단위 일치(차이 0)**. S4·S5는 첫 실행 새로 고침 오류 뒤 재실행에서 통과.
- **기준 숫자**(쿼리 결과): S0 총비용 T 35, E 120, R 140, R 지연일 3, T 여유일 1, E 여유일 0(`여유 부족`), 손익분기 E vs R 13.33, T vs E·T vs R은 `교차 없음, 우세안 = OPT-T` / S2 T 지연일 1·여유일 −1(`지연`)·총비용 55, T vs E 85 / S5 E 여유일 0 `여유 부족` / S6 OPT-T `비교 불가`, 지연일·총비용 빈 값 / S4 R 지연일 3.
- **경계·음성 사례**(S0 사본 수정, 검증기와도 대조): N1(BufferDays 2: 여유일 2 → `여유 부족`, 3 → 배지 없음) 일치, N2(DelayCostPerDay 30 → R 170, 손익분기 13.33 그대로) 일치, N3(T·E 같은 AddCost → 교차 없음, 우세안 OPT-E) 일치, N6(Qty 6, `CoversShortfall=Y`) 일치, N8(ETA = 필요일 당일 → 지연 0·여유 0) 일치, N9(Rejected·Cancelled 제외) 일치, N11(ShipDate+운송일로 ETA 파생) 일치.
- **검증기와 다른 3건(샘플에 맞춰 고치지 않았다, 결정은 아래)**:
  1. N4(부족분 5, Qty 3, ETA 12-12): 쿼리 `미충족 2; 지연`, 검증기 `미충족 N / 지연`. 검증기는 N을 숫자로 바꾸지 않고(문자 그대로 "N") 구분자도 다르다. 계약서에는 `미충족 N`(N = 부족분 − 안 Qty)과 이슈의 `; `뿐이라 쿼리가 맞다고 본다. 구분자는 계약서에 확정 문구가 없다.
  2. N7(Reschedule의 Status=Shipped): 처음엔 쿼리가 행을 남겼으나(검증기와 다름) 오케스트레이터 결정(Reschedule의 활성 상태는 Selected뿐, 계약서 6.6)에 따라 Shipped·Received Reschedule은 OptionCompare·Breakeven 대상에서 뺐다. 재대조 결과는 아래 "결정 뒤 재실행"에 적는다. Q08 표시는 #10이 하고, `OptionTransition`은 그대로 둔다.
  3. N10(줄이 없는 자재의 긴급안): 쿼리 `CoversShortfall=N`, 검증기 빈 값. 계약서 7장은 Y/N이라 빈 값은 스키마에 맞지 않아 N으로 했다. 계약서에 없는 규칙이다.
- **전이 검사**: `StatusLog` 12행 중 Proposed → Shipped, Received → Cancelled, Selected → Rejected 3건이 Q08(허용 전이와 같은 상태 기록은 통과). 값 수준으로 Reschedule의 Shipped도 Q08(N7). 허용되지 않는 전이 3종 이상 조건 충족.
- Excel 프로세스: 실행 뒤 0개.

## 결정 뒤 재실행 (Reschedule Shipped·Received 제외 반영)
- 같은 순서(load → inject → spec_calc → cmp)로 골든 10개 상태와 경계 사례 10개(N1~N11, N5 없음)를 새로 돌렸다. 주입 실패는 S2에서 1회(재실행에서 통과, 이전 결과가 남지 않게 출력 폴더를 지우고 다시 실행), 나머지 종료 0.
- **골든 10개 상태 × 표 2개 = 20개 전부 차이 0.**
- **경계 사례**: N1·N2·N3·N6·N7·N8·N9·N11 차이 0(N7은 Reschedule Shipped가 비교에서 빠져 검증기와 일치). 남은 차이 2건은 결정으로 유지: N4 배지(`미충족 2; 지연` vs 검증기 `미충족 N / 지연`), N10 `CoversShortfall`(`N` vs 빈 값). 검증기·계약서는 오케스트레이터가 고친다.
- Excel 프로세스: 실행 뒤 0개.

## 확인하지 못한 것
- 간헐적 Excel 새로 고침 오류의 원인.
- 이슈의 "쌍별 손익분기에서 같은 (이벤트, 자재) 밖 안끼리는 비교하지 않는 것이 맞는지": 구현은 같은 줄 안에서만 비교했고 맞는지는 확인하지 못했다.
- 수천 줄 이상의 성능, `RefreshAll` 단일 호출 경로(주입 스크립트의 쿼리별 새로 고침만 실행), Power BI.

## 배운 점
- Power Query는 통합문서를 읽는 쿼리와 다른 쿼리를 참조하는 쿼리를 분리해야 한다(`Formula.Firewall`).
- 계약서가 한 사례를 두 장에서 다르게 읽히게 하면(Q08 "계산은 그대로 읽음" vs "격리") 구현끼리 어긋난다. 숫자 대조가 이런 차이를 먼저 드러낸다.

## 업무 지식
- **리드타임**: 주문부터 도착까지의 기간. **Incoterm**: 운송 책임 구간을 정하는 약속 규칙(여기서는 값만 보존).
- **총비용**: 추가 비용 + 늦어지는 날 × 하루 지연 손실. 하루 지연 손실(20만원)은 가상 가정이다.
- **손익분기**: 두 안의 총비용이 같아지는 하루 지연 손실. 이보다 손실이 크면 지연이 적은 안이 유리하다.

## 다음
- 오케스트레이터 결정(반영함): ① 배지 `미충족 N; 지연` 형식 유지 ② Reschedule의 Shipped·Received는 OptionCompare에서 제외 ③ 줄 없는 자재 `CoversShortfall=N` 유지. 검증기·계약서는 오케스트레이터가 고친다(① ③은 검증기와 계속 다르다).
- #10이 `OptionTransition`을 `DQ_Issues`로 합친다. #12가 회귀 대사에서 이 두 표를 읽는다.

## 요약 3줄
- 무엇을: 대응안 비교·손익분기·전이 검사 쿼리 5개와 설명서를 만들었다.
- 결과: 골든 10개 상태 × 표 2개 행 단위 일치. 총비용 35/120/140, 손익분기 13.33·85, 경계 10개 중 8개 일치(2개는 유지 결정), 전이 위반 3건 Q08.
- 남은 것: 검증기와 다른 2건(배지 표기, 줄 없는 안, 검증기 쪽 수정 대기), 간헐적 Excel 새로 고침 오류 원인 미확인.
