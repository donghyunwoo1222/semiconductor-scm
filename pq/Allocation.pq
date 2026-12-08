// 3단계 순차 배정(계약서 6.3). 수요 줄을 DemandSorted 순서로 세 번 훑고, 각 공급은 한 번만 소진한다.
// Step 1 재고(자재별 AvailableNow 누적 소진) → Step 2 대응안 전용(활성 Transfer/Expedite, min(안 수량, 부족분)) → Step 3 입고예정(Open 로트, ETA 순·공란 뒤).
// 행 형식: {PartID, DemandID, EventID, Stage, SupplyType, SupplyID, AllocQty, SupplyEta, OnTime}
// shortcut: 누적 소진을 List.Accumulate와 리스트 이어붙이기(&)로 구현 → 줄 수에 제곱으로 느려진다. 수천 줄 이상이면 #13에서 측정 후 Table.Buffer 기반으로 바꾼다.
let
    Policy = if Cfg[InboundPolicy] = "Sequential" then "Sequential" else error "InboundPolicy 미지원: " & Cfg[InboundPolicy],
    D = Table.ToRecords(DemandSorted),
    onTime = (eta as nullable date, need as date) as text => if eta = null then "Unknown" else if eta <= need then "Y" else "N",
    // Step 1: 재고. 줄 순서대로 자재별 남은 재고에서 min(Qty, 남은 재고)를 가져간다.
    Stock = Record.FromList(Table.Column(AvailableNow, "AvailableNow"), Table.Column(AvailableNow, "PartID")),
    S1 = List.Accumulate(D, [rem = Stock, rows = {}], (s, d) =>
        let left = Record.FieldOrDefault(s[rem], d[PartID], 0), a = List.Min({d[Qty], left})
        in if a <= 0 then s
           else [rem = s[rem] & Record.FromList({left - a}, {d[PartID]}), rows = s[rows] & {{d[PartID], d[DemandID], d[EventID], 1, "Stock", d[PartID], a, null, "Y"}}]),
    A1 = Record.FromList(List.Transform(S1[rows], (r) => r{6}), List.Transform(S1[rows], (r) => r{1})),
    // Step 2: 대응안 전용. 줄마다 활성 Transfer/Expedite 한 건(OptionActive가 Q04·Q06을 걸러 둠)을 부족분만큼.
    Act = Table.Buffer(Table.SelectRows(OptionActive, (o) => o[IsActive] = "Y" and o[OptionType] <> "Reschedule")),
    S2rows = List.RemoveNulls(List.Transform(D, (d) =>
        let o = Table.SelectRows(Act, (x) => x[EventID] = d[EventID] and x[PartID] = d[PartID]),
            short = d[Qty] - Record.FieldOrDefault(A1, d[DemandID], 0),
            a = if Table.RowCount(o) = 0 then 0 else List.Min({o{0}[Qty], short})
        in if a <= 0 then null else {d[PartID], d[DemandID], d[EventID], 2, "Option", o{0}[OptionID], a, o{0}[ETA], onTime(o{0}[ETA], d[EffectiveNeedDate])})),
    A2 = Record.FromList(List.Transform(S2rows, (r) => r{6}), List.Transform(S2rows, (r) => r{1})),
    // Step 3: 입고예정. Open·주창고 로트를 ETA 순(공란은 날짜 있는 로트 뒤, InboundID 순)으로, 로트 잔량은 줄을 넘어 누적 차감한다.
    Lots0 = Table.AddColumn(Table.SelectRows(stg_Inbound, (b) => b[Status] = "Open" and b[InScope] = "Y"), "_n", (b) => if b[ETA] = null then 1 else 0, Int64.Type),
    Lots = Table.Buffer(Table.Sort(Lots0, {{"_n", Order.Ascending}, {"ETA", Order.Ascending}, {"InboundID", Order.Ascending}})),
    S3 = List.Accumulate(D, [rem = [], rows = {}], (s, d) =>
        let need0 = d[Qty] - Record.FieldOrDefault(A1, d[DemandID], 0) - Record.FieldOrDefault(A2, d[DemandID], 0),
            mine = Table.ToRecords(Table.SelectRows(Lots, (b) => b[PartID] = d[PartID])),
            r = List.Accumulate(mine, [need = need0, rem = s[rem], rows = s[rows]], (t, b) =>
                let left = Record.FieldOrDefault(t[rem], b[InboundID], b[OpenQty]), a = List.Min({t[need], left})
                in if a <= 0 then t
                   else [need = t[need] - a, rem = t[rem] & Record.FromList({left - a}, {b[InboundID]}),
                         rows = t[rows] & {{d[PartID], d[DemandID], d[EventID], 3, "Inbound", b[InboundID], a, b[ETA], onTime(b[ETA], d[EffectiveNeedDate])}}])
        in [rem = r[rem], rows = r[rows]]),
    T = Table.FromRows(S1[rows] & S2rows & S3[rows], {"PartID", "DemandID", "EventID", "Stage", "SupplyType", "SupplyID", "AllocQty", "SupplyEta", "OnTime"})
in
    if Policy = "Sequential" then
        Table.TransformColumnTypes(T, {{"PartID", type text}, {"DemandID", type text}, {"EventID", type text}, {"Stage", Int64.Type}, {"SupplyType", type text}, {"SupplyID", type text}, {"AllocQty", Int64.Type}, {"SupplyEta", type date}, {"OnTime", type text}})
    else null
