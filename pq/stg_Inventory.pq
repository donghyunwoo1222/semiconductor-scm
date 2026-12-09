// 표준 Inventory. (PartID, CenterID)별 최신 SnapshotDate 한 행, 음수 OnHand는 0으로 고치고 NegativeOnHand=Y,
// stg_Demand에 나온 PartID인데 주창고 행이 없으면 합성 행(IsSynthetic=Y). 다른 센터 행도 남긴다.
// SnapshotDate > AsOfDate인 행(미래 스냅샷)은 최신 선택에서 뺀다(결정 2, Q07은 DQ_Found가 낸다). 그래서 최신이 없어진 주창고 행은 합성 규칙(0, 기본 스냅샷일)을 따른다.
let
    PC = Cfg[PrimaryCenter],
    Def = Cfg[DefaultSnapshotDate],
    Asof = Cfg[AsOfDate],
    Ok = Table.SelectRows(prep_Inventory, (r) => List.IsEmpty(r[_E]) and r[SnapshotDate] <= Asof),
    Idx = Table.AddIndexColumn(Ok, "_i", 0, 1, Int64.Type),
    Sorted = Table.Buffer(Table.Sort(Idx, {{"SnapshotDate", Order.Descending}})),
    Latest = Table.Sort(Table.Distinct(Sorted, {"PartID", "CenterID"}), {{"_i", Order.Ascending}}),
    Flag = Table.AddColumn(Latest, "NegativeOnHand", (r) => if r[OnHandQty] < 0 then "Y" else "N", type text),
    Fixed = Table.TransformColumns(Flag, {{"OnHandQty", (x) => List.Max({0, x})}}),
    Real0 = Table.AddColumn(Fixed, "IsSynthetic", (r) => "N", type text),
    Cols = {"PartID", "CenterID", "OnHandQty", "ReserveQty", "SnapshotDate", "NegativeOnHand", "IsSynthetic"},
    Real = Table.SelectColumns(Real0, Cols),
    HavePrimary = Table.Column(Table.SelectRows(Real, (r) => r[CenterID] = PC), "PartID"),
    Missing = List.Select(List.Distinct(Table.Column(stg_Demand, "PartID")), (p) => not List.Contains(HavePrimary, p)),
    Syn = Table.FromRows(List.Transform(Missing, (p) => {p, PC, 0, 0, Def, "N", "Y"}), Cols),
    All = Table.Combine({Real, Syn})
in
    Table.TransformColumnTypes(All, {{"PartID", type text}, {"CenterID", type text}, {"OnHandQty", Int64.Type}, {"ReserveQty", Int64.Type}, {"SnapshotDate", type date}, {"NegativeOnHand", type text}, {"IsSynthetic", type text}})
