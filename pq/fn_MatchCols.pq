// 표준 열 목록(Cols)마다 원천 표(Src)에서 실제 헤더를 찾아 {Col, Mapped, Header} 표로 돌려준다(계약서 7장 결정 7).
// Mapped = ColumnMap이 정한 원천 열명(없으면 표준 열명), Header = 원천에서 Trim·대소문자 무시로 맞은 실제 헤더(없으면 null).
// fn_ApplyMaps(열 고르기)와 IngestNotes(I02: 선택 열이 원천에 없음)가 같이 쓰므로 맞춤 규칙은 여기에만 둔다.
(TableName as text, Src as table, Cols as list) as table =>
let
    isBlank = (x as any) as logical => x = null or (x is text and Text.Trim(x) = ""),
    tname = Text.Upper(TableName, "en-US"),
    up = (x as text) as text => Text.Upper(Text.Trim(x), "en-US"),
    CM = Table.SelectRows(
        Table.SelectRows(Excel.CurrentWorkbook(){[Name = "ColumnMap"]}[Content], (r) => not List.AllTrue(List.Transform(Record.FieldValues(r), isBlank))),
        (r) => fn_Norm(r[TableName], "ID") = tname),
    srcOf = (c as text) as nullable text =>
        let hit = Table.SelectRows(CM, (r) => fn_Norm(r[StandardColumn], "ID") = Text.Upper(c, "en-US"))
        in if Table.RowCount(hit) = 0 then c else fn_Norm(hit{0}[SourceColumn], "Text"),
    Names = Table.ColumnNames(Src),
    find = (s as nullable text) as nullable text => if s = null then null else List.First(List.Select(Names, (h) => up(h) = up(s)))
in
    Table.FromRows(List.Transform(Cols, (c) => let s = srcOf(c) in {c, s, find(s)}), type table [Col = text, Mapped = nullable text, Header = nullable text])
