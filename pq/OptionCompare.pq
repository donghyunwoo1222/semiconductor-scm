// 결과 표 OptionCompare(계약서 7장): OptionBase(6.5)의 열 10개 + 6.7 열 ShipBy, LowestCost.
// ShipBy = Transfer/Expedite이고 운송일·통관일이 모두 있으면 유효 필요일(OptionBase, 줄 없으면 null) − 운송일 − 통관일, 아니면 빈 값.
// LowestCost: 부족분 > 0인 (이벤트, 자재) 묶음에서 CoversShortfall=Y·TotalCost 있음·Status Proposed/Selected/Shipped·DQ_Issues에 Q04/Q08 없음인 안 중
// TotalCost ↑ → DelayDays ↑ → OptionID ↑ 첫 건만 "Y"(6.5 동률 규칙과 같음), 나머지는 빈 문자열.
let
    B = Table.Buffer(OptionBase),
    Bad = List.Buffer(Table.Column(Table.SelectRows(DQ_Issues, (q) => (q[RuleID] = "Q04" or q[RuleID] = "Q08") and q[TableName] = "ResponseOptions"), "RowKey")),
    Cand = Table.Buffer(Table.SelectRows(B, (o) => o[ShortfallQty] <> null and o[ShortfallQty] > 0 and o[CoversShortfall] = "Y" and o[TotalCost] <> null
        and List.Contains({"Proposed", "Selected", "Shipped"}, o[Status]) and not List.Contains(Bad, o[OptionID]))),
    best = (e as text, p as text) as text =>
        Table.First(Table.Sort(Table.SelectRows(Cand, (c) => c[EventID] = e and c[PartID] = p), {{"TotalCost", Order.Ascending}, {"DelayDays", Order.Ascending}, {"OptionID", Order.Ascending}}))[OptionID],
    CandIds = List.Buffer(Table.Column(Cand, "OptionID")),
    T1 = Table.AddColumn(B, "ShipBy", (o) => if o[OptionType] <> "Reschedule" and o[EffectiveNeedDate] <> null and o[TransitDays] <> null and o[CustomsDays] <> null
        then Date.AddDays(o[EffectiveNeedDate], -(o[TransitDays] + o[CustomsDays])) else null, type nullable date),
    T2 = Table.AddColumn(T1, "LowestCost", (o) => if List.Contains(CandIds, o[OptionID]) and best(o[EventID], o[PartID]) = o[OptionID] then "Y" else "", type text)
in
    Table.SelectColumns(T2, {"OptionID", "EventID", "PartID", "OptionType", "CoversShortfall", "DelayDays", "MarginDays", "AddCost", "TotalCost", "Badge", "ShipBy", "LowestCost"})
