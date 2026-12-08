// 표준 CycleCount. (PartID, CenterID)별 가장 늦은 CountDate 한 건에 IsLatest=Y(같은 날이면 CountID가 큰 쪽). InScope = 주창고 행.
let
    PC = Cfg[PrimaryCenter],
    Ok = Table.SelectRows(prep_CycleCount, (r) => List.IsEmpty(r[_E])),
    G = Table.Group(Ok, {"PartID", "CenterID"}, {{"Latest", (g) => let d = List.Max(g[CountDate]) in List.Max(Table.SelectRows(g, (x) => x[CountDate] = d)[CountID]), type text}}),
    LatestIds = Table.Column(G, "Latest"),
    Cols = Table.SelectColumns(Ok, {"CountID", "PartID", "CenterID", "CountDate", "BookQty", "CountQty"}),
    A = Table.AddColumn(Cols, "IsLatest", (r) => if List.Contains(LatestIds, r[CountID]) then "Y" else "N", type text),
    B = Table.AddColumn(A, "InScope", (r) => if r[CenterID] = PC then "Y" else "N", type text)
in
    // Cfg(PrimaryCenter) 오류가 InScope 칸의 숨은 오류가 아니라 쿼리 전체 실패로 드러나게 한다.
    if PC <> null then
        Table.TransformColumnTypes(B, {{"CountID", type text}, {"PartID", type text}, {"CenterID", type text}, {"CountDate", type date}, {"BookQty", Int64.Type}, {"CountQty", Int64.Type}})
    else null
