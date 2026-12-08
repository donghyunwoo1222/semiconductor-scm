// 잔여 공급(계약서 6.3·7). 공급 행 = Stock(자재별 AvailableNow) + Inbound(Open·주창고 로트) + Option(활성 Transfer/Expedite).
// ResidualQty = TotalQty − AllocatedQty(Allocation의 같은 SupplyType·SupplyID 합).
let
    A = Table.Buffer(Allocation),
    S = List.Transform(Table.ToRecords(AvailableNow), (r) => {"Stock", r[PartID], r[PartID], r[AvailableNow]}),
    I = List.Transform(Table.ToRecords(Table.SelectRows(stg_Inbound, (b) => b[Status] = "Open" and b[InScope] = "Y")), (b) => {"Inbound", b[InboundID], b[PartID], b[OpenQty]}),
    O = List.Transform(Table.ToRecords(Table.SelectRows(OptionActive, (o) => o[IsActive] = "Y" and o[OptionType] <> "Reschedule")), (o) => {"Option", o[OptionID], o[PartID], o[Qty]}),
    alloc = (t as text, id as text) as number => List.Sum(Table.Column(Table.SelectRows(A, (a) => a[SupplyType] = t and a[SupplyID] = id), "AllocQty")) ?? 0,
    R = List.Transform(S & I & O, (x) => {x{0}, x{1}, x{2}, x{3}, alloc(x{0}, x{1}), x{3} - alloc(x{0}, x{1})}),
    T = Table.FromRows(R, {"SupplyType", "SupplyID", "PartID", "TotalQty", "AllocatedQty", "ResidualQty"})
in
    Table.Sort(Table.TransformColumnTypes(T, {{"SupplyType", type text}, {"SupplyID", type text}, {"PartID", type text}, {"TotalQty", Int64.Type}, {"AllocatedQty", Int64.Type}, {"ResidualQty", Int64.Type}}), {{"SupplyType", Order.Ascending}, {"SupplyID", Order.Ascending}})
