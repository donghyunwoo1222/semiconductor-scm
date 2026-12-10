# spec_calc 독립 검증기

계약서(`docs/P0_설계계약서.md`)만 보고 만든 명세 계산기다. 표준 라이브러리만 쓴다. 이 작업 중 `pq/`, `.xlsx`, `.pq`, 쿼리 코드, 다른 작업 사본은 열지 않았다.

## 실행

```
python -I verify/spec_calc.py <입력폴더> <출력폴더>        # 종료 코드 0 정상 / 1 불변식 위반 / 2 입력 오류
python -I verify/test_spec_calc.py                          # 시험 105개 (python -m unittest verify/test_spec_calc.py 도 됨)
```

주의: `python -I -m unittest verify/test_spec_calc.py`는 `-I`가 현재 폴더를 import 경로에서 빼서 `No module named 'verify'`로 실패한다. 시험 파일을 직접 실행하면 된다.

## 계약서 해석 (모호해서 고른 것, `docs/spec_ambiguities.md` 대신 여기에 둔다)

범례: [불일치] 계약서 문구끼리 또는 9.2와 충돌 / [해석] 계약서가 정하지 않아 고른 것.

1. [불일치] **S3 DQ**: 9.2는 `Q02, I01`만 적었으나 6장·8장 규칙대로면 `Q09(RET-001)`이 더 나온다. S3의 AsOfDate 12-12가 RET-001 DueDate 12-10보다 늦고 검사 대기이기 때문이다. 검증기는 규칙을 따른다. 계약서 9.2 S3에 Q09를 추가하거나, Q09 조건을 고쳐야 한다.
2. [불일치] **Q10 경계**: 6.3은 "ETA ≤ AsOfDate", 8장은 "ETA < AsOfDate". 8장(표)을 따랐다(ETA = AsOfDate면 Q10 없음). 골든에는 해당 사례가 없다.
3. [해석] **Q03 결번, 정보 ID 없는 이벤트**: 음수 OnHand, 타 센터 행 제외, 주창고 행 없음은 "정보/경고로 남긴다"만 있고 ID가 없다. DQ_Issues에 내지 않았다(골든 DQ 집합이 어긋나기 때문).
4. [해석] **자재 마스터가 없다**: "없는 PartID 참조"(7장 결정 5)는 Demand를 뺀 모든 입력 표(격리 행 포함)에 한 번도 나오지 않은 자재다. 대응안의 PartID는 자기 표만으로는 존재를 보증하지 못하게 대응안 표를 뺀 합집합으로 검사한다(대응안 표를 넣으면 검사가 항상 통과하는 빈 검사가 된다).
5. [해석] **Q04 적용 상태**: Selected·Shipped Transfer만 검사한다(Proposed는 안 보고, Received 이관 자체도 검사하지 않는다 — 7장 결정 8. 단 다른 이관의 가능량 합에는 Received도 들어간다). 출발 센터·자재가 같은 다른 활성 Transfer 수량을 "자기 제외 합"으로 뺀다. 출발 센터 행이 없으면 가능량 0. 출발 센터 재고도 미래 스냅샷(> AsOfDate)은 쓰지 않는다.
6. [해석] **Reschedule**: `CoversShortfall`=Y 고정, `MarginDays`는 빈 값, 지연일은 RevisedInstallDate − 이벤트 InstallDate.
7. [해석] **Badge**: 여러 개면 `; `로 잇는다(계약서 7장. `미충족 N`의 N은 부족분 − 안 수량, `비교 불가`, `지연` 또는 `여유 부족` 순). ETA가 공란이면 `비교 불가`와 TotalCost 빈 값.
8. [해석] **OptionCompare·Breakeven 범위**: 대응안 중 Rejected·Cancelled를 뺀 전부가 OptionCompare. Breakeven은 같은 (이벤트, 자재)에서 CoversShortfall=Y이고 총비용을 낼 수 있는 안끼리 모든 쌍. (OptionLow, OptionHigh)=(AddCost 낮은 쪽, 높은 쪽), 동률이면 OptionID 순. 교차가 있으면 Note 빈 값, PerDay는 소수 둘째 자리.
9. [해석] **KPI 행**: KpiFillCurrent는 ALL과 수요 줄이 있는 자재마다 자재 ID 그대로(계약서 7장). KpiInventoryAccuracy는 ALL과 주창고 최신 실사가 있는 자재마다 자재 ID 그대로(1.0000 또는 0.0000). 정확도는 주창고 기준, Q02는 8장 문구대로 모든 센터의 최신 실사 기준. 분모 0이면 Value 빈 값.
10. [해석] **Q08 격리 범위**: 오류 행은 통째로 계산에서 뺀다. 예: Open 로트인데 ReceivedQty가 있고 ReceivedDate가 공란이면 로트 전체가 빠진다. "허용되지 않는 상태 전이"는 현재 상태만 보는 입력으로는 알 수 없어 구현하지 않았다(Reschedule의 Shipped·Received만 오류).
11. [해석] **DataIncomplete**: Q08 행이 가리키는 자재 또는 이벤트가 같은 줄은 Y. Q04로 무시된 대응안은 DataIncomplete를 바꾸지 않는다(계약서 6.4, #8 이후 수정). 격리된 Demand 줄 자체는 LineStatus에 나오지 않는다. "정상으로 확정하지 않는다"는 줄 상태를 바꾸지 않고 플래그로만 보였다.
12. [해석] **줄이 없는 이벤트**: EventStatus의 상태는 `자료 없음`(정상이 아니다. C4, 이슈 #12에서 빈 값에서 바꿈: 프로젝트 규칙 "범위에 데이터가 없으면 자료 없음", 쿼리와 통일, 계약서 6.4에 명시). 비필수 줄만 있으면 Readiness는 빈 값, 상태는 줄 상태의 최악.
13. [해석] **I01·Q05·Q06·Q07 범위**: I01은 Received 대응안만(Inbound는 이벤트와 연결이 없다). Q05(초과)는 2단계에 쓰인 안만. Q06은 Transfer+Expedite를 한 계열, Reschedule을 다른 계열로 보고 관련 안마다 한 행(RowKey=OptionID). Q07은 가산 대상(Inbound ReceivedQty>0, Received 대응안, Passed 반납)에만, 일자 ≤ SnapshotDate도 포함.
14. [해석] **Inbound.ReceivedQty**는 Status와 관계없이 더한다. 2단계 후보는 Q04 위반을 뺀 뒤 OptionID 첫 건.
15. [해석] **ResidualSupply 행**: Stock은 주창고 최신 재고가 있거나 수요 줄이 있는 자재, Option은 활성 Transfer/Expedite(Selected·Shipped, 이벤트가 활성)이며 Q04로 제외된 안은 행을 만들지 않고(계약서 7장, #8 이후 수정), Reschedule 제외, Inbound는 주창고 Open 로트.
16. [해석] **ValueMap**: 해당 (표, 열)에 매핑이 하나라도 있으면 매핑에 없는 비어 있지 않은 값은 unmapped로 Q08. 표준값 그대로인 입력은 매핑이 있는 열에서는 오류가 되므로 표준 스키마 입력(ValueMap 빈 표)에서만 항등으로 쓴다.
17. [해석] **I02 범위(결정 7)**: 5장 모든 입력 표의 선택 열이 대상이다. Settings.Note도 포함한다(ColumnMap·ValueMap 파일 자체가 없는 경우는 열 부재가 아니라 매핑 없음). 필수 열이 없으면 기존대로 종료 코드 2.
18. [해석] **Transfer 출발 센터 Q08(결정 1)**: 상태와 관계없이 Transfer 행 전체(Proposed 포함)를 격리한다. 출발 센터 비교는 Trim·대문자 정규화 후다. Expedite는 출발 센터가 의미 없어 대상이 아니다.
19. [해석] **미래 스냅샷 Q07(결정 2)**: RowKey는 Inventory 복합 키(`PartID|CenterID|SnapshotDate`). 제외된 행은 Q08이 아니며 자재 존재 판단(결정 5)에는 쓰인다.
20. [해석] **입고 격리(결정 3)**: Received의 `ReceivedQty` 공란과 0을 모두 격리한다(기존에는 공란을 0으로 보고 통과). 센터가 주창고가 아닌 행도 행 단위 격리 규칙은 똑같이 적용한다.
21. [해석] **6.7 SpareOtherCenters 차감 이관 범위**: `T_c`는 출발 센터·자재가 같은 Transfer(Selected·Shipped·Received, 격리 제외)면 **이벤트 상태(Done·Cancelled 포함)와 관계없이** 뺀다. 6.7 3항이 이벤트 조건을 두지 않았고 Q04의 "이관 가능량" 차감과 같은 목록을 쓰기 때문이다. 대상 센터는 미래 스냅샷(결정 2)을 뺀 최신 스냅샷이 남은 주창고 외 센터다(미래 스냅샷만 있는 센터는 기여 0). OnHand 음수는 0으로 바꾼 뒤 `max(0, OnHand − Reserve − T)`.
22. [해석] **6.7 LowestCost 묶음과 후보**: "유효 수요 줄"은 LineStatus에 나오는 줄(활성 이벤트, 비격리)이다. 후보 제외 조건 "DQ_Issues에 그 OptionID의 Q04·Q08 행"은 `TableName=ResponseOptions`인 행만 본다(다른 표의 같은 키 문자열과 섞이지 않게). Q08 안은 이미 OptionCompare 행이 없다. 활성 Reschedule이 있는 줄에서도 이관·긴급 후보는 그대로 비교한다(6.7이 예외를 두지 않음).
23. [해석] **6.7 NextAction 4번 "진행 중 안"**: 2단계 배정 후보(`chosen`: 활성 이벤트, Selected·Shipped, Q04 아님, Q06이면 OptionID 첫 건)와 활성 Reschedule(Selected, 활성 이벤트, 둘 이상이면 첫 건) 가운데 OptionID 오름차순 첫 건. Received 이관·긴급은 재고 풀로 들어가므로 진행 중이 아니다. 부족분이 0이라 실제 배정 수량이 0이어도 후보이면 진행 중으로 본다(그런 줄은 대부분 1번 "정상"에서 먼저 끝난다).
24. [해석] **6.7 ShipBy**: Transfer/Expedite만, 주어진 ETA·파생 ETA와 무관하게 `TransitDays`·`CustomsDays` 두 값만 본다. 수요 줄이 없는(비활성 이벤트 포함) 안은 빈 값.
25. [해석] **ShortQty ≥ 0 불변식**: `ShortQty = Qty − OnTimeQty`이고 불변식2(`OnTimeQty ≤ Qty`)가 이미 같은 조건을 검사하므로 별도 불변식을 더하지 않았다.
