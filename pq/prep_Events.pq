// Events 준비 단계: 파싱 + 격리 사유(_E) 부여. stg_Events와 Quarantine이 함께 쓴다.
let
    Base = fn_Prep("Events", fn_Specs[Events], {"EventID"}),
    Dups = fn_DupKeys(Base, {"EventID"}),
    Out = fn_AddErr(Base, "DUP_PK", (r) => List.Contains(Dups, r[_K]), (r) => "EventID=" & r[_K])
in
    Out
