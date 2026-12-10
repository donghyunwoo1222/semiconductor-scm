# 데이터 사전 (이슈 #16)

가상 데이터다. 기준은 `docs/P0_설계계약서.md` 3장(용어집), 4장(Settings), 5장(입력 표), 7장(결과 표), 8장(데이터 품질 규칙)이다. 이 문서는 계약서를 옮겨 쓴 것이며 열·키·허용 값을 새로 만들지 않았다. 다르면 계약서가 이긴다.

읽는 법
- 타입은 통합문서 적재 형식(`verify/load_csv.ps1`의 `Schema`)을 따른다: 텍스트 / 정수 / 날짜(`yyyy-mm-dd`). 결과 표의 비율은 소수(예 0.6667)이며 화면에서 %(둘째 자리)로 보인다.
- 필수 = 계약서 5장에서 `*`가 붙은 열. 필수 열이 원천에 없으면 전체 실패(중단), 선택 열이 통째로 없으면 `null`로 채우고 정보 `I02`를 남긴다(계약서 1장, 7장 검증 1차 결정 7).
- 공통(계약서 5장): 수량은 정수, 날짜는 `yyyy-mm-dd`, 열 이름은 영문 PascalCase. 모든 ID·상태·센터 열은 `Trim` 후 대문자로 정규화한다. PK가 중복된 행은 전부 `Q08`로 격리한다.
- 통합문서의 입력 표 시트 이름은 `in_<표 이름>`이고 표(ListObject) 이름은 `<표 이름>`이다(예: 시트 `in_Settings`, 표 `Settings`).

## 1. 입력 표 10개 (계약서 5장)

### Events (PK: EventID) — 설치 이벤트
| 표 | 열 | 타입 | PK | 필수 | 허용 값 | 설명 |
|---|---|---|---|---|---|---|
| Events | EventID | 텍스트 | PK | Y | | 이벤트 ID |
| Events | EventName | 텍스트 | | | | 이벤트 이름 |
| Events | InstallDate | 날짜 | | Y | | 설치일 |
| Events | Status | 텍스트 | | Y | Planned, Confirmed, Done, Cancelled | 이벤트 상태. Planned·Confirmed만 계산 대상(6.1) |
| Events | Priority | 정수 | | Y | 숫자(null이면 최후순) | 우선순위. `PriorityOrder`가 Asc면 1이 최고 |

### Demand (PK: DemandID) — 이벤트별 자재 소요 줄
| 표 | 열 | 타입 | PK | 필수 | 허용 값 | 설명 |
|---|---|---|---|---|---|---|
| Demand | DemandID | 텍스트 | PK | Y | | 수요 줄 ID |
| Demand | EventID | 텍스트 | | Y | Events에 있는 값 | 대상 이벤트(없으면 `Q08`) |
| Demand | PartID | 텍스트 | | Y | 다른 입력 표에 있는 자재 | 자재 ID |
| Demand | Qty | 정수 | | Y | > 0 | 필요 수량 |
| Demand | NeedDate | 날짜 | | Y | | 필요일 |
| Demand | IsRequired | 텍스트 | | Y | Y, N | 필수 줄 여부 |

같은 (EventID, PartID)가 2줄 이상이면 전부 `Q08`로 격리한다(합산하지 않는다, 5장 4).

### Inventory (PK: PartID, CenterID, SnapshotDate) — 센터별 재고 스냅샷
| 표 | 열 | 타입 | PK | 필수 | 허용 값 | 설명 |
|---|---|---|---|---|---|---|
| Inventory | PartID | 텍스트 | PK | Y | | 자재 ID |
| Inventory | CenterID | 텍스트 | PK | Y | | 센터 ID |
| Inventory | OnHandQty | 정수 | | Y | 음수면 `max(0, x)`로 쓰고 경고 | 스냅샷 시점 재고 |
| Inventory | ReserveQty | 정수 | | | | 예비 수량. 이관 출발 센터 계산(Q04)에만 쓴다 |
| Inventory | SnapshotDate | 날짜 | PK | Y | | 스냅샷일. (자재, 센터)별 최신 한 행만 쓴다 |

### Inbound (PK: InboundID) — 입고예정·입고
| 표 | 열 | 타입 | PK | 필수 | 허용 값 | 설명 |
|---|---|---|---|---|---|---|
| Inbound | InboundID | 텍스트 | PK | Y | | 입고 로트 ID |
| Inbound | PartID | 텍스트 | | Y | | 자재 ID |
| Inbound | CenterID | 텍스트 | | Y | | 도착 센터(주창고만 계산에 쓴다) |
| Inbound | OpenQty | 정수 | | Y | | 미입고 수량 |
| Inbound | ReceivedQty | 정수 | | | | 입고된 수량 |
| Inbound | ETA | 날짜 | | | 공란이면 파생 규칙(5장 6) | 도착 예정일 |
| Inbound | EtaStatus | 텍스트 | | | 확정, 미확정, 지연이력 | ETA 확정도 |
| Inbound | Status | 텍스트 | | Y | Open, Received | 입고 상태 |
| Inbound | ReceivedDate | 날짜 | | | | 입고일 |
| Inbound | TransportMode | 텍스트 | | | | 운송 모드(라벨) |
| Inbound | Incoterm | 텍스트 | | | | 인도 조건(라벨) |
| Inbound | TransitDays | 정수 | | | | 운송일 |
| Inbound | CustomsDays | 정수 | | | | 통관일 |
| Inbound | ShipDate | 날짜 | | | | 출고일 |

### Returns (PK: ReturnID) — 반납
| 표 | 열 | 타입 | PK | 필수 | 허용 값 | 설명 |
|---|---|---|---|---|---|---|
| Returns | ReturnID | 텍스트 | PK | Y | | 반납 ID |
| Returns | PartID | 텍스트 | | Y | | 자재 ID |
| Returns | CenterID | 텍스트 | | Y | | 센터 ID |
| Returns | Qty | 정수 | | Y | > 0 | 반납 수량 |
| Returns | DueDate | 날짜 | | | | 검사 기한 |
| Returns | InspectionStatus | 텍스트 | | Y | Pending, Passed, Failed | 검사 상태. Passed만 가용 재고에 더한다 |
| Returns | PassedDate | 날짜 | | | | 검사 통과일 |

### CycleCount (PK: CountID) — 재고 실사
| 표 | 열 | 타입 | PK | 필수 | 허용 값 | 설명 |
|---|---|---|---|---|---|---|
| CycleCount | CountID | 텍스트 | PK | Y | | 실사 ID |
| CycleCount | PartID | 텍스트 | | Y | | 자재 ID |
| CycleCount | CenterID | 텍스트 | | Y | | 센터 ID |
| CycleCount | CountDate | 날짜 | | Y | | 실사일 |
| CycleCount | BookQty | 정수 | | Y | | 장부 수량 |
| CycleCount | CountQty | 정수 | | Y | | 실사 수량 |

가용 수량에는 영향을 주지 않는다(6.2). 재고 정확도(`KpiInventoryAccuracy`)와 `Q02`에만 쓴다.

### ResponseOptions (PK: OptionID) — 대응안
| 표 | 열 | 타입 | PK | 필수 | 허용 값 | 설명 |
|---|---|---|---|---|---|---|
| ResponseOptions | OptionID | 텍스트 | PK | Y | | 대응안 ID |
| ResponseOptions | EventID | 텍스트 | | Y | Events에 있는 값 | 대상 이벤트 |
| ResponseOptions | PartID | 텍스트 | | Y | | 대상 자재 |
| ResponseOptions | OptionType | 텍스트 | | Y | Transfer, Expedite, Reschedule | 대응 유형(이관, 긴급 조달, 일정 조정) |
| ResponseOptions | SourceCenterID | 텍스트 | | | Transfer는 주창고가 아니어야 함 | 이관 출발 센터 |
| ResponseOptions | Qty | 정수 | | Y | > 0 (Reschedule은 0) | 수량 |
| ResponseOptions | ETA | 날짜 | | | | 도착 예정일 |
| ResponseOptions | EtaStatus | 텍스트 | | | 확정, 미확정, 지연이력 | ETA 확정도 |
| ResponseOptions | ShipDate | 날짜 | | | | 출고일 |
| ResponseOptions | TransportMode | 텍스트 | | | | 운송 모드(라벨) |
| ResponseOptions | Incoterm | 텍스트 | | | | 인도 조건(라벨) |
| ResponseOptions | TransitDays | 정수 | | | | 운송일 |
| ResponseOptions | CustomsDays | 정수 | | | | 통관일 |
| ResponseOptions | AddCost | 정수 | | Y | 단위는 `CostUnit`(만원, 가상 가정) | 추가 비용 |
| ResponseOptions | RevisedNeedDate | 날짜 | | | | 일정 조정 후 필요일(Reschedule) |
| ResponseOptions | RevisedInstallDate | 날짜 | | | | 일정 조정 후 설치일(Reschedule) |
| ResponseOptions | ReceivedDate | 날짜 | | | | 입고일 |
| ResponseOptions | Owner | 텍스트 | | | | 담당자 |
| ResponseOptions | ConfirmBy | 텍스트 | | | | 확인 기한 |
| ResponseOptions | Status | 텍스트 | | Y | Proposed, Selected, Shipped, Received, Rejected, Cancelled | 대응안 상태. 허용 전이는 6.6 |

### Settings (PK: Key) — 설정
| 표 | 열 | 타입 | PK | 필수 | 허용 값 | 설명 |
|---|---|---|---|---|---|---|
| Settings | Key | 텍스트 | PK | Y | 아래 9개 키 | 설정 이름 |
| Settings | Value | 텍스트 | | Y | 키별 타입 | 설정 값 |
| Settings | Note | 텍스트 | | | | 비고 |

### ColumnMap (PK: TableName, StandardColumn) — 열 이름 매핑(이식성)
| 표 | 열 | 타입 | PK | 필수 | 허용 값 | 설명 |
|---|---|---|---|---|---|---|
| ColumnMap | TableName | 텍스트 | PK | Y | | 표준 표 이름 |
| ColumnMap | StandardColumn | 텍스트 | PK | Y | | 표준 열 이름 |
| ColumnMap | SourceColumn | 텍스트 | | Y | | 원천 열 이름 |

### ValueMap (PK: TableName, Column, SourceValue) — 값 매핑(이식성)
| 표 | 열 | 타입 | PK | 필수 | 허용 값 | 설명 |
|---|---|---|---|---|---|---|
| ValueMap | TableName | 텍스트 | PK | Y | | 표준 표 이름 |
| ValueMap | Column | 텍스트 | PK | Y | | 표준 열 이름 |
| ValueMap | SourceValue | 텍스트 | PK | Y | | 원천 값 |
| ValueMap | StandardValue | 텍스트 | | Y | | 표준 값 |

값 매핑에 없는 값(unmapped)은 그 행을 `Q08`로 격리한다. 표준 스키마(골든)에서는 ColumnMap·ValueMap이 비어 있다(적재 행 0).

## 2. Settings 9개 키 (계약서 4장)
| Key | 타입 | 골든 값 | 설명 |
|---|---|---|---|
| AsOfDate | 날짜 | 2026-12-07 (S3: 2026-12-12, S7b: 2026-12-08) | 시나리오 "오늘". 입고·반납 인정 상한, 기한 초과 판정 |
| PrimaryCenter | 텍스트 | CEN-P | 계산 대상 센터 |
| PriorityOrder | Asc/Desc | Asc | Asc면 1이 최고 우선 |
| BufferDays | 정수(달력일) | 0 | 여유일 임계 |
| DelayCostPerDay | 숫자 | 20 | **가정값(가상)**. 단위는 CostUnit |
| CostUnit | 텍스트 | 만원 | 비용 단위 |
| ToleranceQty | 정수(절대 수량) | 0 | 실사 일치 허용 오차 |
| InboundPolicy | 텍스트 | Sequential | 입고예정 배정 방식(확장 지점) |
| DefaultSnapshotDate | 날짜 | 1900-01-01 | 재고 행이 없을 때 대체 스냅샷일 |

## 3. 결과 표 8개 (계약서 7장)
대사 키는 검증기·회귀 비교가 행을 맞추는 키다. 값은 모두 쿼리(Power Query)가 계산하고 검증기(`verify/spec_calc.py`)가 독립으로 다시 계산해 맞춰 본다.

### Allocation — 배정 내역 (대사 키: DemandID, Stage, SupplyID)
| 표 | 열 | 타입 | PK(대사 키) | 필수 | 허용 값 | 설명 |
|---|---|---|---|---|---|---|
| Allocation | PartID | 텍스트 | | | | 자재 |
| Allocation | DemandID | 텍스트 | 키 | | | 수요 줄 |
| Allocation | EventID | 텍스트 | | | | 이벤트 |
| Allocation | Stage | 정수 | 키 | | 1, 2, 3 | 1 재고, 2 대응안, 3 입고예정 |
| Allocation | SupplyType | 텍스트 | | | Stock, Option, Inbound | 공급 종류(Stage 1·2·3 순) |
| Allocation | SupplyID | 텍스트 | 키 | | | Stock은 PartID, Option은 OptionID, Inbound는 InboundID |
| Allocation | AllocQty | 정수 | | | | 배정 수량 |
| Allocation | SupplyEta | 날짜 | | | Stage 1은 빈 값 | 공급 도착 예정일 |
| Allocation | OnTime | 텍스트 | | | Y, N, Unknown | 필요일까지 도착 여부. Stage 1은 Y, ETA 공란이면 Unknown |

### LineStatus — 수요 줄 상태 (대사 키: DemandID)
| 표 | 열 | 타입 | PK(대사 키) | 필수 | 허용 값 | 설명 |
|---|---|---|---|---|---|---|
| LineStatus | DemandID | 텍스트 | 키 | | | 수요 줄 |
| LineStatus | EventID | 텍스트 | | | | 이벤트 |
| LineStatus | PartID | 텍스트 | | | | 자재 |
| LineStatus | Qty | 정수 | | | | 필요 수량 |
| LineStatus | EffectiveNeedDate | 날짜 | | | | 유효 필요일(Reschedule 반영) |
| LineStatus | CurrentQty | 정수 | | | | 지금 확보한 수량(재고 단계 배정) |
| LineStatus | OnTimeQty | 정수 | | | | 필요일까지 확보 전망 수량 |
| LineStatus | MissingEtaQty | 정수 | | | | ETA 공란 공급의 배정 수량 합 |
| LineStatus | FillCurrent | 비율 | | | | 현재 준비율(줄) = CurrentQty ÷ Qty |
| LineStatus | FillOnTime | 비율 | | | | 필요일까지 확보 전망(줄) = OnTimeQty ÷ Qty |
| LineStatus | LineStatus | 텍스트 | | | 정상, 확인 필요, 비필수 부족, 위험 | 줄 상태 |
| LineStatus | DataIncomplete | 텍스트 | | | Y, N | Q08 격리 행이 걸린 줄이면 Y |
| LineStatus | ShortQty | 정수 | | 개 | 0 이상 | `Qty − OnTimeQty`, 필요일까지 확보 안 된 수량(6.7) |
| LineStatus | DaysToNeed | 정수 | | 일 | 음수 가능 | `유효 필요일 − AsOfDate`. 화면은 `D-4`, 지나면 `D+1`(6.7) |
| LineStatus | SpareOtherCenters | 정수 | | 개 | 0 이상 | 주창고 외 센터의 `OnHand − ReserveQty − 잡힌 이관` 합, 자재 단위(6.7) |
| LineStatus | NextAction | 텍스트 | | | `데이터 확인`, `ETA 확인`, `대응안 추적: <ID>`, `대응안 선택: <ID>`, `이관안 등록`, `대응안 발굴`, 빈 값 | 규칙 순서로 정한 다음 조치(6.7) |

### EventStatus — 이벤트 상태 (대사 키: EventID)
| 표 | 열 | 타입 | PK(대사 키) | 필수 | 허용 값 | 설명 |
|---|---|---|---|---|---|---|
| EventStatus | EventID | 텍스트 | 키 | | | 이벤트 |
| EventStatus | ReadinessCurrent | 비율 | | | 빈 값 가능 | 이벤트 준비율 = 필수 줄 `FillCurrent`의 최솟값 |
| EventStatus | ReadinessOnTime | 비율 | | | 빈 값 가능 | 이벤트 확보 전망 = 필수 줄 `FillOnTime`의 최솟값 |
| EventStatus | EventStatus | 텍스트 | | | 위험, 확인 필요, 비필수 부족, 정상, 자료 없음 | 줄 상태 중 가장 나쁜 것. 유효 줄이 없으면 `자료 없음` |

### ResidualSupply — 잔여 공급 (대사 키: SupplyType, SupplyID)
| 표 | 열 | 타입 | PK(대사 키) | 필수 | 허용 값 | 설명 |
|---|---|---|---|---|---|---|
| ResidualSupply | SupplyType | 텍스트 | 키 | | Stock, Option, Inbound | 공급 종류 |
| ResidualSupply | SupplyID | 텍스트 | 키 | | | 공급 ID |
| ResidualSupply | PartID | 텍스트 | | | | 자재 |
| ResidualSupply | TotalQty | 정수 | | | | 공급 총량 |
| ResidualSupply | AllocatedQty | 정수 | | | | 배정 수량 |
| ResidualSupply | ResidualQty | 정수 | | | | 잔여 공급 = 공급 수량 − 배정 수량 |

행 범위(계약서 7장, #8 구현 중 확정): Stock은 주창고 재고가 있거나 수요 줄이 있는 자재, Option은 배정 후보인 활성 Transfer/Expedite(Selected·Shipped)만, Inbound는 주창고 Open 로트.

### OptionCompare — 대응안 비교 (대사 키: OptionID)
| 표 | 열 | 타입 | PK(대사 키) | 필수 | 허용 값 | 설명 |
|---|---|---|---|---|---|---|
| OptionCompare | OptionID | 텍스트 | 키 | | | 대응안 |
| OptionCompare | EventID | 텍스트 | | | | 이벤트 |
| OptionCompare | PartID | 텍스트 | | | | 자재 |
| OptionCompare | OptionType | 텍스트 | | | Transfer, Expedite, Reschedule | 유형 |
| OptionCompare | CoversShortfall | 텍스트 | | | Y, N | 부족분을 전부 채우는지. 대응할 줄이 없는 Transfer/Expedite는 N |
| OptionCompare | DelayDays | 정수 | | | 빈 값 = 비교 불가 | 지연일(설치 지연 일수, 달력일) |
| OptionCompare | MarginDays | 정수 | | | 빈 값 가능(Reschedule) | 여유일 = 유효 필요일 − ETA |
| OptionCompare | AddCost | 정수 | | | | 추가 비용(`CostUnit`) |
| OptionCompare | TotalCost | 숫자 | | | 빈 값 = 비교 불가 | 총비용 = AddCost + 지연일 × DelayCostPerDay(가정) |
| OptionCompare | Badge | 텍스트 | | | `미충족 N`, `비교 불가`, `지연`, `여유 부족`을 `; `로 연결 | 표시 배지 |
| OptionCompare | ShipBy | 날짜 | | | yyyy-mm-dd, 빈 값 | 출고 마감일 = 유효 필요일 − 운송일 − 통관일. Reschedule·일수 공란은 빈 값(6.7) |
| OptionCompare | LowestCost | 텍스트 | | | Y, 빈 값 | 부족분이 있는 (이벤트, 자재)에서 실행 가능한 안 중 총비용 최저(가정 단가 기준, 권고 아님)(6.7) |

### Breakeven — 손익분기 (대사 키: OptionLow, OptionHigh)
| 표 | 열 | 타입 | PK(대사 키) | 필수 | 허용 값 | 설명 |
|---|---|---|---|---|---|---|
| Breakeven | OptionLow | 텍스트 | 키 | | | 추가 비용이 낮은 안(i) |
| Breakeven | OptionHigh | 텍스트 | 키 | | | 추가 비용이 높은 안(j) |
| Breakeven | PerDay | 숫자 | | | 빈 값 = 교차 없음 | 손익분기 단가 = (AddCost_j − AddCost_i) ÷ (지연일_i − 지연일_j) |
| Breakeven | Note | 텍스트 | | | | 교차 없음일 때 `교차 없음, 우세안 = ...` |

### Kpi — 핵심 지표 (대사 키: Metric, Scope)
| 표 | 열 | 타입 | PK(대사 키) | 필수 | 허용 값 | 설명 |
|---|---|---|---|---|---|---|
| Kpi | Metric | 텍스트 | 키 | | KpiFillCurrent, KpiInventoryAccuracy | 지표 이름 |
| Kpi | Scope | 텍스트 | 키 | | ALL 또는 자재 ID(예 PART-001) | 범위 |
| Kpi | Value | 비율 | | | 빈 값 가능 | 값 |

### DQ_Issues — 데이터 품질 이슈 (대사 키: RuleID, RowKey)
| 표 | 열 | 타입 | PK(대사 키) | 필수 | 허용 값 | 설명 |
|---|---|---|---|---|---|---|
| DQ_Issues | RuleID | 텍스트 | 키 | | Q01, Q02, Q04~Q10, I01, I02 | 규칙 ID |
| DQ_Issues | Severity | 텍스트 | | | 오류, 경고, 정보 | 심각도 |
| DQ_Issues | TableName | 텍스트 | | | | 위반이 난 표 |
| DQ_Issues | RowKey | 텍스트 | 키 | | | 위반 행의 PK. 복합 키는 세로선 문자로 잇는다. I02는 `<표>.<열>` |
| DQ_Issues | Detail | 텍스트 | | | | 설명(비교에서 문구 차이는 무시) |

## 4. 데이터 품질 규칙 요약 (계약서 8장)
| ID | 규칙 | 심각도 |
|---|---|---|
| Q01 | ETA 누락(파생 불가 포함). Inbound와 Transfer/Expedite만 | 경고 |
| Q02 | 최신 실사에서 BookQty와 CountQty의 차이(절댓값)가 ToleranceQty보다 큼 | 경고 |
| Q04 | 이관 수량 > 이관 가능량 | 오류 |
| Q05 | 투입된 대응안 수량 > 부족분, 또는 같은 줄에 Reschedule과 이관·긴급이 동시 활성 | 경고 |
| Q06 | 같은 (이벤트, 자재)에 같은 계열 활성 대응안 2건 이상 | 오류 |
| Q07 | Received·Passed 일자가 스냅샷일 이하이거나 `AsOfDate` 초과, 또는 미래 스냅샷 | 경고 |
| Q08 | 형식·참조·PK 중복·Qty ≤ 0·unmapped·허용되지 않는 전이·일자 공란 등(행 격리) | 오류 |
| Q09 | 반납 검사 대기이고 `DueDate < AsOfDate` | 경고 |
| Q10 | Open인데 `ETA < AsOfDate` | 경고 |
| I01 | Received 입고일이 유효 필요일보다 늦음 | 정보 |
| I02 | 선택 열이 원천에 통째로 없어 `null`로 채워짐 | 정보 |

자세한 조건은 계약서 8장이 기준이다.

## 5. 용어집 (계약서 3장)
| 한글 | 측정값 이름 | 정의 |
|---|---|---|
| 현재 준비율(줄) | `FillCurrent` | `CurrentQty ÷ Qty` |
| 필요일까지 확보 전망(줄) | `FillOnTime` | `OnTimeQty ÷ Qty` |
| 이벤트 준비율 | `ReadinessCurrent` | 필수 줄 `FillCurrent`의 최솟값 |
| 이벤트 확보 전망 | `ReadinessOnTime` | 필수 줄 `FillOnTime`의 최솟값 |
| 현재 확보율(KPI) | `KpiFillCurrent` | 선택 범위의 `ΣCurrentQty ÷ ΣQty` (자재 필터 시 해당 자재) |
| 재고 정확도 | `KpiInventoryAccuracy` | 일치 실사 품목 수 ÷ 실사 품목 수 |
| 잔여 공급 | `ResidualQty` | 공급 수량 − 배정 수량 |
| 줄 상태 | `LineStatus` | 위험 > 확인 필요 > 비필수 부족 > 정상 |

- 이벤트 준비율 분모가 0이거나 필수 줄이 없으면 오류값 대신 빈 값(null), 이벤트 상태는 `자료 없음`이다.
- 심각도는 {오류, 경고, 정보}로 통일한다. `확인 필요`는 줄 상태이며 심각도가 아니다.

## 6. 대시보드 보조 표 (계약서 7장 결과 표 아님)
대시보드(`Dashboard` 시트)는 결과 표 8개 외에 두 보조 표를 읽는다(`docs/dashboard-checklist.md` 결정 4): `AvailableNow`(자재별 주창고 가용 수량)와 `stg_ResponseOptions`(정규화된 대응안, 리드타임 라벨용). 계약서 7장의 대사 대상이 아니다.
