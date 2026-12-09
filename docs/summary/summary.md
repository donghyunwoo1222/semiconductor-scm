# 반도체 장비 설치 자재 부족 대응 대시보드: 1쪽 요약

> **모든 데이터와 수치는 가상(시나리오)입니다.** 반도체 장비사의 가상 상황을 가정했으며 실제 회사·고객 데이터와 무관합니다. 이것은 현업 시스템이 아니라 **이식 가능한 계산 규칙과 검증 체계를 보이는 프로토타입**입니다(계약서 1장). 작성 2026-12-09.

## 문제
설치 일정(이벤트)마다 필요한 자재가 필요일까지 모이는지, 부족하면 이관·긴급 조달·일정 조정 중 무엇이 비용상 나은지를, **정해진 순서 규칙으로 재고·대응안·입고예정을 배정**해 계산하고 한 화면에서 비교합니다(가상).

## 가정 (가상 입력, 전체 표는 3쪽)
- 입력 표 10개(재고, 수요, 입고, 반납, 대응안 등)와 기준일 2026-12-07(시나리오의 "오늘")은 모두 가상 값입니다. 지연 손실 단가 **20 만원/일은 가정값**(실측 아님), 여유일 0, 허용 오차 0.
- 배정 순서는 재고 → 대응안 전용 → 입고예정이며, 늦게 도착하는 입고도 배정하되 정시 여부를 표시합니다. 이벤트 준비율은 필수 줄 충족률의 최솟값입니다.

## 판단 기준
- **현재 준비율**(`FillCurrent`): 지금 가진 재고로 채운 비율. **확보 전망**(`FillOnTime`): 필요일까지 들어올 물량(정시 입고·대응안)까지 포함한 비율.
- 줄 상태는 순서대로 평가합니다. 전망이 필요 수량 이상이면 **정상**, 도착일 미정 물량을 더하면 채워지면 **확인 필요**, 아니면 필수 줄은 **위험**(비필수 줄은 비필수 부족). 이벤트 상태는 줄 중 가장 나쁜 것입니다.
- 대응안 비교는 총비용 = 추가 비용 + 지연일 × 지연 단가(가상 가정)라는 **한 기준**입니다.

## 핵심 숫자 3개 (가상, 화면 값 = 결과 표 = 골든 기대값)
KPI|EV-B 현재 50% · 전망 50% (위험)|**S0** 기본 입력. 이벤트 B는 필요 10개 중 지금 5개이고, 입고예정은 12-14 도착이라 필요일 12-11보다 늦어 전망도 5개입니다.
KPI|이관 선택 후 전망 100%|**S1** 이관(OPT-T)을 Selected로 바꾸면 EV-B 전망이 50%에서 100%(정상)가 됩니다. 현재 준비율은 50% 그대로입니다(이관분은 12-10 도착 전).
KPI|손익분기 85|**S2** 이관 도착이 12-12로 밀리면(1일 지연) 하루 지연 손실이 **85**를 넘을 때 긴급(120)이 이관(35 + 지연일 × 단가)보다 낫습니다. 가정 단가 20은 이보다 훨씬 작습니다.

## 한계 한 줄
단순화한 규칙과 가상 데이터 기준입니다. 무작위 데이터 10개에서 쿼리와 검증기가 계약서가 모호한 2곳에서 달라 사용자 결정을 기다리고, 골든 검산 서명 전이며, Power BI는 열어 보지 못했고, 큰 데이터 성능은 미달이며, 영문 지역·다른 Excel/Python 버전은 확인하지 못했습니다(6쪽).

<!-- page -->

# 2쪽 화면 캡처: Excel `Dashboard` 시트 (가상 데이터)

![**S0** 기본 입력, 조작 없음. 읽을 값: EV-B 현재 50.00% / 전망 50.00% 위험, 현재 확보율 77.42%, 대응 비교 총비용 T 35 · E 120 · R 140(지연 3일), 손익분기 R·E 13.33.](../../out/captures/S0_crop.png)
![**S1** 이관(OPT-T)을 Selected로 바꾸고 새로 고침. 읽을 값: EV-B 현재 50.00% / 전망 100.00% 정상, 위험 이벤트 수 1, 잔여 공급에서 IB-001 5.](../../out/captures/S1_crop.png)
![**S2** S1에서 OPT-T의 ETA를 2026-12-12로 변경. 읽을 값: EV-B 50.00% / 50.00% 위험, OPT-T 지연일 1 · 여유일 -1 · 총비용 55, 손익분기 T·E 85.00.](../../out/captures/S2_crop.png)
![**S3** AsOfDate 2026-12-12, OPT-T를 Received(입고일 12-12)로 변경. 읽을 값: EV-B 100.00% / 100.00% 정상, 주창고 가용 PART-001 20, 현재 확보율 93.55%, 경고 2 · 정보 1.](../../out/captures/S3_crop.png)
![**S7a** 반납 검사 대기(기본 입력). 읽을 값: EV-C 66.67% / 66.67% 위험, 주창고 가용 PART-002 4, 반납 RET-001 Pending은 가용에 더하지 않음.](../../out/captures/S7a_crop.png)
![**S7b** AsOfDate 2026-12-08, RET-001을 Passed(통과일 12-08)로 변경. 읽을 값: EV-C 100.00% / 100.00% 정상, 가용 PART-002 6, 현재 확보율 83.87%. EV-B는 여전히 50% 위험.](../../out/captures/S7b_crop.png)

각 그림은 `Dashboard` 시트 상단(상단 띠부터 손익분기까지)을 잘라 낸 것입니다. 원본 전체 화면은 `out/captures/S*.png`입니다. 값은 같은 실행의 `Dashboard` 셀 값과 대조했고(2026-12-09, 6/6 상태 일치), 화면 → PDF → PNG로 만든 이미지라 육안 품질 확인은 사용자 몫입니다. 모든 수치는 가상입니다.

<!-- page -->

# 3쪽 가정표

모든 수치는 **가상**입니다. 구분 열: **가정** = 입력으로 둔 값(실측 아님), **규칙** = 계약서 계산 규칙, **단순화** = 알려진 단순화, **실측** = 실제로 실행해 얻은 값.

| 항목 | 값 | 구분 | 근거 |
|---|---|---|---|
| 모든 입력 데이터 | 가상 | 가정 | 계약서 9.1 |
| AsOfDate(시나리오 오늘) | 2026-12-07 (S3는 12-12, S7b는 12-08) | 가정 | 계약서 4장 |
| DelayCostPerDay(지연 손실 단가) | 20 만원/일(CostUnit, 가상) | 가정(가상) | 계약서 4장 |
| BufferDays(여유일) | 0 (달력일) | 가정 | 계약서 4장 |
| ToleranceQty(실사 허용 오차) | 0 | 가정 | 계약서 4장 |
| PriorityOrder / InboundPolicy | Asc / Sequential | 가정 | 계약서 4장 |
| 지연일의 의미 | 필요일과 설치일의 준비 간격은 일정 조정 후에도 유지된다 | 가정 | 계약서 6.5 |
| 배정 순서 | 재고 → 대응안 전용 → 입고예정. 늦은 입고도 배정하고 정시 여부를 표시 | 규칙 | 계약서 6.3 |
| 반납 | 검사 통과분만 가용 재고로 셈(기준일 이하에 통과한 것) | 규칙 | 계약서 6.2 |
| 대응안 비교 | 총비용 = 추가 비용 + 지연일 × 단가 한 기준. 손익분기는 두 안의 비용 구조에서 나오는 임계값 | 규칙 | 계약서 6.5 |
| 비필수 줄 | 필수 줄과 동일하게 정렬·소진 | 단순화 | 계약서 6.1 |
| 이벤트 준비율 | 필수 줄 충족률의 최솟값 | 규칙 | 계약서 6.4 |
| 이식성 범위 | 열 이름·코드 값을 1:1로 바꾸는 스키마까지 | 규칙(범위) | 계약서 1장 |
| 단위 시험 | 10개 파일, 202개 통과 (실행 2026-12-09) | **실측** | 4쪽 |
| 골든 10상태 회귀 | 10/10 합격, FAIL 0 (이전 이슈 #12·#14 기록의 2026-12-09 실행값, 이번에는 6상태만 재실행) | **실측** | 4쪽 |

**손익분기 85를 읽는 법**: 85는 가정 단가 20에서 계산한 결과가 아닙니다. 이관(추가 비용 35, 지연 1일)과 긴급(추가 비용 120, 지연 0일) 두 안의 비용 구조에서 나오는 임계값, (120 − 35) ÷ (1 − 0) = 85입니다. 단가가 85보다 크면 긴급이, 작으면 이관이 쌉니다. 가정 단가 20에서는 이관 총비용 55, 긴급 120입니다(S2).

<!-- page -->

# 4쪽 검증표

모든 수치는 가상 데이터 기준이며 **실측**입니다(실행일 2026-12-09, 이 PC, 실행하지 않은 것은 "확인하지 못했다"). 검증기 `verify/spec_calc.py`는 쿼리(`pq/`)를 보지 않고 계약서만으로 작성한 독립 계산입니다.

| 검증 항목 | 방법 | 합격 기준 | 결과 (N/M) | 근거 파일 |
|---|---|---|---|---|
| 단위 시험 | `python -I verify/test_*.py`(Excel 불필요) | 전부 통과 | 202/202 통과(10개 파일) | `verify/test_*.py` |
| 회귀 10상태 (S0~S6, S7a, S7b, S8) | 새로 고침한 Excel 결과 표를 검증기 출력과 골든 기대값(계약서 9.2)에 대조 | 정수 정확 일치, 비율 소수 4자리, DQ (RuleID, RowKey) 집합 일치 | 10/10 합격. 대체 스키마 검증기 1건 포함 11/11. 요약 457행 중 PASS 423 · N/A 34 · FAIL 0 | `docs/til/issue-12.md`, `README.md` |
| 회귀 재실행(이 PDF를 만들며 캡처용으로) | 같은 명령으로 S0, S1, S2, S3, S7a, S7b만 새로 고침(병렬 3) | 위와 같음 | 6/6 합격, 요약 265행 중 PASS 246 · N/A 19 · FAIL 0 | `verify/run_regression.ps1` 출력(`work/`, 저장소 제외) |
| 화면 ↔ 결과 표 ↔ 골든 | `Dashboard` 값을 결과 표 CSV와 대조(문자열은 그대로, 숫자는 화면 표시 자리수로 HALF_UP 반올림 후) | 불일치 0, 오류 셀 0 | 10/10 상태 일치(상태별 19~27칸), 오류 셀 0 | `docs/dashboard-checklist.md` |
| 불변식 3종 | 로트별 배정 합 ≤ 수량, `CurrentQty ≤ OnTimeQty ≤ Qty`, 공급 총량 보존 | 위반 0건 | 30건 검사, 위반 0 | `docs/portability.md` 2장 |
| 이식성 (a) 대체 스키마 | 열 이름·코드 값이 다른 입력을 `ColumnMap`/`ValueMap`만으로 처리(쿼리 변경 없음) | 골든과 같은 기대값 | 10/10 상태 일치(ALT-S0~S8) | `docs/portability.md` |
| 이식성 (b) 무작위 seed 10개 | 같은 쿼리와 검증기를 무작위 입력에 적용 | 표 8개 행 단위 일치 | **0/10 원본 일치.** 차이는 계약서가 모호한 2곳(A1, A2)뿐이고 이를 제외하면 남는 차이 0(단 A2 제외 조건이 쿼리의 DQ 출력에 기대 독립성이 약함). 사용자 결정 대기 | `docs/portability.md` 4장 |
| 이식성 음성 사례 | 매핑 누락, 센터 이름 공백, 기본키 중복 등 5건 | 기대한 오류만 발생 | 5/5 기대대로(ECC 검토 전 첫 전체 회귀의 결과. 검토 뒤 판정을 강화했고 그 뒤에는 n2만 재실행, 나머지 4건은 재실행하지 못했다) | `docs/portability.md` 3장 |
| 변이 시험 | 쿼리·검증기에 결함 1건씩 주입, 회귀가 잡는지 | 전부 검출 | 골든 입력으로 9건 중 **8건 검출, 1건 놓침**(이벤트 준비율을 최솟값 대신 평균으로 바꾼 변이). 그 1건은 무작위 seed 1, 5에서 검출 | `docs/mutation-test.md`, `docs/portability.md` 7장 |
| 새로 고침 안정성 | 상태별 새로 고침 횟수·오류 | 오류 0 | 30회 중 재시도 0, 오류 0 (212~276초) | `docs/portability.md` 2장 |
| 큰 데이터 성능 | 수요 300·600·1000줄 새로 고침 | 제한 1800초 안 | **미달**: 300줄·1000줄은 1800초 안에 끝나지 않음, 600줄은 재지 못함 | `docs/portability.md` 8장 |

**A1**은 수요 줄이 없는(또는 없어진) 자재가 Kpi 행에 들어가는지, **A2**는 Q06(활성 대응안이 둘 이상) 규칙의 둘째 이후 안이 ResidualSupply 행으로 나오는지입니다. 계약서가 어느 쪽도 강제하지 않아 코드를 고치지 않았습니다.
골든 기대값은 사용자 직접 검산 서명 전(`verified=false`)이라 합격은 "계약서 9.2와 일치"이지 "서명된 정답"이 아닙니다.

<!-- page -->

# 5쪽 영문 상황 보고 (가상 시나리오)

**Subject:** Material shortfall for installation EV-B (PART-001), simulated scenario

**Situation:** As of 2026-12-07, installation EV-B needs 10 units of PART-001 by 2026-12-11 (installation date 2026-12-12). The primary center holds 15 units, and 10 go to the earlier event EV-A, so only 5 units are on hand for EV-B. Current readiness is 50% and the on-time outlook is also 50% (status: at risk), because the regular inbound lot IB-001 (5 units) is due on 2026-12-14, three days after the need date. Part-level coverage for PART-001 is 15 of 20 units (75%).

**Impact:** Without action EV-B cannot be fully prepared by 2026-12-11. A shortfall of 5 units remains on the required line. EV-A (100%/100%, normal), EV-D (100%/100%, normal) and EV-C (66.67%/66.67%, at risk, a different part) are unchanged by this decision. One data quality warning is open (Q02, a cycle count mismatch for CC-2). All figures are virtual.

**Options** (cost in virtual units of 10,000; delay cost assumed at 20 per day):

| Option | Quantity | ETA | Added cost | Delay days | Total cost | Note |
|---|---|---|---|---|---|---|
| Transfer from the secondary center (OPT-T) | 5 | 2026-12-10 | 35 | 0 | 35 | 1 day of margin |
| Expedite from a supplier (OPT-E) | 5 | 2026-12-11 | 120 | 0 | 120 | margin 0 days, tight |
| Reschedule installation to 2026-12-15 (OPT-R) | n/a | n/a | 80 | 3 | 140 | 80 + 3 days x 20 |

**Recommendation:** Select the transfer (OPT-T). The on-time outlook becomes 100% (status: normal) while current readiness stays 50% until the units arrive. If the transfer ETA slips to 2026-12-12 (1 day late, margin -1 day), its total cost is 35 + 1 x 20 = 55, and the expedite (120) becomes cheaper only once a day of delay costs more than 85. The delay cost of 20 per day is an assumed input, not a measured value.

**Next step:** Confirm the transfer shipment date (planned 2026-12-09) with the secondary center before the shipment cut-off, and re-run the refresh if the ETA changes.

*Figures match the dashboard states S0 (current/outlook 50%/50%, costs 35/120/140), S1 (outlook 100%) and S2 (delay 1, margin -1, break-even 85).*

<!-- page -->

# 6쪽 한계 (정직하게 적은 것)

가상 데이터이고 실행해서 확인한 범위만 완료로 봅니다. 실행하지 않은 것은 "확인하지 못했다"로 적었습니다.

## 검증에서 남은 것
- **무작위 seed 10개는 원본 일치 0/10.** 쿼리와 검증기가 계약서가 모호한 2곳에서 다릅니다. A1: 수요 줄이 없는(또는 없어진) 자재의 Kpi 행(seed당 4행), A2: Q06 둘째 이후 안의 ResidualSupply 행(seed당 1행). 계약서에 어느 쪽 기준을 적을지 **사용자 결정 대기**이며, 그 외 차이는 0입니다. 다만 A2를 제외하는 조건이 쿼리 자신의 Q06 출력에 기대므로 이 "0"은 검증기와의 독립 대조로는 약합니다.
- **골든 기대값 `verified` 서명 미완**(`verified=false`). 사용자 직접 검산 전이라 합격은 "계약서 9.2와 일치"입니다.
- **Power BI는 Desktop에서 열어 보지 못했습니다.** 프로젝트 파일은 텍스트로 작성하고 정적 점검만 했습니다. Excel 대시보드가 기준 화면이고 Power BI는 보조입니다.
- **성능**: 정상 크기(수요 약 10줄)는 새로 고침 약 2~7분이고, 수요 300줄·1000줄은 1800초 안에 끝나지 않았습니다(600줄은 재지 못함). 병목 단계는 측정하지 못했습니다.
- **환경**: 영문 지역 설정, 다른 Excel 버전, 다른 Python 버전은 확인하지 못했습니다. 이 PC의 Excel에는 동적 배열 함수(`LET`, `XLOOKUP` 등)가 없어 구버전 호환 수식으로 만들었습니다.
- 변이 시험은 골든 입력만으로는 1건(이벤트 준비율 최솟값→평균)을 놓쳤고, 일부 변이는 대표 상태만 돌렸습니다. 새로 고침 오류 재시도 경로는 오류가 나지 않아 실제로 돌지 않았습니다.
- 화면 가독성·색, 상태별 캡처 품질, 영상(3분)은 사용자 육안 확인 항목으로 남아 있습니다.

## 모델의 알려진 단순화 (계약서 6.2, 6.3, 7장)
- 이식 범위는 열 이름·코드 값 1:1 치환까지입니다. 여러 표 조인·집계, 상태의 다열 유도, 플랜트·저장위치 계층, 다중 통화·단위, 로트·시리얼, BOM, 시간 단계별 MRP 상계는 어댑터가 필요합니다.
- 스냅샷 이후의 소비·완료·취소 이벤트가 쓴 재고는 반영하지 않습니다.
- 받은 대응안은 해당 이벤트 전용이 아니라 공용 재고로 들어갑니다(앞 순서 이벤트가 가져갈 수 있음).
- 늦은 입고 로트가 앞 순서 이벤트에 묶여 뒤 이벤트의 정시 사용을 막을 수 있습니다.
- 보조센터 자체 수요는 반영하지 않습니다(이관 출발 센터는 계산에서 제외).
- 대응안 비교는 지연 손실을 포함한 비용 한 기준입니다. 가상 준수율·확률은 쓰지 않습니다.
- 가상 데이터라 실제 성능·규모는 검증하지 않았습니다.