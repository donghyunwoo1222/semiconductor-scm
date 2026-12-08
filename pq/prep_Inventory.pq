// Inventory 준비 단계: 파싱 + 격리 사유(_E) 부여. 음수 보정·최신 스냅샷·합성 행은 stg_Inventory가 한다.
let
    Base = fn_Prep("Inventory", {
        [N = "PartID", K = "ID", R = true],
        [N = "CenterID", K = "ID", R = true],
        [N = "OnHandQty", K = "Int", R = true],
        [N = "ReserveQty", K = "Int", R = false],
        [N = "SnapshotDate", K = "Date", R = true]
    }, {"PartID", "CenterID", "SnapshotDate"}),
    Dups = fn_DupKeys(Base, {"PartID", "CenterID", "SnapshotDate"}),
    Out = fn_AddErr(Base, "DUP_PK", (r) => List.Contains(Dups, r[_K]), (r) => "키=" & r[_K])
in
    Out
