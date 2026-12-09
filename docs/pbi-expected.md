# Power BI 측정값 기대값 (이슈 #15)

**이 표는 파이썬 계산이다. Power BI에서 실행한 결과가 아니다.** 골든 상태 S0·S1·S2·S3·S7a·S7b의 입력 폴더를 `verify/spec_calc.py`로 계산한 결과 표 CSV에서 측정값 정의(`pbi/` TMDL)와 같은 규칙으로 구했다(생성: `verify/pbi_expected.py`). Power BI에서 `.pbip`를 열어 새로 고침한 뒤 아래 값과 눈으로 대조한다(사용자 확인 항목 E2, `docs/powerbi-checklist.md`).

읽는 법: 비율은 소수 4자리(화면은 % 소수 둘째 자리, 예 0.7742 = 77.42%), 정수는 정확 일치, 빈 값은 `빈 값`. 결과 표 CSV는 `Excel 결과 표`와 같아야 하는 값이며, 불일치하면 Excel 쪽인지 모델 쪽인지 가려 기록한다.

## S0

| 측정값 | 슬라이서 | 기대값 |
|---|---|---|
| FillCurrent | 선택 없음 | 0.7742 |
| FillOnTime | 선택 없음 | 0.7742 |
| KpiFillCurrent | 선택 없음 | 0.7742 |
| KpiInventoryAccuracy | 선택 없음 | 0.6667 |
| ResidualQty | 선택 없음 | 15 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-A | 1.0000 / 1.0000 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-B | 0.5000 / 0.5000 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-C | 0.6667 / 0.6667 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-D | 1.0000 / 1.0000 |
| FillCurrent (교차 점검) / KpiFillCurrent | PartID=PART-001 | 0.7500 / 0.7500 |
| KpiInventoryAccuracy | PartID=PART-001 | 1.0000 |
| FillCurrent (교차 점검) / KpiFillCurrent | PartID=PART-002 | 0.6667 / 0.6667 |
| KpiInventoryAccuracy | PartID=PART-002 | 0.0000 |
| FillCurrent (교차 점검) / KpiFillCurrent | PartID=PART-003 | 1.0000 / 1.0000 |
| KpiInventoryAccuracy | PartID=PART-003 | 1.0000 |
| ResidualSupply 표 행별 ResidualQty | 표 | Inbound/IB-001=0; Stock/PART-001=0; Stock/PART-002=0; Stock/PART-003=15 |
| 카드 DQ 오류 / 경고 / 격리(Q08) 건수 | 선택 없음 | 0 / 1 / 0 |
| DQ_Issues 행 | 표 | Q02(CC-2) |

줄 상태(표 값, Excel 그대로): D-01 EV-A PART-001 Fill 1.0000/1.0000 정상; D-02 EV-B PART-001 Fill 0.5000/0.5000 위험; D-03 EV-C PART-002 Fill 0.6667/0.6667 위험; D-04 EV-D PART-003 Fill 1.0000/1.0000 정상

OptionCompare TotalCost(만원, 가상 가정) / DelayDays / MarginDays / Badge: OPT-E 120.00 / 0 / 0 / 여유 부족; OPT-R 140.00 / 3 / 빈 값 / -; OPT-T 35.00 / 0 / 1 / -

Breakeven PerDay(만원/일) · Note: OPT-R vs OPT-E → 13.33; OPT-T vs OPT-E → 빈 값 · 교차 없음, 우세안 = OPT-T; OPT-T vs OPT-R → 빈 값 · 교차 없음, 우세안 = OPT-T

## S1

| 측정값 | 슬라이서 | 기대값 |
|---|---|---|
| FillCurrent | 선택 없음 | 0.7742 |
| FillOnTime | 선택 없음 | 0.9355 |
| KpiFillCurrent | 선택 없음 | 0.7742 |
| KpiInventoryAccuracy | 선택 없음 | 0.6667 |
| ResidualQty | 선택 없음 | 20 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-A | 1.0000 / 1.0000 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-B | 0.5000 / 1.0000 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-C | 0.6667 / 0.6667 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-D | 1.0000 / 1.0000 |
| FillCurrent (교차 점검) / KpiFillCurrent | PartID=PART-001 | 0.7500 / 0.7500 |
| KpiInventoryAccuracy | PartID=PART-001 | 1.0000 |
| FillCurrent (교차 점검) / KpiFillCurrent | PartID=PART-002 | 0.6667 / 0.6667 |
| KpiInventoryAccuracy | PartID=PART-002 | 0.0000 |
| FillCurrent (교차 점검) / KpiFillCurrent | PartID=PART-003 | 1.0000 / 1.0000 |
| KpiInventoryAccuracy | PartID=PART-003 | 1.0000 |
| ResidualSupply 표 행별 ResidualQty | 표 | Inbound/IB-001=5; Option/OPT-T=0; Stock/PART-001=0; Stock/PART-002=0; Stock/PART-003=15 |
| 카드 DQ 오류 / 경고 / 격리(Q08) 건수 | 선택 없음 | 0 / 1 / 0 |
| DQ_Issues 행 | 표 | Q02(CC-2) |

줄 상태(표 값, Excel 그대로): D-01 EV-A PART-001 Fill 1.0000/1.0000 정상; D-02 EV-B PART-001 Fill 0.5000/1.0000 정상; D-03 EV-C PART-002 Fill 0.6667/0.6667 위험; D-04 EV-D PART-003 Fill 1.0000/1.0000 정상

OptionCompare TotalCost(만원, 가상 가정) / DelayDays / MarginDays / Badge: OPT-E 120.00 / 0 / 0 / 여유 부족; OPT-R 140.00 / 3 / 빈 값 / -; OPT-T 35.00 / 0 / 1 / -

Breakeven PerDay(만원/일) · Note: OPT-R vs OPT-E → 13.33; OPT-T vs OPT-E → 빈 값 · 교차 없음, 우세안 = OPT-T; OPT-T vs OPT-R → 빈 값 · 교차 없음, 우세안 = OPT-T

## S2

| 측정값 | 슬라이서 | 기대값 |
|---|---|---|
| FillCurrent | 선택 없음 | 0.7742 |
| FillOnTime | 선택 없음 | 0.7742 |
| KpiFillCurrent | 선택 없음 | 0.7742 |
| KpiInventoryAccuracy | 선택 없음 | 0.6667 |
| ResidualQty | 선택 없음 | 20 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-A | 1.0000 / 1.0000 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-B | 0.5000 / 0.5000 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-C | 0.6667 / 0.6667 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-D | 1.0000 / 1.0000 |
| FillCurrent (교차 점검) / KpiFillCurrent | PartID=PART-001 | 0.7500 / 0.7500 |
| KpiInventoryAccuracy | PartID=PART-001 | 1.0000 |
| FillCurrent (교차 점검) / KpiFillCurrent | PartID=PART-002 | 0.6667 / 0.6667 |
| KpiInventoryAccuracy | PartID=PART-002 | 0.0000 |
| FillCurrent (교차 점검) / KpiFillCurrent | PartID=PART-003 | 1.0000 / 1.0000 |
| KpiInventoryAccuracy | PartID=PART-003 | 1.0000 |
| ResidualSupply 표 행별 ResidualQty | 표 | Inbound/IB-001=5; Option/OPT-T=0; Stock/PART-001=0; Stock/PART-002=0; Stock/PART-003=15 |
| 카드 DQ 오류 / 경고 / 격리(Q08) 건수 | 선택 없음 | 0 / 1 / 0 |
| DQ_Issues 행 | 표 | Q02(CC-2) |

줄 상태(표 값, Excel 그대로): D-01 EV-A PART-001 Fill 1.0000/1.0000 정상; D-02 EV-B PART-001 Fill 0.5000/0.5000 위험; D-03 EV-C PART-002 Fill 0.6667/0.6667 위험; D-04 EV-D PART-003 Fill 1.0000/1.0000 정상

OptionCompare TotalCost(만원, 가상 가정) / DelayDays / MarginDays / Badge: OPT-E 120.00 / 0 / 0 / 여유 부족; OPT-R 140.00 / 3 / 빈 값 / -; OPT-T 55.00 / 1 / -1 / 지연

Breakeven PerDay(만원/일) · Note: OPT-R vs OPT-E → 13.33; OPT-T vs OPT-E → 85.00; OPT-T vs OPT-R → 빈 값 · 교차 없음, 우세안 = OPT-T

## S3

| 측정값 | 슬라이서 | 기대값 |
|---|---|---|
| FillCurrent | 선택 없음 | 0.9355 |
| FillOnTime | 선택 없음 | 0.9355 |
| KpiFillCurrent | 선택 없음 | 0.9355 |
| KpiInventoryAccuracy | 선택 없음 | 0.6667 |
| ResidualQty | 선택 없음 | 20 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-A | 1.0000 / 1.0000 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-B | 1.0000 / 1.0000 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-C | 0.6667 / 0.6667 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-D | 1.0000 / 1.0000 |
| FillCurrent (교차 점검) / KpiFillCurrent | PartID=PART-001 | 1.0000 / 1.0000 |
| KpiInventoryAccuracy | PartID=PART-001 | 1.0000 |
| FillCurrent (교차 점검) / KpiFillCurrent | PartID=PART-002 | 0.6667 / 0.6667 |
| KpiInventoryAccuracy | PartID=PART-002 | 0.0000 |
| FillCurrent (교차 점검) / KpiFillCurrent | PartID=PART-003 | 1.0000 / 1.0000 |
| KpiInventoryAccuracy | PartID=PART-003 | 1.0000 |
| ResidualSupply 표 행별 ResidualQty | 표 | Inbound/IB-001=5; Stock/PART-001=0; Stock/PART-002=0; Stock/PART-003=15 |
| 카드 DQ 오류 / 경고 / 격리(Q08) 건수 | 선택 없음 | 0 / 2 / 0 |
| DQ_Issues 행 | 표 | I01(OPT-T), Q02(CC-2), Q09(RET-001) |

줄 상태(표 값, Excel 그대로): D-01 EV-A PART-001 Fill 1.0000/1.0000 정상; D-02 EV-B PART-001 Fill 1.0000/1.0000 정상; D-03 EV-C PART-002 Fill 0.6667/0.6667 위험; D-04 EV-D PART-003 Fill 1.0000/1.0000 정상

OptionCompare TotalCost(만원, 가상 가정) / DelayDays / MarginDays / Badge: OPT-E 120.00 / 0 / 0 / 여유 부족; OPT-R 140.00 / 3 / 빈 값 / -; OPT-T 55.00 / 1 / -1 / 지연

Breakeven PerDay(만원/일) · Note: OPT-R vs OPT-E → 13.33; OPT-T vs OPT-E → 85.00; OPT-T vs OPT-R → 빈 값 · 교차 없음, 우세안 = OPT-T

## S7a

| 측정값 | 슬라이서 | 기대값 |
|---|---|---|
| FillCurrent | 선택 없음 | 0.7742 |
| FillOnTime | 선택 없음 | 0.7742 |
| KpiFillCurrent | 선택 없음 | 0.7742 |
| KpiInventoryAccuracy | 선택 없음 | 0.6667 |
| ResidualQty | 선택 없음 | 15 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-A | 1.0000 / 1.0000 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-B | 0.5000 / 0.5000 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-C | 0.6667 / 0.6667 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-D | 1.0000 / 1.0000 |
| FillCurrent (교차 점검) / KpiFillCurrent | PartID=PART-001 | 0.7500 / 0.7500 |
| KpiInventoryAccuracy | PartID=PART-001 | 1.0000 |
| FillCurrent (교차 점검) / KpiFillCurrent | PartID=PART-002 | 0.6667 / 0.6667 |
| KpiInventoryAccuracy | PartID=PART-002 | 0.0000 |
| FillCurrent (교차 점검) / KpiFillCurrent | PartID=PART-003 | 1.0000 / 1.0000 |
| KpiInventoryAccuracy | PartID=PART-003 | 1.0000 |
| ResidualSupply 표 행별 ResidualQty | 표 | Inbound/IB-001=0; Stock/PART-001=0; Stock/PART-002=0; Stock/PART-003=15 |
| 카드 DQ 오류 / 경고 / 격리(Q08) 건수 | 선택 없음 | 0 / 1 / 0 |
| DQ_Issues 행 | 표 | Q02(CC-2) |

줄 상태(표 값, Excel 그대로): D-01 EV-A PART-001 Fill 1.0000/1.0000 정상; D-02 EV-B PART-001 Fill 0.5000/0.5000 위험; D-03 EV-C PART-002 Fill 0.6667/0.6667 위험; D-04 EV-D PART-003 Fill 1.0000/1.0000 정상

OptionCompare TotalCost(만원, 가상 가정) / DelayDays / MarginDays / Badge: OPT-E 120.00 / 0 / 0 / 여유 부족; OPT-R 140.00 / 3 / 빈 값 / -; OPT-T 35.00 / 0 / 1 / -

Breakeven PerDay(만원/일) · Note: OPT-R vs OPT-E → 13.33; OPT-T vs OPT-E → 빈 값 · 교차 없음, 우세안 = OPT-T; OPT-T vs OPT-R → 빈 값 · 교차 없음, 우세안 = OPT-T

## S7b

| 측정값 | 슬라이서 | 기대값 |
|---|---|---|
| FillCurrent | 선택 없음 | 0.8387 |
| FillOnTime | 선택 없음 | 0.8387 |
| KpiFillCurrent | 선택 없음 | 0.8387 |
| KpiInventoryAccuracy | 선택 없음 | 0.6667 |
| ResidualQty | 선택 없음 | 15 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-A | 1.0000 / 1.0000 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-B | 0.5000 / 0.5000 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-C | 1.0000 / 1.0000 |
| ReadinessCurrent / ReadinessOnTime | EventID=EV-D | 1.0000 / 1.0000 |
| FillCurrent (교차 점검) / KpiFillCurrent | PartID=PART-001 | 0.7500 / 0.7500 |
| KpiInventoryAccuracy | PartID=PART-001 | 1.0000 |
| FillCurrent (교차 점검) / KpiFillCurrent | PartID=PART-002 | 1.0000 / 1.0000 |
| KpiInventoryAccuracy | PartID=PART-002 | 0.0000 |
| FillCurrent (교차 점검) / KpiFillCurrent | PartID=PART-003 | 1.0000 / 1.0000 |
| KpiInventoryAccuracy | PartID=PART-003 | 1.0000 |
| ResidualSupply 표 행별 ResidualQty | 표 | Inbound/IB-001=0; Stock/PART-001=0; Stock/PART-002=0; Stock/PART-003=15 |
| 카드 DQ 오류 / 경고 / 격리(Q08) 건수 | 선택 없음 | 0 / 1 / 0 |
| DQ_Issues 행 | 표 | Q02(CC-2) |

줄 상태(표 값, Excel 그대로): D-01 EV-A PART-001 Fill 1.0000/1.0000 정상; D-02 EV-B PART-001 Fill 0.5000/0.5000 위험; D-03 EV-C PART-002 Fill 1.0000/1.0000 정상; D-04 EV-D PART-003 Fill 1.0000/1.0000 정상

OptionCompare TotalCost(만원, 가상 가정) / DelayDays / MarginDays / Badge: OPT-E 120.00 / 0 / 0 / 여유 부족; OPT-R 140.00 / 3 / 빈 값 / -; OPT-T 35.00 / 0 / 1 / -

Breakeven PerDay(만원/일) · Note: OPT-R vs OPT-E → 13.33; OPT-T vs OPT-E → 빈 값 · 교차 없음, 우세안 = OPT-T; OPT-T vs OPT-R → 빈 값 · 교차 없음, 우세안 = OPT-T

## 주의

- `ReadinessCurrent`·`ReadinessOnTime`을 이벤트 선택 없이 보면 모든 이벤트의 최솟값이라 이벤트 준비율과 의미가 다르다. 위 표는 이벤트 하나씩 선택했을 때의 값이다.
- `FillCurrent`(줄 합)와 `KpiFillCurrent`(Kpi 표 ALL 행)는 같은 정의라 선택 없음에서 같아야 한다(교차 점검).
- 이 문서의 값은 가정값이 아니라 결과 표 기반 계산값이다. 단 비용·지연 일수는 `DelayCostPerDay=20`(가상 가정)에 의존한다.
