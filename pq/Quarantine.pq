// Q08 격리 목록: 격리 사유(_E)가 있는 행마다 한 줄. Reason은 첫 사유 코드, Detail은 사유 전체("코드|설명; ...").
let
    Schema = type table [TableName = text, RowKey = nullable text, PartID = nullable text, EventID = nullable text, Reason = text, Detail = text],
    mk = (T as table, name as text) as table =>
        let
            Bad = Table.SelectRows(T, (r) => not List.IsEmpty(r[_E])),
            hasPart = Table.HasColumns(T, "PartID"),
            hasEvent = Table.HasColumns(T, "EventID"),
            rec = (r as record) as record => [
                TableName = name,
                RowKey = r[_K],
                PartID = if hasPart then Record.Field(r, "PartID") else null,
                EventID = if hasEvent then Record.Field(r, "EventID") else null,
                Reason = Text.BeforeDelimiter(r[_E]{0}, "|"),
                Detail = Text.Combine(r[_E], "; ")
            ]
        in Table.FromRecords(List.Transform(Table.ToRecords(Bad), rec), Schema),
    All = Table.Combine({
        mk(prep_Events, "Events"),
        mk(prep_Demand, "Demand"),
        mk(prep_Inventory, "Inventory"),
        mk(prep_Inbound, "Inbound"),
        mk(prep_Returns, "Returns"),
        mk(prep_CycleCount, "CycleCount"),
        mk(prep_ResponseOptions, "ResponseOptions")
    })
in
    All
