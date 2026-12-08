// Returns 준비 단계: 파싱 + 격리 사유(_E) 부여(PK 중복, Qty<=0, Passed인데 PassedDate 공란).
let
    Base = fn_Prep("Returns", {
        [N = "ReturnID", K = "ID", R = true],
        [N = "PartID", K = "ID", R = true],
        [N = "CenterID", K = "ID", R = true],
        [N = "Qty", K = "Int", R = true],
        [N = "DueDate", K = "Date", R = false],
        [N = "InspectionStatus", K = "Enum", R = true, A = {"Pending", "Passed", "Failed"}],
        [N = "PassedDate", K = "Date", R = false]
    }, {"ReturnID"}),
    Dups = fn_DupKeys(Base, {"ReturnID"}),
    E1 = fn_AddErr(Base, "DUP_PK", (r) => List.Contains(Dups, r[_K]), (r) => "ReturnID=" & r[_K]),
    E2 = fn_AddErr(E1, "QTY_LE_0", (r) => r[Qty] is number and r[Qty] <= 0, (r) => "Qty=" & Text.From(r[Qty], "en-US")),
    E3 = fn_AddErr(E2, "DATE_BLANK", (r) => r[InspectionStatus] = "Passed" and r[PassedDate] = null, (r) => "Passed인데 PassedDate 공란")
in
    E3
