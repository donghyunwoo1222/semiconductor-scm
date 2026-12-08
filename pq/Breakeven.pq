// 손익분기(계약서 6.5). 같은 (EventID, PartID)에서 CoversShortfall=Y이고 총비용을 낼 수 있는 안의 모든 쌍.
// i = AddCost 낮은 쪽(동률이면 OptionID 오름차순), j = 높은 쪽. PerDay = (AddCost_j − AddCost_i) ÷ (DelayDays_i − DelayDays_j), 분모 0 또는 결과 ≤ 0이면 PerDay 빈 값 + "교차 없음, 우세안 = ...".
// 우세안 = 총비용 낮은 쪽 → 지연일 적은 쪽 → OptionID 순. PerDay는 소수 둘째 자리(0.5는 올림).
let
    B = Table.Buffer(Table.SelectRows(OptionBase, (o) => o[CoversShortfall] = "Y" and o[TotalCost] <> null)),
    Groups = Table.ToRecords(Table.Distinct(Table.SelectColumns(B, {"EventID", "PartID"}))),
    pairOf = (a as record, b as record) as record =>
        let lowFirst = a[AddCost] < b[AddCost] or (a[AddCost] = b[AddCost] and a[OptionID] < b[OptionID]),
            i = if lowFirst then a else b,
            j = if lowFirst then b else a,
            den = i[DelayDays] - j[DelayDays],
            per = if den = 0 then null else (j[AddCost] - i[AddCost]) / den,
            cross = per <> null and per > 0,
            dom = List.First(Table.ToRecords(Table.Sort(Table.FromRecords({a, b}), {{"TotalCost", Order.Ascending}, {"DelayDays", Order.Ascending}, {"OptionID", Order.Ascending}})))[OptionID]
        in [OptionLow = i[OptionID], OptionHigh = j[OptionID], PerDay = if cross then Number.Round(per, 2, RoundingMode.AwayFromZero) else null,
            Note = if cross then null else "교차 없음, 우세안 = " & dom],
    pairs = (g as record) as list =>
        let rs = Table.ToRecords(Table.Sort(Table.SelectRows(B, (o) => o[EventID] = g[EventID] and o[PartID] = g[PartID]), {{"OptionID", Order.Ascending}}))
        in List.Combine(List.Transform(List.Positions(rs), (x) => List.Transform(List.Select(List.Positions(rs), (y) => y > x), (y) => pairOf(rs{x}, rs{y})))),
    Schema = type table [OptionLow = text, OptionHigh = text, PerDay = nullable number, Note = nullable text]
in
    Table.Sort(Table.FromRecords(List.Combine(List.Transform(Groups, pairs)), Schema), {{"OptionLow", Order.Ascending}, {"OptionHigh", Order.Ascending}})
