// 표준 Events. 격리 사유가 없는 행만. InScope는 센터 열이 없어 항상 Y(#7 인터페이스 맞춤).
let
    Ok = Table.SelectRows(prep_Events, (r) => List.IsEmpty(r[_E])),
    Cols = Table.SelectColumns(Ok, {"EventID", "EventName", "InstallDate", "Status", "Priority"}),
    T = Table.AddColumn(Cols, "InScope", (r) => "Y", type text)
in
    Table.TransformColumnTypes(T, {{"EventID", type text}, {"EventName", type text}, {"InstallDate", type date}, {"Status", type text}, {"Priority", Int64.Type}})
