// 표준 ResponseOptions. 파생 ETA 규칙은 Inbound와 같다(EtaSource=Given/Derived/빈 값).
let
    Ok = Table.SelectRows(prep_ResponseOptions, (r) => List.IsEmpty(r[_E])),
    canDerive = (r as record) as logical => r[ETA] = null and r[ShipDate] <> null and r[TransitDays] <> null and r[CustomsDays] <> null,
    Src = Table.AddColumn(Ok, "EtaSource", (r) => if r[ETA] <> null then "Given" else if canDerive(r) then "Derived" else null, type nullable text),
    Eta = Table.AddColumn(Src, "_eta", (r) => if canDerive(r) then Date.AddDays(r[ShipDate], r[TransitDays] + r[CustomsDays]) else r[ETA], type nullable date),
    Sts = Table.AddColumn(Eta, "_sts", (r) => if r[EtaSource] = "Derived" then "미확정" else r[EtaStatus], type nullable text),
    Drop = Table.RemoveColumns(Sts, {"ETA", "EtaStatus"}),
    Ren = Table.RenameColumns(Drop, {{"_eta", "ETA"}, {"_sts", "EtaStatus"}}),
    Cols = {"OptionID", "EventID", "PartID", "OptionType", "SourceCenterID", "Qty", "ETA", "EtaStatus", "ShipDate", "TransportMode", "Incoterm", "TransitDays", "CustomsDays", "AddCost", "RevisedNeedDate", "RevisedInstallDate", "ReceivedDate", "Owner", "ConfirmBy", "Status", "EtaSource"},
    Sel = Table.SelectColumns(Ren, Cols)
in
    Table.TransformColumnTypes(Sel, {{"OptionID", type text}, {"EventID", type text}, {"PartID", type text}, {"OptionType", type text}, {"SourceCenterID", type text}, {"Qty", Int64.Type}, {"ETA", type date}, {"EtaStatus", type text}, {"ShipDate", type date}, {"TransportMode", type text}, {"Incoterm", type text}, {"TransitDays", Int64.Type}, {"CustomsDays", Int64.Type}, {"AddCost", Int64.Type}, {"RevisedNeedDate", type date}, {"RevisedInstallDate", type date}, {"ReceivedDate", type date}, {"Owner", type text}, {"ConfirmBy", type text}, {"Status", type text}, {"EtaSource", type text}})
