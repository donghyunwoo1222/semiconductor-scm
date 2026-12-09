// 줄별 DataIncomplete(계약서 5장 5, 6.4): LineStatus.DataIncomplete(수집 격리가 같은 자재에 있음)에, 상태 전이 위반 Q08(OptionTransition)이 걸린 (이벤트, 자재) 줄을 더한다.
// 격리된 Demand 행(Quarantine, TableName="Demand")이 있으면 같은 EventID 또는 같은 PartID의 줄도 Y(결정 4).
// Q04는 DataIncomplete를 바꾸지 않는다(6.4). LineStatus.pq는 #8 소관이라 수정하지 않고 이 표로 합친다.
let
    Bad = Table.Column(OptionTransition, "RowKey"),
    Keys = List.Buffer(List.Transform(Table.ToRecords(Table.SelectRows(stg_ResponseOptions, (o) => List.Contains(Bad, o[OptionID]))), (o) => o[EventID] & "/" & o[PartID])),
    QD = Table.SelectRows(Quarantine, (q) => q[TableName] = "Demand"),
    DEv = List.Buffer(List.RemoveNulls(Table.Column(QD, "EventID"))),
    DPt = List.Buffer(List.RemoveNulls(Table.Column(QD, "PartID"))),
    T = Table.AddColumn(LineStatus, "Inc", (l) => if l[DataIncomplete] = "Y" or List.Contains(Keys, l[EventID] & "/" & l[PartID]) or List.Contains(DEv, l[EventID]) or List.Contains(DPt, l[PartID]) then "Y" else "N", type text),
    Sel = Table.SelectColumns(T, {"DemandID", "EventID", "PartID", "Inc"})
in
    Table.RenameColumns(Sel, {{"Inc", "DataIncomplete"}})
