"""제출용 PDF 만들기(이슈 #17). docs/summary/summary.md -> HTML -> Edge 헤드리스 인쇄 -> out/SCM_Summary.pdf.

  python -I verify/build_summary.py            # 만들고 점검(쪽수, 넘침, 한글 글꼴, 메타데이터, 금지어)까지
  python -I verify/build_summary.py --check-only   # 이미 만든 PDF만 점검

새 의존성 없음(표준 라이브러리 + 이 PC의 Edge + Git 동봉 pdftotext + verify/render_pdf_pages.ps1).
쪽 구분은 summary.md의 `<!-- page -->` 줄이다. 연속된 그림 줄(![캡션](경로))은 그림 칸 하나로 묶는다.
"""
import html
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "docs" / "summary" / "summary.md"
OUT = ROOT / "out" / "SCM_Summary.pdf"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
TITLE = "Semiconductor equipment install material shortage dashboard - summary (virtual data)"
def _forbidden():
    # 이메일 형식 + 이 PC 사용자 이름·git 사용자 이름(실행 때 읽음, 파일에는 적지 않는다) + 개인 문서 단어
    names = {os.environ.get("USERNAME", ""), subprocess.run(["git", "config", "user.name"], capture_output=True, text=True).stdout.strip()}
    parts = [r"[\w.+-]+@[\w-]+\.[\w.-]+", r"C:\\Users","이력서", "자기소개서"] + [re.escape(n) for n in names if len(n) >= 3]
    return re.compile("|".join(parts), re.I)


FORBIDDEN_RE = _forbidden()

CSS = """
@page { size: A4; margin: 0; }
* { box-sizing: border-box; }
body { margin: 0; font-family: 'Malgun Gothic','Segoe UI',sans-serif; font-size: 8.6pt; line-height: 1.38; color: #1b1f24; }
section.page { width: 210mm; height: 297mm; padding: 11mm 12mm 10mm; overflow: hidden; page-break-after: always; position: relative; }
section.page:last-child { page-break-after: auto; }
h1 { font-size: 15pt; margin: 0 0 2mm; color: #0f3d5e; border-bottom: 1.5px solid #0f3d5e; padding-bottom: 1.2mm; }
h2 { font-size: 10.5pt; margin: 3mm 0 1.2mm; color: #0f3d5e; }
h3 { font-size: 9.2pt; margin: 2.2mm 0 0.8mm; color: #234; }
p { margin: 0 0 1.6mm; }
ul { margin: 0 0 1.8mm; padding-left: 4.4mm; }
li { margin: 0 0 0.7mm; }
blockquote { margin: 0 0 2mm; padding: 1.6mm 2.4mm; background: #fff4e0; border-left: 3px solid #c77700; }
blockquote p { margin: 0; }
code { font-family: Consolas,'Malgun Gothic',monospace; font-size: 0.92em; background: #eef1f4; padding: 0 1px; }
table { border-collapse: collapse; width: 100%; margin: 0 0 2mm; font-size: 7.7pt; line-height: 1.28; }
th, td { border: 0.6px solid #8a96a3; padding: 0.9mm 1.4mm; vertical-align: top; text-align: left; }
th { background: #e3ebf2; }
td.num { text-align: right; }
.figs { display: grid; grid-template-columns: 1fr 1fr; gap: 2.2mm 3mm; margin-top: 1.5mm; }
figure { margin: 0; border: 0.6px solid #8a96a3; padding: 1mm; break-inside: avoid; }
figure img { width: 100%; display: block; }
figcaption { font-size: 7.2pt; line-height: 1.25; margin-top: 0.8mm; }
.kpis { display: flex; gap: 3mm; margin: 2mm 0; }
.kpi { flex: 1; border: 1px solid #0f3d5e; padding: 1.8mm 2.4mm; background: #f2f7fb; }
.kpi > b:first-child { display: block; font-size: 15pt; color: #0f3d5e; line-height: 1.15; }
.footer { position: absolute; left: 12mm; right: 12mm; bottom: 4mm; font-size: 7pt; color: #5b6672; display: flex; justify-content: space-between; }
"""

SCRIPT = """<script>document.querySelectorAll('section.page').forEach(function(s,i){
 if (s.scrollHeight > s.clientHeight + 1) s.setAttribute('data-overflow', String(s.scrollHeight - s.clientHeight));});</script>"""


def inline(s: str) -> str:
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    return s.replace("&lt;br&gt;", "<br>")


def table(lines):
    rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in lines]
    head, body = rows[0], rows[2:]  # rows[1]은 구분선
    out = ["<table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead><tbody>"]
    for r in body:
        out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>")
    out.append("</tbody></table>")
    return "".join(out)


def block_html(text: str, base: Path) -> str:
    lines = text.split("\n")
    out, i = [], 0
    kpi_open = False
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1
        elif ln.startswith("#"):
            n = len(ln) - len(ln.lstrip("#"))
            out.append(f"<h{n}>{inline(ln[n:].strip())}</h{n}>")
            i += 1
        elif ln.startswith("|"):
            j = i
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            out.append(table(lines[i:j]))
            i = j
        elif ln.startswith("!["):
            figs = []
            while i < len(lines) and lines[i].startswith("!["):
                m = re.match(r"!\[(.*?)\]\((.*?)\)\s*$", lines[i])
                src = (base / m.group(2)).resolve()
                figs.append(f'<figure><img src="{src.as_uri()}"><figcaption>{inline(m.group(1))}</figcaption></figure>')
                i += 1
            out.append('<div class="figs">' + "".join(figs) + "</div>")
        elif ln.startswith("- "):
            items = []
            while i < len(lines) and lines[i].startswith("- "):
                items.append(f"<li>{inline(lines[i][2:])}</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
        elif ln.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].startswith(">"):
                buf.append(lines[i][1:].strip())
                i += 1
            out.append("<blockquote><p>" + inline(" ".join(buf)) + "</p></blockquote>")
        elif ln.startswith("KPI|"):  # KPI|값|설명 한 줄이 한 칸. 연속하면 한 줄에 나란히.
            cells = []
            while i < len(lines) and lines[i].startswith("KPI|"):
                _, v, d = lines[i].split("|", 2)
                cells.append(f'<div class="kpi"><b>{inline(v)}</b>{inline(d)}</div>')
                i += 1
            out.append('<div class="kpis">' + "".join(cells) + "</div>")
        else:
            buf = []
            while i < len(lines) and lines[i].strip() and not re.match(r"(#|\||!\[|- |>|KPI\|)", lines[i]):
                buf.append(lines[i].strip())
                i += 1
            out.append("<p>" + inline(" ".join(buf)) + "</p>")
    return "\n".join(out)


def to_html(md: str, base: Path) -> str:
    pages = re.split(r"^<!-- page -->\s*$", md, flags=re.M)
    secs = []
    for n, p in enumerate(pages, 1):
        secs.append(f'<section class="page">{block_html(p, base)}<div class="footer"><span>Virtual scenario data / 가상 시나리오 데이터</span><span>{n} / {len(pages)}</span></div></section>')
    return f'<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>{TITLE}</title><style>{CSS}</style></head><body>{"".join(secs)}{SCRIPT}</body></html>'


def run_edge(args, profile):
    # 별도 프로필: 사용자가 Edge를 띄워 두면 인쇄가 그 창으로 넘어가 PDF가 안 써지거나 늦게 써진다(2026-12-10 실측)
    return subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--no-sandbox", f"--user-data-dir={profile}", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)


def build():
    md = SRC.read_text(encoding="utf-8")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:  # Edge가 프로필 폴더를 잠시 잡고 있음
        h = Path(td) / "summary.html"
        h.write_text(to_html(md, SRC.parent), encoding="utf-8")
        prof = Path(td) / "edge_profile"
        OUT.unlink(missing_ok=True)  # 옛 PDF를 새것으로 착각하지 않게
        run_edge(["--no-pdf-header-footer", f"--print-to-pdf={OUT}", h.as_uri()], prof)
        for _ in range(60):  # Edge가 돌아온 뒤에 파일을 쓰는 경우가 있어 최대 60초 기다린다
            if OUT.exists() and OUT.stat().st_size > 0:
                break
            time.sleep(1)
        else:
            sys.exit("PDF가 만들어지지 않았다: " + str(OUT))
        dom = run_edge(["--virtual-time-budget=5000", "--dump-dom", h.as_uri()], prof).stdout
    over = re.findall(r'<section class="page"[^>]*data-overflow="(\d+)"', dom)
    return over


def check():
    ok = True
    res = subprocess.run(["powershell", "-NoProfile", "-File", str(ROOT / "verify" / "render_pdf_pages.ps1"), "-Pdf", str(OUT), "-OutPrefix", str(ROOT / "out" / "pages" / "p"), "-Width", "1240"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"pages=(\d+)", res.stdout)
    pages = int(m.group(1)) if m else -1
    print(f"쪽수: {pages} (기대 6) {'OK' if pages == 6 else 'FAIL'}")
    ok &= pages == 6
    txt = subprocess.run(["pdftotext", "-enc", "UTF-8", "-layout", str(OUT), "-"], capture_output=True).stdout.decode("utf-8", "replace")
    (OUT.parent / "SCM_Summary.txt").write_text(txt, encoding="utf-8")
    kor = len(re.findall(r"[가-힣]", txt))
    bad = txt.count("\ufffd")
    print(f"PDF 텍스트: 한글 {kor}자, 깨짐 문자(U+FFFD) {bad}개 {'OK' if kor > 500 and bad == 0 else 'FAIL'}")
    ok &= kor > 500 and bad == 0
    hits = FORBIDDEN_RE.findall(txt)
    print(f"금지어·이메일 형식 검색(PDF 텍스트): {len(hits)}건 {hits[:5]}")
    ok &= not hits
    raw = OUT.read_bytes()
    meta = {k: re.findall(rb"/" + k + rb"\s*\(([^)]*)\)", raw) for k in (b"Title", b"Author", b"Creator", b"Producer", b"Subject", b"Keywords")}
    print("메타데이터:", {k.decode(): [x.decode("latin1") for x in v] for k, v in meta.items()})
    ok &= not any(v and any(x.strip() for x in v) for k, v in meta.items() if k in (b"Author", b"Subject", b"Keywords"))
    fonts = sorted(set(re.findall(rb"/BaseFont\s*/(?:[A-Z]{6}\+)?([A-Za-z0-9-]+)", raw)))
    print("글꼴(BaseFont 직접 노출분):", [f.decode() for f in fonts], "(압축 객체 안의 글꼴은 이 검색에 안 잡힐 수 있다)")
    print(f"크기: {len(raw)} 바이트")
    return ok


if __name__ == "__main__":
    if "--check-only" not in sys.argv:
        over = build()
        print("쪽 넘침(px) 표시:", over or "없음")
        if over:
            print("FAIL: 내용이 쪽을 넘쳤다")
            sys.exit(1)
    sys.exit(0 if check() else 1)
