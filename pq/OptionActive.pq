// 대응안 활성 판정(계약서 6.2·6.6). Step: 활성 이벤트 → Q04 술어(이관 가능량) → 상태·이벤트·Q04 필터 → Q06 중복(OptionID 첫 건만 Y).
// Q06 계열: Transfer+Expedite를 한 계열, Reschedule을 다른 계열로 본다(계약서 6.3 "활성 안이 둘 이상이면 첫 건만").
let
    ActiveEvents = List.Buffer(Table.Column(Table.SelectRows(stg_Events, (e) => e[Status] = "Planned" or e[Status] = "Confirmed"), "EventID")),
    Inv = Table.Buffer(stg_Inventory),
    Opt = Table.Buffer(stg_ResponseOptions),
    // Step 1: Q04 술어. Transfer만 계산한다(모든 상태). 가능량 = 출발 센터 OnHand − Reserve − 자기 제외 같은 출발 센터·자재의 Selected·Shipped·Received Transfer 합.
    Held = {"Selected", "Shipped", "Received"},
    Transferable = (o as record) as nullable number =>
        let src = Table.SelectRows(Inv, (i) => i[PartID] = o[PartID] and i[CenterID] = o[SourceCenterID]),
            onHand = if Table.RowCount(src) = 0 then 0 else src{0}[OnHandQty],
            reserve = if Table.RowCount(src) = 0 then 0 else (src{0}[ReserveQty] ?? 0),
            others = Table.SelectRows(Opt, (x) => x[OptionType] = "Transfer" and x[OptionID] <> o[OptionID] and x[PartID] = o[PartID] and x[SourceCenterID] = o[SourceCenterID] and List.Contains(Held, x[Status])),
            used = List.Sum(Table.Column(others, "Qty")) ?? 0
        in onHand - reserve - used,
    T1 = Table.AddColumn(Opt, "TransferableQty", (o) => if o[OptionType] = "Transfer" then Transferable(o) else null, type nullable number),
    // Step 2: 후보 여부와 사유(STATUS → INACTIVE_EVENT → Q04). Reschedule의 활성 상태는 Selected뿐, Transfer/Expedite는 Selected·Shipped.
    okStatus = (o as record) as logical => if o[OptionType] = "Reschedule" then o[Status] = "Selected" else o[Status] = "Selected" or o[Status] = "Shipped",
    T2 = Table.AddColumn(T1, "_R0", (o) =>
        if not okStatus(o) then "STATUS"
        else if not List.Contains(ActiveEvents, o[EventID]) then "INACTIVE_EVENT"
        else if o[OptionType] = "Transfer" and o[Qty] > o[TransferableQty] then "Q04"
        else "", type text),
    T3 = Table.AddColumn(T2, "_F", (o) => if o[OptionType] = "Reschedule" then "R" else "S", type text),
    Cand = Table.Buffer(Table.SelectRows(T3, (o) => o[_R0] = "")),
    // Step 3: Q06. 같은 (EventID, PartID, 계열)의 후보 중 OptionID가 가장 작은 건만 Y.
    firstId = (o as record) as text => List.Min(Table.Column(Table.SelectRows(Cand, (c) => c[EventID] = o[EventID] and c[PartID] = o[PartID] and c[_F] = o[_F]), "OptionID")),
    T4 = Table.AddColumn(T3, "ExcludeReason", (o) => if o[_R0] <> "" then o[_R0] else if firstId(o) = o[OptionID] then "" else "Q06", type text),
    T5 = Table.AddColumn(T4, "IsActive", (o) => if o[ExcludeReason] = "" then "Y" else "N", type text),
    Out = Table.SelectColumns(T5, {"OptionID", "EventID", "PartID", "OptionType", "Qty", "ETA", "IsActive", "ExcludeReason", "TransferableQty"})
in
    Table.Sort(Out, {{"OptionID", Order.Ascending}})
