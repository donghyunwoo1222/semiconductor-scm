"""pbi/ 아래 PBIP 텍스트 프로젝트의 정적 점검. Power BI Desktop을 열지 않으므로 '열린다'는 보증이 아니다.

점검: JSON 파싱, $schema URL·버전, TMDL 들여쓰기·표/열/측정값/관계 이름, 결과 표 열(계약서 7장 표에서 읽음)과의 일치,
측정값 7개와 DAX 참조, 보고서 시각 요소가 쓰는 표·열·측정값이 모델에 있는지.
사용법: python -I verify/check_pbip.py [pbi 폴더] [계약서 경로]   종료 코드 0 = 위반 없음
"""
import json
import os
import re
import sys

SCHEMAS = {  # 파일 종류 -> 허용 $schema (공식 json-schemas 저장소의 확인한 최신 버전, TIL에 근거 기록)
    "pbip": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
    "pbism": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
    "pbir": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
    "version": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json",
    "report": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.3.0/schema.json",
    "pages": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
    "page": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
    "visual": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.13.0/schema.json",
}
MEASURES = ["FillCurrent", "FillOnTime", "ReadinessCurrent", "ReadinessOnTime", "KpiFillCurrent", "KpiInventoryAccuracy",
            "ResidualQty"]
RELS = {("LineStatus.EventID", "EventStatus.EventID"), ("Allocation.DemandID", "LineStatus.DemandID"),
        ("OptionCompare.EventID", "EventStatus.EventID")}
DAX_OK = {"DIVIDE", "SUM", "MIN", "MAX", "CALCULATE", "SELECTEDVALUE", "REMOVEFILTERS", "VAR", "RETURN"}
NAME_RE = re.compile(r"^[\w-]+$")


def contract_tables(path):
    """계약서 7장 표 -> {표: [열]}"""
    out, on = {}, False
    for ln in open(path, encoding="utf-8"):
        if ln.startswith("## 7."):
            on = True
        elif on and ln.startswith("## "):
            break
        elif on:
            m = re.match(r"\|\s*(\w+)\s*\|\s*([^|]+?)\s*\|\s*[^|]*\|\s*$", ln)
            if m and m.group(1) not in ("결과",) and not m.group(1).startswith("-"):
                cols = [re.sub(r"\(.*?\)", "", c).strip() for c in m.group(2).split(",")]
                out[m.group(1)] = cols
    return out


def read(path):
    with open(path, "rb") as f:
        raw = f.read()
    if raw.startswith(b"\xef\xbb\xbf"):
        raise ValueError("BOM이 있다(UTF-8 BOM 없음이어야 한다)")
    return raw.decode("utf-8").replace("\r\n", "\n")  # Windows CRLF checkout gives same result


def parse_table(text):
    """TMDL 표 파일 -> (이름, 열 목록, 측정값 {이름: DAX}, 오류 목록, M 원문)"""
    errs, cols, meas, name, src = [], [], {}, None, []
    cur, insrc, lines = None, False, text.split("\n")
    i = 0
    while i < len(lines):
        ln = lines[i]
        i += 1
        if not ln.strip():
            continue
        if ln.startswith(" "):
            errs.append(f"줄 {i}: 공백으로 시작(탭 들여쓰기여야 한다)")
        depth = len(ln) - len(ln.lstrip("\t"))
        body = ln.strip()
        if depth == 0:
            m = re.match(r"table (\S+)$", body)
            if m:
                name = m.group(1)
            else:
                errs.append(f"줄 {i}: 0단계에 table 선언이 아닌 것: {body[:30]}")
            continue
        if body.startswith("///"):
            continue
        if depth == 1:
            insrc = False
            m = re.match(r"(column|measure|partition) (\S+)\s*(=.*)?$", body)
            cur = None
            if m:
                cur = m.group(1)
                if cur == "column":
                    cols.append({"name": m.group(2), "props": {}})
                elif cur == "measure":
                    expr = (m.group(3) or "")[1:].strip()
                    meas[m.group(2)] = [expr] if expr else []
                    cur = ("measure", m.group(2))
            elif not re.match(r"(lineageTag|annotation)\b", body):
                errs.append(f"줄 {i}: 1단계에서 알 수 없는 선언: {body[:30]}")
        elif depth == 2:
            if body.startswith("source ="):
                insrc = True
            elif isinstance(cur, tuple) or cur == "column":
                if isinstance(cur, tuple):
                    continue
                k, _, v = body.partition(":")
                cols[-1]["props"][k.strip()] = v.strip()
        elif depth >= 3:
            if isinstance(cur, tuple):
                meas[cur[1]].append(body)
            elif insrc:
                src.append(body)
    return name, cols, {k: "\n".join(v) for k, v in meas.items()}, errs, "\n".join(src)


def field_refs(obj):
    """visual.json 안의 (표, 속성, 종류) 모두 모으기"""
    out = []
    if isinstance(obj, dict):
        for k in ("Column", "Measure"):
            if k in obj and isinstance(obj[k], dict) and "Property" in obj[k]:
                e = obj[k].get("Expression", {}).get("SourceRef", {})
                ent = e.get("Entity")
                if ent:
                    out.append((ent, obj[k]["Property"], k))
        for v in obj.values():
            out += field_refs(v)
    elif isinstance(obj, list):
        for v in obj:
            out += field_refs(v)
    return out


def check(pbi, contract):
    v = []

    def bad(m):
        v.append(m)

    sm = os.path.join(pbi, "SCM_Report.SemanticModel")
    rp = os.path.join(pbi, "SCM_Report.Report")
    # 1. JSON·스키마
    jfiles = []
    for base, _, fs in os.walk(pbi):
        for f in fs:
            if f.endswith((".json", ".pbip", ".pbir", ".pbism")):
                jfiles.append(os.path.join(base, f))
    kinds = {}
    for p in jfiles:
        rel = os.path.relpath(p, pbi).replace("\\", "/")
        try:
            d = json.loads(read(p))
        except Exception as e:  # 파싱·BOM
            bad(f"{rel}: JSON 오류 {e}")
            continue
        n = os.path.basename(p)
        k = ("pbip" if n.endswith(".pbip") else "pbism" if n.endswith(".pbism") else "pbir" if n.endswith(".pbir") else
             {"version.json": "version", "report.json": "report", "pages.json": "pages", "page.json": "page",
              "visual.json": "visual"}.get(n))
        if k:
            kinds[p] = (k, d)
            if d.get("$schema") != SCHEMAS[k]:
                bad(f"{rel}: $schema가 기대와 다르다: {d.get('$schema')}")
    # 2. 참조 경로
    if os.path.exists(os.path.join(pbi, "SCM_Report.pbip")):
        d = kinds.get(os.path.join(pbi, "SCM_Report.pbip"), (0, {}))[1]
        for a in d.get("artifacts", []):
            if not os.path.isdir(os.path.join(pbi, a["report"]["path"])):
                bad(f".pbip 보고서 경로 없음: {a['report']['path']}")
    else:
        bad("SCM_Report.pbip 없음")
    pbir = kinds.get(os.path.join(rp, "definition.pbir"), (0, {}))[1]
    if not os.path.isdir(os.path.normpath(os.path.join(rp, pbir.get("datasetReference", {}).get("byPath", {}).get("path", "?")))):
        bad("definition.pbir byPath 의미 모델 경로 없음")
    # 3. TMDL
    D = os.path.join(sm, "definition")
    tables = {}
    for f in sorted(os.listdir(os.path.join(D, "tables"))) if os.path.isdir(os.path.join(D, "tables")) else []:
        try:
            nm, cols, meas, errs, src = parse_table(read(os.path.join(D, "tables", f)))
        except Exception as e:
            bad(f"tables/{f}: 읽기 오류 {e}")
            continue
        for e in errs:
            bad(f"tables/{f}: {e}")
        if nm != f[:-5]:
            bad(f"tables/{f}: 표 이름 {nm}이 파일 이름과 다르다")
        tables[nm] = (cols, meas, src)
    want = contract_tables(contract)
    if set(tables) != set(want) or len(want) != 8:
        bad(f"모델 표 {sorted(tables)} != 계약서 결과 표 {sorted(want)}(8개여야 한다)")
    for t, (cols, meas, src) in tables.items():
        names = [c["name"] for c in cols]
        if t in want and names != want[t]:
            bad(f"{t}: 열 {names} != 계약서 {want[t]}")
        for c in cols:
            if c["props"].get("sourceColumn") != c["name"]:
                bad(f"{t}.{c['name']}: sourceColumn 불일치")
        for m in meas:
            if m in names:
                bad(f"{t}: 측정값 {m}이 같은 표의 열 이름과 겹친다")
        if not re.search(rf'Item="{re.escape(t)}", Kind="Sheet"', src) or "ExcelPath" not in src:
            bad(f"{t}: M 원문이 매개변수 ExcelPath로 Sheet '{t}'를 읽지 않는다")
        if re.search(r"Table\.(AddColumn|SelectRows|Group|Join|NestedJoin|Sort)", src):
            bad(f"{t}: M에 변환(열 추가·필터·집계)이 있다(형식 지정만 허용)")
    # model.tmdl ref
    try:
        refs = re.findall(r"^ref table (\S+)$", read(os.path.join(D, "model.tmdl")), re.M)
        if set(refs) != set(tables):
            bad(f"model.tmdl ref table {sorted(refs)} != 표 파일 {sorted(tables)}")
        if "discourageImplicitMeasures" in read(os.path.join(D, "model.tmdl")):
            bad("model.tmdl: discourageImplicitMeasures가 켜져 있으면 카드의 건수 집계가 막힌다")
    except OSError as e:
        bad(f"model.tmdl: {e}")
    try:
        ex = read(os.path.join(D, "expressions.tmdl"))
        if not re.search(r'^expression ExcelPath = "data/SCM_Workbench\.xlsx" meta \[IsParameterQuery=true', ex, re.M):
            bad("expressions.tmdl: ExcelPath 매개변수(기본 data/SCM_Workbench.xlsx)가 없다")
    except OSError as e:
        bad(f"expressions.tmdl: {e}")
    # 4. 측정값
    allmeas = {m: (t, dax) for t, (c, ms, s) in tables.items() for m, dax in ms.items()}
    if sorted(allmeas) != sorted(MEASURES):
        bad(f"측정값 {sorted(allmeas)} != {sorted(MEASURES)}")
    colset = {(t, c["name"]) for t, (cs, _, _) in tables.items() for c in cs}
    for m, (t, dax) in allmeas.items():
        if not dax.strip():
            bad(f"측정값 {m}: 식이 비었다(들여쓰기 확인)")
        # 표 이름은 'Kpi'(따옴표)로 쓴다: Desktop 실측에서 따옴표 없는 Kpi[...]가 구문 오류였다(이슈 #15)
        if m.startswith("Kpi") and f"'Kpi'[Metric] = \"{m}\"" not in dax:
            bad(f"측정값 {m}: 자기 Metric 문자열을 읽지 않는다")
        for fn in re.findall(r"\b([A-Za-z_]+)\s*\(", dax):
            if fn.upper() not in DAX_OK:
                bad(f"측정값 {m}: 허용 목록 밖 함수 {fn}(재계산 금지)")
        for tt, cc in re.findall(r"\b(\w+)\[(\w+)\]", dax):
            if (tt, cc) not in colset:
                bad(f"측정값 {m}: 없는 열 참조 {tt}[{cc}]")
        if m in ("FillCurrent", "FillOnTime") and len(re.findall(r"DIVIDE\((?:[^()]|\([^()]*\))*\)", dax)) != 1:
            bad(f"측정값 {m}: DIVIDE 하나여야 한다")
        if re.search(r"DIVIDE\((?:[^(),]|\([^()]*\))*,(?:[^(),]|\([^()]*\))*,", dax):
            bad(f"측정값 {m}: DIVIDE 세 번째 인수를 쓰지 않는다")
    # 5. 관계
    rel_txt = ""
    try:
        rel_txt = read(os.path.join(D, "relationships.tmdl"))
    except OSError as e:
        bad(f"relationships.tmdl: {e}")
    blocks = re.findall(r"^relationship \S+\n((?:\t.*\n?)+)", rel_txt, re.M)
    got = set()
    for b in blocks:
        fr = re.search(r"fromColumn: (\S+)", b)
        to = re.search(r"toColumn: (\S+)", b)
        if fr and to:
            got.add((fr.group(1), to.group(1)))
        if re.search(r"crossFilteringBehavior: (?!oneDirection)", b):
            bad("양방향 필터 관계가 있다")
        if re.search(r"fromCardinality|toCardinality", b):
            bad("카디널리티 재정의가 있다(기본 다:1이어야 한다)")
    if got != RELS:
        bad(f"관계 {sorted(got)} != {sorted(RELS)}")
    for a, b in got:
        for x in (a, b):
            t, c = x.split(".")
            if (t, c) not in colset:
                bad(f"관계의 열 {x}가 모델에 없다")
    # 6. 보고서
    pages = {}
    pdir = os.path.join(rp, "definition", "pages")
    vnames = set()
    for p, (k, d) in kinds.items():
        rel = os.path.relpath(p, pbi).replace("\\", "/")
        if k == "page":
            if not NAME_RE.match(d.get("name", "")):
                bad(f"{rel}: 쪽 이름 형식")
            pages[d.get("name")] = d
            if os.path.basename(os.path.dirname(p)) != d.get("name"):
                bad(f"{rel}: 폴더 이름과 name이 다르다")
        if k == "visual":
            nm = d.get("name", "")
            if not NAME_RE.match(nm) or nm in vnames:
                bad(f"{rel}: 시각 요소 이름 형식·중복 {nm}")
            vnames.add(nm)
            if os.path.basename(os.path.dirname(p)) != nm:
                bad(f"{rel}: 폴더 이름과 name이 다르다")
            for ent, prop, kind in field_refs(d):
                if kind == "Column" and (ent, prop) not in colset:
                    bad(f"{rel}: 없는 열 {ent}.{prop}")
                if kind == "Measure" and allmeas.get(prop, (None,))[0] != ent:
                    bad(f"{rel}: 없는 측정값 {ent}.{prop}")
            qs = d.get("visual", {}).get("query", {}).get("queryState", {})
            for role in qs.values():
                for pr in role.get("projections", []):
                    ref = field_refs(pr["field"])
                    if ref and not pr["queryRef"].endswith(f"{ref[0][0]}.{ref[0][1]})") and pr["queryRef"] != f"{ref[0][0]}.{ref[0][1]}":
                        bad(f"{rel}: queryRef {pr['queryRef']}가 필드와 다르다")
    pm = [d for p, (k, d) in kinds.items() if k == "pages"]
    if not pm or any(n not in pages for n in pm[0].get("pageOrder", [])) or set(pm[0].get("pageOrder", [])) != set(pages):
        bad("pages.json pageOrder와 쪽 폴더가 다르다")
    if len(pages) < 2:
        bad(f"쪽 수 {len(pages)} < 2")
    # 1쪽·2쪽 필수 요소(이슈 표)
    def refs_in(page):
        out = set()
        for p, (k, d) in kinds.items():
            if k == "visual" and os.sep + page + os.sep in p:
                out |= {(e, pr) for e, pr, _ in field_refs(d)}
        return out
    p1, p2 = refs_in("op_summary"), refs_in("risk_detail")
    for need in [("Kpi", "KpiFillCurrent"), ("Kpi", "KpiInventoryAccuracy"), ("Kpi", "ReadinessCurrent"), ("Kpi", "ReadinessOnTime"),
                 ("EventStatus", "EventID"), ("LineStatus", "PartID"), ("DQ_Issues", "Severity"), ("DQ_Issues", "RuleID")]:
        if need not in p1:
            bad(f"1쪽에 {need} 없음")
    for need in [("LineStatus", "LineStatus"), ("LineStatus", "DataIncomplete"), ("Allocation", "AllocQty"),
                 ("Allocation", "Stage"), ("ResidualSupply", "ResidualQty"), ("DQ_Issues", "RowKey"), ("DQ_Issues", "Detail")]:
        if need not in p2:
            bad(f"2쪽에 {need} 없음")
    return v


def main(argv):
    here = os.path.dirname(os.path.abspath(__file__))
    pbi = argv[0] if argv else os.path.join(here, "..", "pbi")
    contract = argv[1] if len(argv) > 1 else os.path.join(here, "..", "docs", "P0_설계계약서.md")
    v = check(pbi, contract)
    for x in v:
        print("FAIL", x)
    print(f"위반 {len(v)}건")
    return 1 if v else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
