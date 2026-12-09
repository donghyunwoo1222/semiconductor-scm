// ColumnMap(원천 열명 -> 표준 열명)과 ValueMap(원천 값 -> 표준 값)을 적용해 표준 열만 가진 표를 돌려준다.
// 필수 열이 원천에 없으면 전체 실패("필수 열 없음: <표>.<열>"). 선택 열이 없으면 null 열로 채운다(I02는 IngestNotes). 모두 빈 행은 버린다.
// 원천 헤더 맞춤(Trim·대소문자 무시)은 fn_MatchCols가 한다.
(TableName as text, Src as table, Cols as list, Req as list) as table =>
let
    isBlank = (x as any) as logical => x = null or (x is text and Text.Trim(x) = ""),
    clean = (t as table) as table =>
        Table.SelectRows(t, (r) => not List.AllTrue(List.Transform(Record.FieldValues(r), isBlank))),
    tname = Text.Upper(TableName, "en-US"),
    key = (x as any) as nullable text =>
        if x is text then Text.Upper(Text.Trim(x), "en-US")
        else if x is number then Number.ToText(x, "G", "en-US")
        else null,

    S1 = clean(Src),
    N = Table.RowCount(S1),
    Match = fn_MatchCols(TableName, Src, Cols),
    pick = (c as text) as list =>
        let h = Match{[Col = c]}[Header]
        in if h <> null then Table.Column(S1, h)
           else if List.Contains(Req, c) then error "필수 열 없음: " & TableName & "." & c
           else List.Repeat({null}, N),
    T0 = Table.FromColumns(List.Transform(Cols, pick), Cols),
    Trimmed = Table.TransformColumns(T0, List.Transform(Cols, (c) => {c, (x) => if x is text then Text.Trim(x) else x})),

    VM = Table.SelectRows(clean(Excel.CurrentWorkbook(){[Name = "ValueMap"]}[Content]), (r) => fn_Norm(r[TableName], "ID") = tname),
    mapFn = (c as text) as function =>
        let rows = Table.SelectRows(VM, (r) => fn_Norm(r[Column], "ID") = Text.Upper(c, "en-US"))
        in if Table.RowCount(rows) = 0 then (x) => x
           else (x) =>
               let k = key(x),
                   hit = if k = null then null else Table.SelectRows(rows, (r) => key(r[SourceValue]) = k)
               in if hit = null or Table.RowCount(hit) = 0 then x else fn_Norm(hit{0}[StandardValue], "Text"),
    Mapped = Table.TransformColumns(Trimmed, List.Transform(Cols, (c) => {c, mapFn(c)}))
in
    Mapped
