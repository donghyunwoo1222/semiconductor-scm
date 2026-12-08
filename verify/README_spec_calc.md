# spec_calc 독립 검증기

계약서(`docs/P0_설계계약서.md`)만 보고 만든 명세 계산기다. 표준 라이브러리만 쓴다. 이 작업 중 `pq/`, `.xlsx`, `.pq`, 쿼리 코드, 다른 작업 사본은 열지 않았다.

## 실행

```
python -I verify/spec_calc.py <입력폴더> <출력폴더>        # 종료 코드 0 정상 / 1 불변식 위반 / 2 입력 오류
python -I verify/test_spec_calc.py                          # 시험 71개 (python -m unittest verify/test_spec_calc.py 도 됨)
```

주의: `python -I -m unittest verify/test_spec_calc.py`는 `-I`가 현재 폴더를 import 경로에서 빼서 `No module named 'verify'`로 실패한다. 시험 파일을 직접 실행하면 된다.

## 계약서 해석 (모호해서 고른 것, `docs/spec_ambiguities.md` 대신 여기에 둔다)

범례: [불일치] 계약서 문구끼리 또는 9.2와 충돌 / [해석] 계약서가 정하지 않아 고른 것.

1. [불일치] **S3 DQ**: 9.2는 `Q02, I01`만 적었으나 6장·8장 규칙대로면 `Q09(RET-001)`이 더 나온다. S3의 AsOfDate 12-12가 RET-001 DueDate 12-10보다 늦고 검사 대기이기 때문이다. 검증기는 규칙을 따른다. 계약서 9.2 S3에 Q09를 추가하거나, Q09 조건을 고쳐야 한다.
2. [불일치] **Q10 경계**: 6.3은 "ETA ≤ AsOfDate", 8장은 "ETA < AsOfDate". 8장(표)을 따랐다(ETA = AsOfDate면 Q10 없음). 골든에는 해당 사례가 없다.
3. [해석] **Q03 결번, 정보 ID 없는 이벤트**: 음수 OnHand, 타 센터 행 제외, 주창고 행 없음은 "정보/경고로 남긴다"만 있고 ID가 없다. DQ_Issues에 내지 않았다(골든 DQ 집합이 어긋나기 때문).
4. [해석] **자재 마스터가 없다**: "없는 PartID 참조"는 Inventory·Inbound·Returns·CycleCount에 한 번도 나오지 않은 자재로 정의했다(Demand·대응안은 검사 대상).
5. [해석] **Q04 적용 상태**: Selected·Shipped·Received Transfer만 검사한다(Proposed는 안 본다). 출발 센터·자재가 같은 다른 활성 Transfer 수량을 "자기 제외 합"으로 뺀다. 출발 센터 행이 없으면 가능량 0.
6. [해석] **Reschedule**: `CoversShortfall`=Y 고정, `MarginDays`는 빈 값, 지연일은 RevisedInstallDate − 이벤트 InstallDate.
7. [해석] **Badge**: 여러 개면 `; `로 잇는다(계약서 7장. `미충족 N`의 N은 부족분 − 안 수량, `비교 불가`, `지연` 또는 `여유 부족` 순). ETA가 공란이면 `비교 불가`와 TotalCost 빈 값.
8. [해석] **OptionCompare·Breakeven 범위**: 대응안 중 Rejected·Cancelled를 뺀 전부가 OptionCompare. Breakeven은 같은 (이벤트, 자재)에서 CoversShortfall=Y이고 총비용을 낼 수 있는 안끼리 모든 쌍. (OptionLow, OptionHigh)=(AddCost 낮은 쪽, 높은 쪽), 동률이면 OptionID 순. 교차가 있으면 Note 빈 값, PerDay는 소수 둘째 자리.
9. [해석] **KPI 행**: KpiFillCurrent는 ALL과 수요 줄이 있는 자재마다 자재 ID 그대로(계약서 7장). KpiInventoryAccuracy는 ALL과 주창고 최신 실사가 있는 자재마다 자재 ID 그대로(1.0000 또는 0.0000). 정확도는 주창고 기준, Q02는 8장 문구대로 모든 센터의 최신 실사 기준. 분모 0이면 Value 빈 값.
10. [해석] **Q08 격리 범위**: 오류 행은 통째로 계산에서 뺀다. 예: Open 로트인데 ReceivedQty가 있고 ReceivedDate가 공란이면 로트 전체가 빠진다. "허용되지 않는 상태 전이"는 현재 상태만 보는 입력으로는 알 수 없어 구현하지 않았다(Reschedule의 Shipped·Received만 오류).
11. [해석] **DataIncomplete**: Q08 행이 가리키는 자재 또는 이벤트가 같은 줄은 Y. Q04로 무시된 대응안은 DataIncomplete를 바꾸지 않는다(계약서 6.4, #8 이후 수정). 격리된 Demand 줄 자체는 LineStatus에 나오지 않는다. "정상으로 확정하지 않는다"는 줄 상태를 바꾸지 않고 플래그로만 보였다.
12. [해석] **줄이 없는 이벤트**: EventStatus의 상태도 빈 값(정상이 아니다). 비필수 줄만 있으면 Readiness는 빈 값, 상태는 줄 상태의 최악.
13. [해석] **I01·Q05·Q06·Q07 범위**: I01은 Received 대응안만(Inbound는 이벤트와 연결이 없다). Q05(초과)는 2단계에 쓰인 안만. Q06은 Transfer+Expedite를 한 계열, Reschedule을 다른 계열로 보고 관련 안마다 한 행(RowKey=OptionID). Q07은 가산 대상(Inbound ReceivedQty>0, Received 대응안, Passed 반납)에만, 일자 ≤ SnapshotDate도 포함.
14. [해석] **Inbound.ReceivedQty**는 Status와 관계없이 더한다. 2단계 후보는 Q04 위반을 뺀 뒤 OptionID 첫 건.
15. [해석] **ResidualSupply 행**: Stock은 주창고 최신 재고가 있거나 수요 줄이 있는 자재, Option은 활성 Transfer/Expedite(Selected·Shipped, 이벤트가 활성)이며 Q04로 제외된 안은 행을 만들지 않고(계약서 7장, #8 이후 수정), Reschedule 제외, Inbound는 주창고 Open 로트.
16. [해석] **ValueMap**: 해당 (표, 열)에 매핑이 하나라도 있으면 매핑에 없는 비어 있지 않은 값은 unmapped로 Q08. 표준값 그대로인 입력은 매핑이 있는 열에서는 오류가 되므로 표준 스키마 입력(ValueMap 빈 표)에서만 항등으로 쓴다.
