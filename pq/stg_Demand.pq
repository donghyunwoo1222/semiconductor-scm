// 표준 Demand. 격리 사유가 없는 행만. Demand는 전부 주창고 수요라 InScope=Y.
let
    Ok = Table.SelectRows(prep_Demand, (r) => List.IsEmpty(r[_E])),
    Cols = Table.SelectColumns(Ok, {"DemandID", "EventID", "PartID", "Qty", "NeedDate", "IsRequired"}),
    T = Table.AddColumn(Cols, "InScope", (r) => "Y", type text)
in
    Table.TransformColumnTypes(T, {{"DemandID", type text}, {"EventID", type text}, {"PartID", type text}, {"Qty", Int64.Type}, {"NeedDate", type date}, {"IsRequired", type text}})
