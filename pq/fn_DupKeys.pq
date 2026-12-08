// 키 열 조합이 2행 이상 나오는 키(글자, '|'로 이음) 목록. 키 열 중 null이 있는 행은 세지 않는다.
(T as table, KeyCols as list) as list =>
let
    kt = (x as any) as text =>
        if x = null then "" else if x is date then Date.ToText(x, [Format = "yyyy-MM-dd", Culture = "en-US"]) else Text.From(x, "en-US"),
    Full = Table.SelectRows(T, (r) => List.NonNullCount(List.Transform(KeyCols, (k) => Record.Field(r, k))) = List.Count(KeyCols)),
    Keyed = Table.AddColumn(Full, "_dk", (r) => Text.Combine(List.Transform(KeyCols, (k) => kt(Record.Field(r, k))), "|"), type text),
    G = Table.Group(Keyed, {"_dk"}, {{"n", (g) => Table.RowCount(g), Int64.Type}})
in
    Table.Column(Table.SelectRows(G, (r) => r[n] > 1), "_dk")
