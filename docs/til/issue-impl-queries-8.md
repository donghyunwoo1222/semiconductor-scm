# TIL: 검증 1차 결정 8건을 Power Query에 구현

## 목표
계약서 7장 "검증 1차 결정(2026-12-09)" 8건과 보충 3줄, 8장 Q04·Q07·Q08·I02를 `pq/` 쿼리에 반영한다. 골든 S0~S8 결과 표(Allocation, LineStatus, EventStatus, ResidualSupply, Kpi, OptionCompare, Breakeven, DQ_Issues)는 바뀌지 않아야 한다.

## 한 일 (결정마다 커밋 1개)
| 결정 | 바뀐 파일 | 내용 |
|---|---|---|
| ⑧ Received 이관은 Q04 대상 아님 | `DQ_Found`(Q04), `AvailableNowDetail` | Q04는 Selected·Shipped Transfer만. 재고 풀에서 Q04 사유로 빼던 부분 삭제(날짜 사유만 남음). 다른 이관의 가능량 합(`OptionActive`)에는 Received가 그대로 들어간다 |
| ① Transfer 출발 센터 = 주창고 | `prep_ResponseOptions` | 격리 사유 `SRC_IS_PRIMARY`(Q08) |
| ⑥ 대응안 EventID가 Events에 없음 | `prep_ResponseOptions` | 격리되지 않은 Events 행의 EventID에 없으면 `REF_MISSING`(Q08, Received 포함) |
| ③ 입고 격리 | `prep_Inbound` | Received의 `ReceivedQty` 공란·0(`QTY_BLANK`), Open인데 `ReceivedQty>0`이고 `ReceivedDate` 공란(`DATE_BLANK`) 추가 |
| ⑤ 자재 존재 | `prep_Demand` | `PartOk` = 재고·입고·반납·실사·대응안 5개 표 PartID 합집합(격리 행 포함) |
| ② 미래 스냅샷 | `stg_Inventory`, `DQ_Found` | `SnapshotDate > AsOfDate` 행은 최신 선택에서 제외, 없어지면 기존 합성 규칙. Q07 행은 `DQ_Found`에서 낸다(`IngestNotes`가 아님) |
| ④ 격리된 Demand의 DataIncomplete | `LineIncomplete` | `Quarantine`의 Demand 행 EventID·PartID와 같은 줄도 Y |
| ⑦ 헤더 맞춤·I02 | `fn_MatchCols`(새), `fn_ApplyMaps`, `fn_Specs`(새), `prep_*` 7개, `Cfg`, `IngestNotes`(새), `DQ_Found`, `DQ_Rules`, `verify/inject_queries.ps1`(1줄) | 아래 참조 |

⑦ 상세: `fn_MatchCols(TableName, Src, Cols)`가 {Col, Mapped, Header} 표를 돌려준다(ColumnMap 적용 + Trim·대소문자 무시로 실제 헤더 찾기). `fn_ApplyMaps`는 이를 써서 열을 고르고(없으면 필수는 전체 실패, 선택은 null 열), `IngestNotes`는 같은 함수로 선택 열의 누락을 찾아 I02(RowKey `<표>.<열>`)를 낸다. 선택 열 목록이 prep_*와 IngestNotes에 중복되지 않도록 열 정의를 `fn_Specs`(레코드: 표 이름 → 열 정의 목록) 한 곳에 옮겼다. `prep_*`는 `fn_Specs[표]`를 쓴다. Settings도 같은 곳에 두고 `Cfg`가 읽는다(Settings.Note가 선택 열). `IngestNotes`는 `DQ_Found`의 `All` 끝에 합쳤고 `DQ_Rules`에 I02(정보, 필수)를 더했다. 시트에 올려 CSV로 대조할 수 있게 `inject_queries.ps1`의 `$AllocNames`에 `IngestNotes`만 추가했다.

## 결정과 이유 (버린 대안)
- 열 정의를 `fn_Specs`로 모은 것: 버린 대안은 IngestNotes에 선택 열 목록을 따로 적는 것(두 곳이 어긋나면 I02가 틀린다). 이름을 `fn_`로 시작하게 한 것은 `inject_queries.ps1`의 주입 순서 규칙(fn_ 먼저)을 바꾸지 않으려는 것이다(값은 함수가 아니라 레코드).
- Q07(미래 스냅샷) 행은 `DQ_Found`에 둔다: 이미 Q07이 거기 있고 `prep_Inventory`의 PK 키를 그대로 RowKey로 쓸 수 있다. 버린 대안: IngestNotes(I02 전용으로 둠).
- ④는 `LineStatus`를 고치지 않고 `LineIncomplete`에 둔다: 이미 전이 위반 Q08을 합치는 곳이라 같은 모양이다. 결과 대조는 `LineIncomplete`의 DataIncomplete를 쓴다(`LineStatus.DataIncomplete`는 수집 격리의 같은 자재만 본다, 아래 남은 것).
- ⑤ 순환 참조 없음: `prep_Demand` → `prep_ResponseOptions` → `prep_Events`, `Cfg`. 어느 것도 Demand를 읽지 않는다.
- ⑧ `OptionActive`는 손대지 않았다(Received는 이미 상태 필터로 활성 후보에서 빠지고, `TransferableQty`는 다른 이관의 합에 Received를 포함).

## 계약서에 없어 내가 정한 것 (확인 필요)
- 새 격리 사유 코드 이름(`SRC_IS_PRIMARY`, `QTY_BLANK`)과 I02·Q07(미래 스냅샷)의 Detail 문구. Detail은 대사 키가 아니다.
- Q07(미래 스냅샷)의 `TableName`=`Inventory`, `RowKey`=`PartID|CenterID|SnapshotDate`(Q08의 복합 키 규칙을 따름).
- I02의 `TableName`=표 이름. Settings도 5장 표이므로 `Settings.Note`가 없으면 I02 한 건(골든에는 Note 열이 있어 안 나온다).
- Events의 `Priority`: 5장 표는 `Priority*`(필수)인데 `prep_Events`의 열 정의는 R=false(선택)로 되어 있었고 그대로 옮겼다. 그래서 `Priority` 열이 통째로 없으면 쿼리는 I02를 내고 검증기는 입력 오류로 본다. 계약서 5장 4항("Priority가 null이면 최후순")과도 섞여 있어 계약서 쪽 정리가 필요하다.

## 막힌 점과 해결
- `Formula.Firewall`(쿼리가 통합문서를 읽으면서 다른 쿼리를 참조) 오류가 날까 걱정했으나 `IngestNotes`가 `Excel.CurrentWorkbook`과 `fn_Specs`·`fn_MatchCols`를 함께 써도 새로 고침이 성공했다.
- 작업용 실행 스크립트가 검증기 출력 폴더(`work/q8/spec`)가 없어 로그를 못 써서 첫 일괄 실행에서 `load fail`처럼 보였다. 폴더를 만들게 고쳤다(쿼리 문제 아님).
- `data/csv/alt`는 원천 헤더(`SRC_*`)를 쓰므로 `verify/load_csv.ps1`이 헤더 불일치로 거부한다. 작업용 복사본(`work/q8/load_csv_alt.ps1`)이 CSV 헤더를 그대로 쓰게 해서 시험했다.

## 검증 결과 (실행한 것만)
실행 방식: 상태마다 `verify/load_csv.ps1 -Create`(작업 사본 `work/q8/wb/`) → `verify/inject_queries.ps1 -DumpDir`(출력 폴더를 먼저 비움, 새로 고침 실패 시 최대 3회 재시도. 변경 후 S4 첫 시도 1회와 alt 첫 시도 1회가 실패해 같은 입력으로 재시도해 통과, 나머지는 재시도 0회) → CSV 비교. 기준은 `main`(변경 전) 쿼리를 같은 입력으로 돌린 결과다.
- **골든 S0·S1·S2·S3·S4·S5·S6·S7a·S7b·S8과 alt(대체 스키마, 작업용 적재기)**: 변경 전·후 결과 CSV 25개를 행 단위로 비교(순서 무시, 문자열 그대로)한 결과, 차이는 `DQ_Rules`의 I02 행 추가 1건뿐이고 새 표 `IngestNotes`(0행)가 생겼다. 8개 결과 표(Allocation, LineStatus, EventStatus, ResidualSupply, Kpi, OptionCompare, Breakeven, DQ_Issues)는 전 상태에서 동일하다.
- 같은 결과 표를 변경 후 쿼리 대 `python -I verify/spec_calc.py`로 대조(`work/q8/cmp.py spec`): 문자열 열은 그대로 비교, 숫자 열은 검증기가 비율 4자리·비용 2자리로 반올림하므로 오차 0.00005 이내면 같다고 보았고 `DQ_Issues.Detail` 문구는 비교에서 뺐다(RuleID·Severity·TableName·RowKey는 그대로). **골든 10개 상태와 alt 모두 8개 결과 표 차이 0**(검증기도 이 상태들에서는 8결정이 서로 어긋나지 않는다).
- 오류 사례(골든 S0를 바탕으로 `work/q8/cases/C1~C8`, 결정마다 하나): 아래 표.

| 사례 | 결정 | 쿼리 결과(계약서 문구와 일치 여부) |
|---|---|---|
| C1 | ① | OPT-X(Transfer, 출발 CEN-P, Selected)가 Q08(`SRC_IS_PRIMARY`)로 격리, Allocation·ResidualSupply·OptionCompare에서 빠짐, Q04 없음. PART-001 줄은 DataIncomplete=Y |
| C2 | ② | PART-001의 미래 스냅샷(12-20, 99개) 무시 → 재고 15 그대로, Q07 2건(`PART-001|CEN-P|2026-12-20`, `PART-003|CEN-P|2026-12-20`). PART-003은 주창고 스냅샷이 미래 하나뿐이라 합성 행(0, 1900-01-01, IsSynthetic=Y) |
| C3 | ③ | IB-002(Received, 수량 공란), IB-003(Received, 수량 0), IB-004(Open, 수량 3, 일자 공란) 모두 Q08 격리 |
| C4 | ④ | D-02·D-05(줄 중복), D-06(Qty 0, 없는 자재) 격리. D-01(같은 PART-001)·D-03(같은 EV-C) DataIncomplete=Y, D-04는 N |
| C5 | ⑤ | PART-003 재고 행이 형식 오류(`abc`)로 격리돼도 D-04는 Q08이 아니다(자재 존재 합집합). 검증기와 8개 표 차이 0 |
| C6 | ⑥ | OPT-Z(없는 EV-Q, Received)·OPT-Y(격리된 EV-BAD를 가리킴) Q08 `REF_MISSING`. 검증기와 차이 0 |
| C7 | ⑧ | Received 이관 OPT-RT(수량 8 > 가능량 5)는 Q04 아님, PART-001 AvailableNow 15+8=23. 다른 Selected 이관 OPT-S2는 가능량 7−2−8=−3이라 Q04 |
| C8 | ⑦ | 통합문서 헤더를 `  receivedqty `(공백·소문자), `partid`로 바꿔도 맞고 I02 없음. Inbound.ShipDate 열 삭제 → I02 `Inbound.ShipDate`, ColumnMap이 없는 `Due_Date`를 가리킴 → I02 `Returns.DueDate`, Settings.Note 열 삭제 → I02 `Settings.Note`. 나머지 결과는 S0와 같다(차이는 I02와 null이 된 DueDate뿐) |

- 사례 C1·C2·C3·C7은 검증기가 아직 8결정을 반영하지 않아(`impl-verifier-8` 브랜치는 `main`과 같은 커밋) 차이가 난다. 차이는 모두 결정 내용 그대로다(C1: 검증기는 OPT-X를 배정, C2: 미래 스냅샷 99를 최신으로 씀, C3: IB-002·003 미격리, C7: OPT-RT를 Q04로 봄). C4(EventStatus가 `자료 없음` 대 빈 값 1건, #8 이전부터 있던 표기 차이)·C5·C6은 검증기와 같다(C4 나머지 7개 표 차이 0).
- 검증기 시험(`python -I verify/test_spec_calc.py`)은 다른 에이전트가 수정 중이라 실행하지 않았다.

## 남은 것·확인 못한 것
- 검증기가 8결정을 반영한 뒤 C1·C2·C3·C7과 ⑦(C8은 CSV로 표현할 수 없어 통합문서 헤더 변경이 필요)을 다시 대조해야 한다. 지금은 쿼리 결과를 계약서 문구에 맞춰 사람이 읽고 확인했다.
- `LineStatus.DataIncomplete` 열은 수집 격리(공급 표)의 같은 자재만 보고 ④(격리된 Demand의 같은 EventID·PartID)와 전이 위반은 반영하지 않는다. 결정 4 결과는 `LineIncomplete.DataIncomplete`가 낸다. 소비하는 쪽(대시보드)은 `LineIncomplete`를 써야 한다.
- 무작위 데이터(`data/csv/random`), 수천 줄 규모 성능, Power BI는 확인하지 못했다.

## 배운 점
- 한 함수(`fn_MatchCols`)를 두 곳(열 고르기, I02)이 같이 쓰게 하면 "어느 열이 없다고 볼지"가 어긋나지 않는다.
- 문자열 그대로 비교하면 숫자 표기(0.5 vs 0.5000) 차이가 전부 잡힌다. 숫자 열만 오차 비교로 나누는 것이 현실적이다.

## 업무 지식
- 격리(Q08): 오류 행을 계산에서 빼고 따로 모아 두는 것. 주창고: 계산의 기준이 되는 재고 센터. 스냅샷: 특정 날짜의 재고 조회 값. 합성 행: 재고 행이 없을 때 0으로 가정해 만든 행. I02: 선택 열이 원천에 없어 비어 있다는 정보 알림.

## 다음
- 검증기(`verify/spec_calc.py`)가 8결정을 반영하면 C1·C2·C3·C7과 골든 전체를 다시 대조한다(아래 남은 것 참조).
- `LineStatus.DataIncomplete`를 `LineIncomplete`와 합칠지 결정.

## 후속 작업 (검증기 PR #39 병합 후)
- `origin/main`을 브랜치에 병합(충돌 없음).
- **DataIncomplete를 `LineStatus` 한 곳으로**: 계약서 7장이 이름 붙인 `LineStatus` 표의 `DataIncomplete` 열이 직접 계산한다. Quarantine의 모든 표 격리 행(Demand 포함)과 같은 EventID 또는 같은 PartID인 줄, 그리고 `OptionTransition`(상태 전이 위반 Q08)이 걸린 (이벤트, 자재) 줄이 Y. 순환 없음(`OptionTransition`은 `LineStatus`를 읽지 않는다). `LineIncomplete.pq`는 삭제하고 `inject_queries.ps1` 목록에서도 뺐다. `EventStatus`에는 DataIncomplete 열이 없어 전파할 곳이 없다. 버린 대안: LineIncomplete를 남기고 LineStatus가 그것을 읽는 것(이름이 둘이라 헷갈림).
- **Events.Priority 열 필수화**: `fn_Specs`의 열 정의에 `Q=true`(열은 필수, 셀은 빈 값 허용)를 더해 `fn_Prep`이 필수 열 목록에 포함시킨다. 열이 없으면 "필수 열 없음: Events.Priority" 전체 실패, 셀이 비면 5장 4항대로 최후순(격리 아님). `R=true`로 바꾸면 빈 셀이 격리돼 버려서 `Q` 표시를 따로 뒀다. `IngestNotes`는 `Q` 열을 선택 열로 보지 않는다.
- 재실행(새 검증기, 출력 폴더 비움, 재시도 0회): 골든 S0~S8(S7a·S7b 포함)과 alt는 변경 전(main) 대비 8개 결과 표 동일(차이는 `DQ_Rules`의 I02 행과 새 표 `IngestNotes`뿐), 검증기와 8개 결과 표 차이 0. 사례 C1·C2·C3·C5·C6·C7·C10 차이 0(문자열 그대로, 숫자 열만 0.00005 오차, `DQ_Issues.Detail` 제외). C8은 I02 3건 기대와 일치(CSV로 표현할 수 없어 검증기 대조 아님), C9(통합문서에서 Priority 열 삭제)는 새로 고침 전체 실패 "필수 열 없음: Events.Priority".
- C4는 EventStatus 1건 차이가 남는다: 줄이 모두 격리된 이벤트(EV-B)의 상태를 쿼리는 `자료 없음`, 검증기는 빈 값으로 낸다. 원인은 계약서가 이 값을 정하지 않아 쿼리는 프로젝트 규칙("데이터 없으면 자료 없음")과 #8의 제안값을, 검증기는 README 해석 12(빈 값)를 따른 것이다. 결정이 필요해 바꾸지 않았다.
- 새 사례 C10(Reschedule이 Shipped, 전이 위반 Q08): D-03이 DataIncomplete=Y로 검증기와 일치.
- 위 "남은 것"의 LineStatus.DataIncomplete 항목과 "검증기 미반영" 항목은 해소됐다.
