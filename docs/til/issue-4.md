# TIL 이슈 #4: 골든 CSV·대체 스키마·무작위 데이터 생성기

## 목표
Excel 표, Power Query, 독립 검증기가 모두 같은 입력 CSV에서 출발하도록 `verify/gen_data.py`를 만든다(가상 데이터).

## 한 일
- 시험 먼저 작성(`verify/test_gen_data.py`) 후 실패(모듈 없음)를 확인하고 생성기를 구현했다.
- `golden`: 상태 10개(S0~S6, S7a, S7b, S8) x 표 10개 = CSV 100개.
- `alt`: 열 이름·상태 코드를 1:1로 바꾼 S0와 같은 데이터 + ColumnMap(표 8개의 모든 열 매핑) + ValueMap.
- `random`: seed 1~10, 자재 10종·이벤트 4건·센터 3개. `all`은 golden + alt + seed 10개(CSV 210개).
- 출력 위치는 작업 지시에 따라 `data/csv/{golden,alt,random/seedN}`이다(이슈 본문은 `data/golden` 등으로 적혀 있어 다르다).

## 결정과 이유(버린 대안)
- 계약서 9.1은 `GOLDEN_BASE`, 9.2는 `STATE_PATCHES` 한 곳에 모았다. 계약서가 바뀌면 이 둘만 고친다.
- 패치는 `states.json` 대신 `gen_data.py` 안 딕셔너리에 뒀다. 이번 작업에서 수정 가능한 파일이 아니었기 때문이다(이슈는 `states.json`을 단일 원천으로 요구하므로 오케스트레이터가 옮길지 정해야 한다).
- 대체 스키마의 열 이름은 예시 3개(ProjectNo, MaterialNo, StockQty) 외에는 `SRC_<대문자열이름>`으로 기계적으로 정했다(가정값). 버린 안: 사람이 읽기 좋은 이름 80여 개를 손으로 짓기(오타 위험이 크고 얻는 게 없다).
- 무작위 데이터의 정답은 만들지 않는다. 경계(동률·ETA 공란·부분·초과·필요일=ETA)는 구조로 보장하고 나머지는 난수다.
- 대체 스키마는 표준 허용 값과 달라서 `check()`(허용 값 점검)를 걸지 않고, 시험에서 매핑으로 복원한 결과를 S0와 비교한다.

## 막힌 점과 해결
- `python -I -m unittest verify/test_gen_data.py`는 `-I`가 현재 폴더를 import 경로에서 빼서 실패한다(패키지 `verify` 없음). 대신 `python -I verify/test_gen_data.py`(이슈 원문 명령)와 `python -I -m unittest discover -s verify -p test_gen_data.py`는 통과한다.
- 시험 기대 집합에 S3의 ETA 변경(12-12)을 빠뜨려 첫 실행에서 실패했다. 시험 쪽 실수였고 계약서 9.2에 맞게 고쳤다.

## 검증 결과
- 실행해서 확인: 시험 23개 통과(`OK`), Python 3.14.8.
- S0 행 수(4/4/4/1/1/3/3), 합계 OnHand 46, 패치가 지정한 칸만 바뀜(10상태), seed 결정성(같은 seed 해시 동일, 다른 seed 다름), 경계 5종(seed 1~10), 날짜·정수·허용 값 점검, `golden` 폴더 10개·파일 100개.
- 확인하지 못한 것: 다른 Python 버전에서의 `random` 결과 동일 여부, `data/csv`를 읽는 #5·#11·#13 소비자 쪽 동작.

## 배운 점
- seed = 같은 난수 순서를 다시 만드는 시작값. 전역 `random`을 쓰지 않고 `random.Random(seed)` 객체만 쓰면 다른 코드와 섞여도 결과가 안 변한다(시험으로 확인).
- 스키마 = 표의 열 이름·형식 약속. 매핑 표 두 장(ColumnMap, ValueMap)이면 이름·코드가 달라도 같은 입력으로 풀 수 있다.

## 업무 지식
- 안 수량이 부족분보다 작으면 부분 대응, 크면 초과 충족이다. 둘 다 시험해야 배정 로직의 경계가 드러난다.
- 필요일과 우선순위가 같은 수요(동률)는 순차 배정에서 어느 쪽이 먼저 받는지 규칙이 필요하다.
- 가정값: CC-2·CC-3 CountDate=2026-12-06(계약서에 CC-1만 명시), OPT-R의 EtaStatus·ETA 공란. 바꾸면 #1에 알린다.

## 다음
- #1 골든 동결 후 값이 바뀌면 `GOLDEN_BASE`/`STATE_PATCHES`만 고쳐 재생성한다.
- #5(xlsx 적재), #11(검증기), #13(이식성)이 이 폴더 구조를 쓴다. `states.json` 이전 여부는 오케스트레이터 결정.
