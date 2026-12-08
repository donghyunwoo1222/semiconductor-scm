// 자재별 현재 가용 재고 = Counted=Y 내역의 원천별 합(계약서 6.2).
let
    D = Table.SelectRows(AvailableNowDetail, (r) => r[Counted] = "Y"),
    parts = List.Sort(List.Distinct(Table.Column(AvailableNowDetail, "PartID"))),
    sum = (p as text, t as text) as number => List.Sum(Table.Column(Table.SelectRows(D, (r) => r[PartID] = p and r[SourceType] = t), "Qty")) ?? 0,
    T = Table.FromRows(List.Transform(parts, (p) =>
        let a = sum(p, "OnHand"), b = sum(p, "Inbound"), c = sum(p, "Option"), d = sum(p, "Return") in {p, a, b, c, d, a + b + c + d}),
        {"PartID", "OnHandQty", "InboundReceivedQty", "OptionReceivedQty", "ReturnPassedQty", "AvailableNow"})
in
    Table.TransformColumnTypes(T, {{"PartID", type text}, {"OnHandQty", Int64.Type}, {"InboundReceivedQty", Int64.Type}, {"OptionReceivedQty", Int64.Type}, {"ReturnPassedQty", Int64.Type}, {"AvailableNow", Int64.Type}})
