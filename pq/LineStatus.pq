// 줄별 확보 전망과 상태(계약서 6.4). DemandSorted 순서의 줄마다 Allocation에서 CurrentQty·OnTimeQty·MissingEtaQty를 집계한다.
// 줄 상태 ①정상(OnTime ≥ Qty) ②확인 필요(OnTime+MissingEta ≥ Qty) ③위험(필수) ④비필수 부족 를 순서대로 평가한다. DataIncomplete는 Quarantine의 같은 자재 공급 표 행으로 표시만 한다.
let
    A = Table.Buffer(Allocation),
    SupplyTables = {"Inventory", "Inbound", "Returns", "ResponseOptions"},
    QP = Table.Buffer(Table.SelectRows(Quarantine, (q) => List.Contains(SupplyTables, q[TableName]))),
    sumQty = (t as table) as number => List.Sum(Table.Column(t, "AllocQty")) ?? 0,
    // 정시 = Stage 1 + (Stage 2·3 중 ETA가 있고 유효 필요일 이내, 당일 포함). ETA 공란은 정시로 세지 않는다.
    mk = (d as record) as record =>
        let mine = Table.SelectRows(A, (a) => a[DemandID] = d[DemandID]),
            late = Table.SelectRows(mine, (a) => a[Stage] <> 1),
            cur = sumQty(Table.SelectRows(mine, (a) => a[Stage] = 1)),
            onT = cur + sumQty(Table.SelectRows(late, (a) => a[SupplyEta] <> null and a[SupplyEta] <= d[EffectiveNeedDate])),
            miss = sumQty(Table.SelectRows(late, (a) => a[SupplyEta] = null)),
            st = if onT >= d[Qty] then "정상" else if onT + miss >= d[Qty] then "확인 필요" else if d[IsRequired] = "Y" then "위험" else "비필수 부족",
            inc = if Table.RowCount(Table.SelectRows(QP, (q) => q[PartID] = d[PartID])) > 0 then "Y" else "N"
        in [DemandID = d[DemandID], EventID = d[EventID], PartID = d[PartID], Qty = d[Qty], EffectiveNeedDate = d[EffectiveNeedDate],
            CurrentQty = cur, OnTimeQty = onT, MissingEtaQty = miss, FillCurrent = cur / d[Qty], FillOnTime = onT / d[Qty], LineStatus = st, DataIncomplete = inc],
    Schema = type table [DemandID = text, EventID = text, PartID = text, Qty = Int64.Type, EffectiveNeedDate = date, CurrentQty = Int64.Type, OnTimeQty = Int64.Type, MissingEtaQty = Int64.Type, FillCurrent = number, FillOnTime = number, LineStatus = text, DataIncomplete = text]
in
    Table.FromRecords(List.Transform(Table.ToRecords(DemandSorted), mk), Schema)
