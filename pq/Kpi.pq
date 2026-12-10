// KPI(계약서 3·6.4). Scope는 ALL 또는 PartID(이슈 #8 제안, 계약서에 값 목록 없음). 분모 0·자료 없음은 Value null.
// KpiFillCurrent = ΣCurrentQty ÷ ΣQty. KpiInventoryAccuracy = 최신 실사(IsLatest=Y, 주창고) 중 |BookQty − CountQty| ≤ Cfg[ToleranceQty]인 품목 ÷ 실사 품목.
let
    L = Table.Buffer(LineStatus),
    C = Table.Buffer(Table.SelectRows(stg_CycleCount, (c) => c[IsLatest] = "Y" and c[InScope] = "Y")),
    fill = (t as table) as nullable number => let q = List.Sum(Table.Column(t, "Qty")) ?? 0 in if q = 0 then null else (List.Sum(Table.Column(t, "CurrentQty")) ?? 0) / q,
    acc = (t as table) as nullable number =>
        let n = Table.RowCount(t) in if n = 0 then null else Table.RowCount(Table.SelectRows(t, (c) => Number.Abs(c[BookQty] - c[CountQty]) <= Cfg[ToleranceQty])) / n,
    FP = List.Sort(List.Distinct(Table.Column(L, "PartID"))),  // 결정 A1: 유효 수요 줄이 있는 자재만(없으면 판단 대상 없음 → 행 없음)
    AP = List.Sort(List.Distinct(Table.Column(C, "PartID"))),
    Rows = {{"KpiFillCurrent", "ALL", fill(L)}}
        & List.Transform(FP, (p) => {"KpiFillCurrent", p, fill(Table.SelectRows(L, (r) => r[PartID] = p))})
        & {{"KpiInventoryAccuracy", "ALL", acc(C)}}
        & List.Transform(AP, (p) => {"KpiInventoryAccuracy", p, acc(Table.SelectRows(C, (c) => c[PartID] = p))})
in
    Table.FromRows(Rows, type table [Metric = text, Scope = text, Value = nullable number])
