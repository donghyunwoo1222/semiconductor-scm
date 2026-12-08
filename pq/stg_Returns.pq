// 표준 Returns. 격리 사유가 없는 행만. InScope = CenterID가 Cfg[PrimaryCenter]인 행.
let
    PC = Cfg[PrimaryCenter],
    Ok = Table.SelectRows(prep_Returns, (r) => List.IsEmpty(r[_E])),
    Cols = Table.SelectColumns(Ok, {"ReturnID", "PartID", "CenterID", "Qty", "DueDate", "InspectionStatus", "PassedDate"}),
    T = Table.AddColumn(Cols, "InScope", (r) => if r[CenterID] = PC then "Y" else "N", type text)
in
    // Cfg(PrimaryCenter) 오류가 InScope 칸의 숨은 오류가 아니라 쿼리 전체 실패로 드러나게 한다.
    if PC <> null then
        Table.TransformColumnTypes(T, {{"ReturnID", type text}, {"PartID", type text}, {"CenterID", type text}, {"Qty", Int64.Type}, {"DueDate", type date}, {"InspectionStatus", type text}, {"PassedDate", type date}})
    else null
