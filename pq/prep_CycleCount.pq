// CycleCount 준비 단계: 파싱 + 격리 사유(_E) 부여(PK 중복). BookQty·CountQty는 0 허용.
let
    Base = fn_Prep("CycleCount", {
        [N = "CountID", K = "ID", R = true],
        [N = "PartID", K = "ID", R = true],
        [N = "CenterID", K = "ID", R = true],
        [N = "CountDate", K = "Date", R = true],
        [N = "BookQty", K = "Int", R = true],
        [N = "CountQty", K = "Int", R = true]
    }, {"CountID"}),
    Dups = fn_DupKeys(Base, {"CountID"}),
    Out = fn_AddErr(Base, "DUP_PK", (r) => List.Contains(Dups, r[_K]), (r) => "CountID=" & r[_K])
in
    Out
