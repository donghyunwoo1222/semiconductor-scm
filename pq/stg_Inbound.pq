// 표준 Inbound. ETA가 공란이고 ShipDate·TransitDays·CustomsDays가 모두 있으면 ETA를 채우고 EtaSource=Derived, EtaStatus=미확정.
// InScope = CenterID가 Cfg[PrimaryCenter]인 행.
let
    PC = Cfg[PrimaryCenter],
    Ok = Table.SelectRows(prep_Inbound, (r) => List.IsEmpty(r[_E])),
    canDerive = (r as record) as logical => r[ETA] = null and r[ShipDate] <> null and r[TransitDays] <> null and r[CustomsDays] <> null,
    Src = Table.AddColumn(Ok, "EtaSource", (r) => if r[ETA] <> null then "Given" else if canDerive(r) then "Derived" else null, type nullable text),
    Eta = Table.AddColumn(Src, "_eta", (r) => if canDerive(r) then Date.AddDays(r[ShipDate], r[TransitDays] + r[CustomsDays]) else r[ETA], type nullable date),
    Sts = Table.AddColumn(Eta, "_sts", (r) => if r[EtaSource] = "Derived" then "미확정" else r[EtaStatus], type nullable text),
    Drop = Table.RemoveColumns(Sts, {"ETA", "EtaStatus"}),
    Ren = Table.RenameColumns(Drop, {{"_eta", "ETA"}, {"_sts", "EtaStatus"}}),
    Scope = Table.AddColumn(Ren, "InScope", (r) => if r[CenterID] = PC then "Y" else "N", type text),
    Cols = {"InboundID", "PartID", "CenterID", "OpenQty", "ReceivedQty", "ETA", "EtaStatus", "Status", "ReceivedDate", "TransportMode", "Incoterm", "TransitDays", "CustomsDays", "ShipDate", "EtaSource", "InScope"},
    Sel = Table.SelectColumns(Scope, Cols)
in
    // Cfg(PrimaryCenter) 오류가 InScope 칸의 숨은 오류가 아니라 쿼리 전체 실패로 드러나게 한다.
    if PC <> null then
        Table.TransformColumnTypes(Sel, {{"InboundID", type text}, {"PartID", type text}, {"CenterID", type text}, {"OpenQty", Int64.Type}, {"ReceivedQty", Int64.Type}, {"ETA", type date}, {"EtaStatus", type text}, {"Status", type text}, {"ReceivedDate", type date}, {"TransportMode", type text}, {"Incoterm", type text}, {"TransitDays", Int64.Type}, {"CustomsDays", Int64.Type}, {"ShipDate", type date}, {"EtaSource", type text}, {"InScope", type text}})
    else null
