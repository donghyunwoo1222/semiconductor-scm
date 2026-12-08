# TIL #7: 수요 정렬·현재 가용 재고·3단계 순차 배정 (Power Query)

## 목표
#6이 만든 표준 표(`stg_*`)와 `Cfg`를 읽어, 설치 이벤트의 자재 줄(Demand)에 "재고 → 선택된 대응안 → 입고예정 로트" 순서로 공급을 한 번씩만 나눠 주는 쿼리 5개(`OptionActive`, `DemandSorted`, `AvailableNowDetail`, `AvailableNow`, `Allocation`)를 `pq/`에 만든다. 후행 #8이 줄 상태·KPI를 이 표에서 계산한다.

## 한 일
- `pq/OptionActive.pq`: 대응안마다 활성 여부(`IsActive`)와 제외 사유(`STATUS`/`INACTIVE_EVENT`/`Q04`/`Q06`), 이관 가능량(`TransferableQty`).
- `pq/DemandSorted.pq`: Planned·Confirmed 이벤트의 줄만, 활성 Reschedule 반영한 유효 필요일, 4단 정렬과 `SortRank`.
- `pq/AvailableNowDetail.pq` → `pq/AvailableNow.pq`: 원천 4종(재고·입고·대응안·반납)을 한 표에 담아 `Counted`/`Reason`을 붙이고 자재별로 합산.
- `pq/Allocation.pq`: 세 번 훑는 순차 배정. 행 단위 결과 `Allocation`.
- `verify/inject_queries.ps1`: 새 쿼리 5개를 의존 순서대로 주입하고 시트 표로 적재하도록 최소 변경(순서 함수, 적재 목록, 이전 시트 정리).
- 작업용(Git 제외, `work/s7/`): 상태별 일괄 실행(`run_state.sh`, `run_all.sh`), 대조(`cmp.py`), 불변식 점검(`inv.py`), 경계 사례 생성(`mkcases.py`).

## 결정과 이유 (버린 대안)
- **Q06 계열**: Transfer와 Expedite를 한 계열로 묶고 Reschedule은 따로 본다. 계약서 6.3이 "활성 안이 둘 이상이면 첫 건만 쓴다"고 하므로 한 줄에 Stage 2 공급이 하나만 생긴다. 버린 대안: Transfer·Expedite를 따로 계열로 보기(한 줄에 둘이 함께 배정돼 6.3 문장과 어긋남).
- **Q04 판정 순서**: 상태·이벤트 검사 → Q04 → Q06. Q04 위반 안은 후보에서 빠지므로 Q06 중복 판정에 끼지 않는다.
- **Q04 계산 범위**: 모든 Transfer에 계산해 `TransferableQty`에 남기고, 배정 제외는 활성 후보에만 적용(이슈 위험 항목). "다른 안 수량"에는 이벤트가 비활성이어도 Selected·Shipped·Received 상태면 포함(계약서는 상태만 명시).
- **Received 대응안**: 이벤트와 상관없이 가용 재고 풀에 더한다. Q04 위반 이관만 `Counted=N, Reason=Q04`.
- **반납은 모두 내역에 남김**: 검사 대기·불합격은 `Counted=N, Reason=NOT_PASSED`로 표에 보이게 했다(#9·설명용). 합산에는 안 들어간다.
- **Stage 2는 줄별 독립 계산**: 한 (이벤트, 자재)에 줄이 하나(중복은 #6이 격리)이고 활성 안도 하나라서 누적 상태가 필요 없다. Stage 1·3만 `List.Accumulate`.
- **`InboundPolicy`**: Sequential이 아니면 `Allocation`이 오류를 낸다(확장 지점만 두라는 이슈에 맞춰 조용히 무시하지 않음).
- 버린 대안(배정 방식): 표 조인으로 계산. 순서 의존 누적이라 조인으로는 "앞 줄이 이미 쓴 만큼"을 표현하기 어려워 `List.Accumulate`로 했다.

## 막힌 점과 해결
- `inject_queries.ps1`을 파이썬으로 고치다 BOM이 두 번 붙고 줄바꿈이 LF로 바뀌어 PowerShell 파서가 실패했다. BOM 한 개·CRLF로 되돌려 해결(diff 12줄).
- Bash heredoc으로 파일을 쓰다 한 번 실패해 파일 저장 도구로 바꿨다(코드 문제 아님).

## 검증 결과 (실행한 것만)
실행: 상태마다 `verify/load_csv.ps1 -Create`(종료 0) → `verify/inject_queries.ps1 -DumpDir ...`(종료 0, 새로 고침 오류 0) → `python -I verify/spec_calc.py <입력> <출력>`(종료 0) → `python -I work/s7/cmp.py`.
- **골든 S0~S8(10개 상태)**: `Allocation` 행을 (DemandID, Stage, SupplyID)로 정렬해 검증기 출력과 비교해 **10/10 행 단위 일치**(S0 5행, S1 5, S2 5, S3 4, S4 5, S5 5, S6 5, S7a 5, S7b 5, S8 5).
- **AvailableNow**: S0 P1 15·P2 4·P3 20, S3 P1 20, S7a P2 4, S7b P2 6(이슈 표와 일치).
- **B 줄(D-02)**: S0 재고 5+IB-001 5(12-14, N), S1 OPT-T 5(12-10, Y), S2 OPT-T(12-12, N), S4 IB-001(12-14 ≤ 유효 필요일 12-14, Y), S5 OPT-E(12-11, Y), S6 OPT-T(ETA 빈 값, Unknown), S8 OPT-T는 `Q04, IsActive=N, TransferableQty=5` → IB-001 5(N).
- **경계·음성(추가 입력 8개를 만들어 검증기와도 대조, 모두 일치)**: N1(같은 날짜·우선순위 → EventID 순), N2(PriorityOrder=Desc → Priority 큰 값 먼저), Priority null 맨 뒤(Asc), N3·N4(스냅샷일 12-07 입고는 `BEFORE_SNAPSHOT`, AsOf 12-08 입고는 가산, 12-09는 `FUTURE`, PART-001 가용 19), N11(CEN-S 입고·반납 무시), N5(OPT-E 활성, OPT-T `Q06`), N6(안 수량 8, 부족분 5 → 5만 배정), N9(Done 이벤트의 Selected → `INACTIVE_EVENT`), N10(Cancelled 이벤트 줄은 `DemandSorted`에 없음), N7·N8(ETA 빈 로트 2건은 날짜 있는 로트 뒤 `InboundID` 순·Unknown, ETA 12-06 ≤ AsOf 로트도 배정), N12(재고 0이고 공급 없음 → 해당 줄 행 없음, 오류 없음).
- **Settings 반영**: PriorityOrder=Desc와 AsOfDate 12-12(S3)·12-08(S7b)로 결과가 바뀜.
- **불변식**: 18개 입력(골든 10 + 추가 8) 모두 "재고·로트·대응안별 배정 합 ≤ 수량, 줄별 배정 합 ≤ Qty", `Allocation` 키 (DemandID, Stage, SupplyID) 유일.
- **리터럴 검색**: 새 `pq` 5개에서 `TODAY`·날짜·ID(PART-/EV-/CEN-/OPT-/IB-) 리터럴 0건(주석 줄 제외).
- Excel 프로세스: 모든 실행 뒤 0개.

## 확인하지 못한 것
- 성능: `Allocation`은 리스트 이어붙이기 누적이라 줄 수에 제곱으로 느리다. 골든(줄 4개)과 소규모 경계 사례만 실행. 무작위 대량 입력(#13)은 안 돌려 봤다.
- Power BI 환경, 시스템 지역을 바꾼 실행.
- 이슈 보고 형식의 "통과 N/22"는 22개 항목을 정확히 세는 기준이 없어 위 개수로 대체했다.
- 이슈 표의 "S0~S8" 중 합산 지표(현재 확보율 등)는 #8 범위라 이 이슈에서는 `Allocation`·`AvailableNow`까지만 확인했다.

## 배운 점
- 순서 의존 누적(앞 줄이 쓴 만큼 뒤 줄에서 빠짐)은 M에서 `List.Accumulate`로 표현하고 상태 레코드에 "남은 수량"을 담으면 된다.
- 규칙이 "한 줄에 한 안만"이면 단계 하나는 누적이 필요 없어진다. 규칙을 먼저 좁히면 코드가 짧아진다.

## 업무 지식
- **가용 재고(AvailableNow)**: 지금 쓸 수 있는 수량. 최신 스냅샷 재고에, 스냅샷 이후 ~ 기준일 사이에 실제로 도착한 입고·이관·반납만 더한다.
- **순차 배정**: 우선순위(필요일 빠른 줄) 순서로 공급을 소진하는 방식. 앞 줄이 쓴 공급은 뒤 줄이 못 쓴다.
- **로트**: 입고예정 한 건. **Reschedule**: 수량 없이 필요일·설치일을 미루는 대응안.

## 계약서·이슈와 어긋나거나 모호한 지점
1. 위 "Q06 계열" 해석(Transfer+Expedite 한 계열)은 이슈 6.2의 "같은 계열(Transfer/Expedite)"을 그렇게 읽은 것이며, 검증기 결과와도 같다.
2. Received 대응안이 Done/Cancelled 이벤트에 걸려도 풀에 가산한다(이슈 위험 항목대로). 계약서가 정하지 않은 부분.
3. 이슈 본문의 브랜치명 `issue-7-pq-allocation`, 작업 폴더 `work/issue7/`는 지시(브랜치 `issue-7-allocation`, `work/s7/`)를 따랐다. 작업 브랜치는 `issue-7-allocation`.

## 다음
- #8: `Allocation`·`AvailableNow`·`DemandSorted`·`OptionActive`로 줄 상태·KPI·ResidualSupply.
- #10: `AvailableNowDetail`의 `Reason`(FUTURE, BEFORE_SNAPSHOT → Q07), `OptionActive`의 Q04·Q06을 DQ 표로.
- #13: 무작위 대량 데이터에서 `Allocation` 성능 확인.

## 변경 파일
- 신규: `pq/OptionActive.pq`, `pq/DemandSorted.pq`, `pq/AvailableNowDetail.pq`, `pq/AvailableNow.pq`, `pq/Allocation.pq`, `docs/til/issue-7.md`, `docs/explain/07_allocation.md`
- 수정: `verify/inject_queries.ps1`(배정 5개 주입·적재)
- Git 제외(`work/s7/`): `run_state.sh`, `run_all.sh`, `cmp.py`, `inv.py`, `mkcases.py`, 상태별 통합문서·덤프·로그
