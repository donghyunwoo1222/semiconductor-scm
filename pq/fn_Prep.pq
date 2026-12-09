// 표 하나를 읽어 ColumnMap·ValueMap 적용 -> Trim -> 정규화 -> 타입 파싱까지 한다. 격리는 하지 않고 행마다 오류 목록 _E와 키 _K를 붙인다.
// Spec: 열 정의 목록 [N=열명, K="ID"|"Text"|"Date"|"Int"|"Enum", R=필수 여부, A=허용 값(Enum), C=파싱 실패 코드(기본 FORMAT)]
(TableName as text, Spec as list, Keys as list) as table =>
let
    kt = (x as any) as text =>
        if x = null then "" else if x is date then Date.ToText(x, [Format = "yyyy-MM-dd", Culture = "en-US"]) else Text.From(x, "en-US"),
    cell = (v as any, c as record) as record =>
        let
            blank = v = null or (v is text and Text.Trim(v) = ""),
            code = if Record.HasFields(c, "C") then c[C] else "FORMAT",
            shown = if v = null then "" else Text.From(v, "en-US")
        in
            if blank then [V = null, E = if c[R] then "BLANK_REQUIRED|" & c[N] else null]
            else if c[K] = "ID" then [V = fn_Norm(v, "ID"), E = null]
            else if c[K] = "Text" then [V = fn_Norm(v, "Text"), E = null]
            else if c[K] = "Enum" then
                let u = fn_Norm(v, "ID"),
                    hit = List.First(List.Select(c[A], (a) => Text.Upper(a, "en-US") = u))
                in if hit <> null then [V = hit, E = null]
                   else [V = fn_Norm(v, "Text"), E = "UNMAPPED|" & c[N] & "=" & shown]
            else
                let p = try (if c[K] = "Date" then fn_ParseDate(v) else fn_ParseInt(v))
                in if p[HasError] then [V = shown, E = code & "|" & c[N] & "=" & shown]
                   else [V = p[Value], E = null],

    Src = Excel.CurrentWorkbook(){[Name = TableName]}[Content],
    Names = List.Transform(Spec, (c) => c[N]),
    Req = List.Transform(List.Select(Spec, (c) => c[R] or (Record.HasFields(c, "Q") and c[Q])), (c) => c[N]),
    Mapped = fn_ApplyMaps(TableName, Src, Names, Req),
    Cells = Table.TransformColumns(Mapped, List.Transform(Spec, (c) => {c[N], (v) => cell(v, c)})),
    WithE = Table.AddColumn(Cells, "_E", (r) => List.RemoveNulls(List.Transform(Spec, (c) => Record.Field(r, c[N])[E]))),
    Vals = Table.TransformColumns(WithE, List.Transform(Spec, (c) => {c[N], (x) => x[V]})),
    WithK = Table.AddColumn(Vals, "_K", (r) => Text.Combine(List.Transform(Keys, (k) => kt(Record.Field(r, k))), "|"), type text)
in
    WithK
