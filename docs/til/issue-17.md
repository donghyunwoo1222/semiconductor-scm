# TIL: 제출용 PDF (이슈 #17)

PDF 6쪽 = 읽는 사람이 영상 없이도 문제·가정·판단 기준·검증·한계를 보게 하는 제출 문서. 모든 수치는 가상.

## 목표
A4 6쪽(요약 / 화면 캡처 / 가정표 / 검증표 / 영문 상황 보고 / 한계)을 `docs/summary/summary.md`에서 만들고, 숫자는 실행한 값과 화면 셀 값만 쓴다.

## 한 일
- `docs/summary/summary.md`(원본), `verify/build_summary.py`(Markdown → HTML → Edge 인쇄 → 쪽수·한글·메타데이터·금지어 점검), `verify/render_pdf_pages.ps1`(Windows 기본 PDF 렌더러로 PDF 쪽을 PNG로), `docs/summary/README.md`(캡처 교체 방법).
- 캡처: 작업 사본에서 `run_regression.ps1 -States S0,S1,S2,S3,S7a,S7b -DashExport -Parallel 3`(6/6 합격, 265행 PASS 246 / N/A 19 / FAIL 0) → 새로 고친 사본에서 `export_dashboard.ps1`로 대시보드 PDF → PNG로 렌더링 → 상단을 잘라 PDF에 삽입. 캡처 속 값은 같은 실행의 `dash_values.csv`와 대조(6/6 일치).
- 단위 시험 202개(10개 파일)를 지금 다시 세어 전부 통과.

## 결정과 이유 (버린 대안)
- PDF 도구는 Edge 헤드리스 인쇄. 이 PC에 reportlab·PyMuPDF·Word 변환이 없다. 한글 글꼴(맑은 고딕)이 PDF에 포함되는 것을 확인.
- PNG는 PDF 렌더러(Windows.Data.Pdf)로. 숨김 Excel의 그림 내보내기는 빈 그림이라 버림.
- 캡처는 대시보드 상단을 잘라 6장(S7a, S7b 각각). 전체 화면은 `out/captures/S*.png`. 버린 안: 전체를 한 장씩 넣기(5장이 한 쪽에 안 들어감).
- 검증표의 과거 값(회귀 457행, 불변식 30건, 변이 9건 중 8건 등)은 이전 이슈 기록 그대로 옮기고 근거 파일을 적었다. 이번에 다시 돌린 것은 단위 시험과 6상태 회귀뿐이다.

## 막힌 점과 해결
- Python `subprocess` 기본 인코딩(cp949)이 Edge 출력에서 깨짐 → utf-8 지정.
- 핵심 숫자 상자의 굵은 글씨 CSS가 안쪽 굵은 글씨까지 키움 → 첫 요소에만 적용.

## 검증 결과
- PDF 6쪽, 쪽 넘침 없음, 한글 2967자 추출·깨짐 문자 0, 글꼴 MalgunGothic 포함, 메타데이터 Author·Subject·Keywords 비어 있음, 이름·이메일 형식·회사명 검색 0건, 크기 약 0.7MB.
- `pq/`, `verify/spec_calc.py`, 계약서, `golden.json` `git diff` 비어 있음.

## 배운 점
- 숨김 Excel에서 화면을 얻으려면 PDF 내보내기 → PDF 렌더링이 현실적인 길이다.

## 업무 지식
- 손익분기 = 두 대응안의 총비용이 같아지는 하루 지연 단가. 85는 (120 − 35) ÷ (1 − 0)이며 가정 단가 20에서 나온 값이 아니다.

## 확인하지 못한 것 / 사용자 몫
- PDF 육안 확인(레이아웃, 글꼴, 캡처가 인쇄에서 읽히는지: 2쪽 그림은 한 쪽에 6장이라 작다. 확대해서 보는 용도), 사용자가 직접 찍은 캡처로 교체, 최종 제출 전 개인 정보 점검.
- 영문 로캘·다른 Excel/Python 버전, Power BI 열기, 골든 서명, A1/A2 결정(한계 쪽에 적음).

## 다음
- 오케스트레이터: PR 검토·머지. 사용자: 위 육안 확인.