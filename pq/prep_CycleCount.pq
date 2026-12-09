// CycleCount 준비 단계: 파싱 + 격리 사유(_E) 부여(PK 중복). BookQty·CountQty는 0 허용.
let
    Base = fn_Prep("CycleCount", fn_Specs[CycleCount], {"CountID"}),
    Dups = fn_DupKeys(Base, {"CountID"}),
    Out = fn_AddErr(Base, "DUP_PK", (r) => List.Contains(Dups, r[_K]), (r) => "CountID=" & r[_K])
in
    Out
