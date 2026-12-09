// Settings 표를 키로 조회해 타입을 바꾼 레코드. 키 누락·중복·값 없음·형식 오류는 전체 실패.
let
    S0 = fn_ApplyMaps("Settings", Excel.CurrentWorkbook(){[Name = "Settings"]}[Content], List.Transform(fn_Specs[Settings], (c) => c[N]), List.Transform(List.Select(fn_Specs[Settings], (c) => c[R]), (c) => c[N])),
    S = Table.TransformColumns(S0, {{"Key", (k) => fn_Norm(k, "Text")}}),
    val = (k as text) as any =>
        let rows = Table.SelectRows(S, (r) => r[Key] = k)
        in if Table.RowCount(rows) = 0 then error "Settings 키 없음: " & k
           else if Table.RowCount(rows) > 1 then error "Settings 키 중복: " & k
           else if rows{0}[Value] = null or rows{0}[Value] = "" then error "Settings 값 없음: " & k
           else rows{0}[Value],
    typed = (k as text, f as function) as any =>
        let raw = val(k)
        in if raw = null then null  // raw를 try 밖에서 먼저 평가해 "키 없음" 같은 오류가 그대로 드러나게 한다
           else (let r = try f(raw) in if r[HasError] then error "Settings 형식 오류: " & k else r[Value]),
    num = (x as any) as number => if x is number then x else Number.FromText(Text.Trim(Text.From(x, "en-US")), "en-US"),
    order = (x as any) as text =>
        let u = fn_Norm(x, "ID")
        in if u = "ASC" then "Asc" else if u = "DESC" then "Desc" else error "PriorityOrder는 Asc 또는 Desc",
    Rec = [
        AsOfDate = typed("AsOfDate", fn_ParseDate),
        PrimaryCenter = typed("PrimaryCenter", (x) => fn_Norm(x, "ID")),
        PriorityOrder = typed("PriorityOrder", order),
        BufferDays = typed("BufferDays", fn_ParseInt),
        DelayCostPerDay = typed("DelayCostPerDay", num),
        CostUnit = typed("CostUnit", (x) => fn_Norm(x, "Text")),
        ToleranceQty = typed("ToleranceQty", fn_ParseInt),
        InboundPolicy = typed("InboundPolicy", (x) => fn_Norm(x, "Text")),
        DefaultSnapshotDate = typed("DefaultSnapshotDate", fn_ParseDate)
    ],
    // 필드는 읽을 때까지 계산되지 않으므로, 값을 하나씩 비교해 모든 키 오류가 Cfg 전체 실패로 드러나게 한다.
    Forced = List.Count(List.Select(Record.FieldValues(Rec), (x) => x <> null))
in
    if Forced >= 0 then Rec else Rec
