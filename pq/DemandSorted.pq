// 수요 정렬(계약서 6.1). Step: Planned·Confirmed 이벤트의 줄만 → 활성 Reschedule로 유효 필요일 → 정렬 키(Priority null은 방향과 무관하게 맨 뒤) → 4단 정렬 → SortRank.
let
    Ev = Table.SelectRows(stg_Events, (e) => e[Status] = "Planned" or e[Status] = "Confirmed"),
    J = Table.NestedJoin(stg_Demand, {"EventID"}, Ev, {"EventID"}, "_ev", JoinKind.Inner),
    J2 = Table.AddColumn(J, "Priority", (r) => r[_ev]{0}[Priority], Int64.Type),
    // 활성 Reschedule은 (이벤트, 자재)당 최대 1건(OptionActive가 Q06으로 걸러 둠). RevisedNeedDate는 stg_ResponseOptions에서 읽는다.
    Resch = Table.Buffer(Table.SelectRows(OptionActive, (o) => o[OptionType] = "Reschedule" and o[IsActive] = "Y")),
    RO = Table.Buffer(stg_ResponseOptions),
    revised = (r as record) as nullable date =>
        let ids = Table.SelectRows(Resch, (o) => o[EventID] = r[EventID] and o[PartID] = r[PartID])
        in if Table.RowCount(ids) = 0 then null else Table.SelectRows(RO, (x) => x[OptionID] = ids{0}[OptionID]){0}[RevisedNeedDate],
    J3 = Table.AddColumn(J2, "EffectiveNeedDate", (r) => revised(r) ?? r[NeedDate], type date),
    Desc = Cfg[PriorityOrder] = "Desc",
    K1 = Table.AddColumn(J3, "_pn", (r) => if r[Priority] = null then 1 else 0, Int64.Type),
    K2 = Table.AddColumn(K1, "_pv", (r) => if r[Priority] = null then 0 else if Desc then -r[Priority] else r[Priority], Int64.Type),
    S = Table.Sort(K2, {{"EffectiveNeedDate", Order.Ascending}, {"_pn", Order.Ascending}, {"_pv", Order.Ascending}, {"EventID", Order.Ascending}, {"DemandID", Order.Ascending}}),
    R = Table.AddIndexColumn(S, "SortRank", 1, 1, Int64.Type),
    Out = Table.SelectColumns(R, {"DemandID", "EventID", "PartID", "Qty", "IsRequired", "Priority", "EffectiveNeedDate", "SortRank"})
in
    Table.TransformColumnTypes(Out, {{"DemandID", type text}, {"EventID", type text}, {"PartID", type text}, {"Qty", Int64.Type}, {"IsRequired", type text}, {"Priority", Int64.Type}, {"EffectiveNeedDate", type date}, {"SortRank", Int64.Type}})
