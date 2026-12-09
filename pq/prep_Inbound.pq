// Inbound 준비 단계: 파싱 + 격리 사유(_E) 부여(PK 중복, Received의 ReceivedDate 공란·ReceivedQty 공란/0, Open인데 ReceivedQty>0이고 ReceivedDate 공란. 계약서 8장 Q08).
// OpenQty·ReceivedQty는 입고 열이라 Qty<=0 검사에서 제외(계약서 5장).
let
    Base = fn_Prep("Inbound", fn_Specs[Inbound], {"InboundID"}),
    Dups = fn_DupKeys(Base, {"InboundID"}),
    E1 = fn_AddErr(Base, "DUP_PK", (r) => List.Contains(Dups, r[_K]), (r) => "InboundID=" & r[_K]),
    E2 = fn_AddErr(E1, "DATE_BLANK", (r) => r[Status] = "Received" and r[ReceivedDate] = null, (r) => "Received인데 ReceivedDate 공란"),
    E3 = fn_AddErr(E2, "QTY_BLANK", (r) => r[Status] = "Received" and (r[ReceivedQty] = null or r[ReceivedQty] = 0), (r) => "Received인데 ReceivedQty 공란 또는 0"),
    E4 = fn_AddErr(E3, "DATE_BLANK", (r) => r[Status] = "Open" and r[ReceivedQty] is number and r[ReceivedQty] > 0 and r[ReceivedDate] = null, (r) => "Open인데 ReceivedQty=" & Text.From(r[ReceivedQty], "en-US") & ", ReceivedDate 공란")
in
    E4
