// 수집 단계 정보(계약서 8장 I02): 선택 열(5장에서 `*`가 아닌 열)이 원천에 통째로 없거나 ColumnMap이 가리킨 원천 열이 헤더에 없으면 열마다 한 행.
// 형식은 DQ_Found와 같다(RuleID, TableName, RowKey, Detail). RowKey = <표>.<열>. 선택 열 목록은 fn_Specs, 헤더 맞춤은 fn_MatchCols가 한다.
// 필수 열이 없으면 fn_ApplyMaps가 전체 실패시키므로 여기서는 선택 열만 본다.
let
    one = (t as text) as list =>
        let Opt = List.Transform(List.Select(Record.Field(fn_Specs, t), (c) => not c[R] and not Record.HasFields(c, "Q")), (c) => c[N]),
            M = fn_MatchCols(t, Excel.CurrentWorkbook(){[Name = t]}[Content], Opt)
        in List.Transform(Table.ToRecords(Table.SelectRows(M, (m) => m[Header] = null)),
               (m) => {"I02", t, t & "." & m[Col], "선택 열 없음(null로 채움): 원천 열 " & (m[Mapped] ?? m[Col])}),
    Rows = List.Combine(List.Transform(Record.FieldNames(fn_Specs), one))
in
    Table.FromRows(Rows, type table [RuleID = text, TableName = text, RowKey = text, Detail = text])
