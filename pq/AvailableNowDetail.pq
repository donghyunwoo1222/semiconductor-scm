// 현재 가용 재고의 원천별 내역(계약서 6.2). 가산 항목은 SnapshotDate < 일자 ≤ AsOfDate 인 것만 Counted=Y.
// Step: 자재별 스냅샷일 → 원천 4종(OnHand·Inbound·Option·Return)을 같은 형식으로 → 일자 판정(Reason) → 합침.
let
    PC = Cfg[PrimaryCenter],
    Asof = Cfg[AsOfDate],
    Prim = Table.Buffer(Table.SelectRows(stg_Inventory, (i) => i[CenterID] = PC)),
    snap = (p as text) as date => let r = Table.SelectRows(Prim, (i) => i[PartID] = p) in if Table.RowCount(r) = 0 then Cfg[DefaultSnapshotDate] else r{0}[SnapshotDate],
    // 일자 판정: 빈 값 DATE_BLANK, AsOfDate 초과 FUTURE, SnapshotDate 이하 BEFORE_SNAPSHOT(이미 OnHand에 포함), 그 외 가산.
    why = (p as text, d as nullable date) as nullable text => if d = null then "DATE_BLANK" else if d > Asof then "FUTURE" else if d <= snap(p) then "BEFORE_SNAPSHOT" else null,
    Cols = {"PartID", "SourceType", "SourceID", "Qty", "DateUsed", "Counted", "Reason"},
    mk = (p, t, id, q, d, reason) => {p, t, id, q, d, if reason = null then "Y" else "N", reason},
    OnHand = List.Transform(Table.ToRecords(Prim), (i) => mk(i[PartID], "OnHand", i[CenterID], i[OnHandQty], i[SnapshotDate], null)),
    Inb = List.Transform(Table.ToRecords(Table.SelectRows(stg_Inbound, (b) => b[InScope] = "Y" and (b[ReceivedQty] ?? 0) > 0)),
        (b) => mk(b[PartID], "Inbound", b[InboundID], b[ReceivedQty], b[ReceivedDate], why(b[PartID], b[ReceivedDate]))),
    // 대응안: Received Transfer/Expedite. Q04 위반 이관은 풀에서 제외한다(날짜 사유가 없을 때).
    RecOpt = Table.SelectRows(stg_ResponseOptions, (o) => o[Status] = "Received" and o[OptionType] <> "Reschedule"),
    Tr = Record.FromList(Table.Column(OptionActive, "TransferableQty"), Table.Column(OptionActive, "OptionID")),
    Opt = List.Transform(Table.ToRecords(RecOpt), (o) =>
        mk(o[PartID], "Option", o[OptionID], o[Qty], o[ReceivedDate],
            why(o[PartID], o[ReceivedDate]) ?? (if o[OptionType] = "Transfer" and o[Qty] > Record.Field(Tr, o[OptionID]) then "Q04" else null))),
    Ret = List.Transform(Table.ToRecords(Table.SelectRows(stg_Returns, (r) => r[InScope] = "Y")),
        (r) => mk(r[PartID], "Return", r[ReturnID], r[Qty], r[PassedDate], if r[InspectionStatus] <> "Passed" then "NOT_PASSED" else why(r[PartID], r[PassedDate]))),
    T = Table.FromRows(OnHand & Inb & Opt & Ret, Cols)
in
    Table.TransformColumnTypes(T, {{"PartID", type text}, {"SourceType", type text}, {"SourceID", type text}, {"Qty", Int64.Type}, {"DateUsed", type date}, {"Counted", type text}, {"Reason", type text}})
