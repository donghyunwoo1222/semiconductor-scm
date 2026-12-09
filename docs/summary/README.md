# 제출용 PDF 만들기와 캡처 교체 (이슈 #17)

원본은 `summary.md`(이 폴더). PDF(`out/SCM_Summary.pdf`)와 캡처(`out/captures/`)는 저장소에 넣지 않는다.

## 다시 만들기
```powershell
python -I verify\build_summary.py          # summary.md -> out\SCM_Summary.pdf, 쪽수·글꼴·메타데이터·금지어 점검까지
```
Edge(헤드리스), Git 동봉 `pdftotext`, `verify\render_pdf_pages.ps1`(Windows 기본 PDF 렌더러)만 쓴다. 새 설치 없음.

## 캡처를 직접 찍은 것으로 바꾸기
2쪽 그림은 `out\captures\S0_crop.png`, `S1_crop.png`, `S2_crop.png`, `S3_crop.png`, `S7a_crop.png`, `S7b_crop.png`다(자동 생성본은 숨김 Excel의 PDF 내보내기를 PNG로 바꾼 것이라 숨김 Excel의 빈 그림 문제를 피했다).
1. `README.md` 3장대로 상태를 맞추고 새로 고친 뒤 `Dashboard` 시트를 직접 캡처한다(상단 띠부터 손익분기까지, 배율 80%).
2. 같은 이름으로 `out\captures\`에 덮어쓴다(가로가 긴 PNG, 폭 1500px 이상 권장).
3. `python -I verify\build_summary.py`를 다시 실행한다.
4. 캡처 속 수치가 3~4쪽·캡션과 같은지 본다: S0 EV-B 50/50 위험, S1 전망 100, S2 85.00, S3 가용 20, S7a/b EV-C 66.67 → 100.