// Events 준비 단계: 파싱 + 격리 사유(_E) 부여. stg_Events와 Quarantine이 함께 쓴다.
let
    Base = fn_Prep("Events", {
        [N = "EventID", K = "ID", R = true],
        [N = "EventName", K = "Text", R = false],
        [N = "InstallDate", K = "Date", R = true],
        [N = "Status", K = "Enum", R = true, A = {"Planned", "Confirmed", "Done", "Cancelled"}],
        [N = "Priority", K = "Int", R = false, C = "BAD_PRIORITY"]
    }, {"EventID"}),
    Dups = fn_DupKeys(Base, {"EventID"}),
    Out = fn_AddErr(Base, "DUP_PK", (r) => List.Contains(Dups, r[_K]), (r) => "EventID=" & r[_K])
in
    Out
