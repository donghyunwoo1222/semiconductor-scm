// Inbound 준비 단계: 파싱 + 격리 사유(_E) 부여(PK 중복, Received의 ReceivedDate 공란·ReceivedQty 공란/0, Open인데 ReceivedQty>0이고 ReceivedDate 공란. 계약서 8장 Q08).
// OpenQty·ReceivedQty는 입고 열이라 Qty<=0 검사에서 제외(계약서 5장).
let
    Base = fn_Prep("Inbound", {
        [N = "InboundID", K = "ID", R = true],
        [N = "PartID", K = "ID", R = true],
        [N = "CenterID", K = "ID", R = true],
        [N = "OpenQty", K = "Int", R = true],
        [N = "ReceivedQty", K = "Int", R = false],
        [N = "ETA", K = "Date", R = false],
        [N = "EtaStatus", K = "Enum", R = false, A = {"확정", "미확정", "지연이력"}],
        [N = "Status", K = "Enum", R = true, A = {"Open", "Received"}],
        [N = "ReceivedDate", K = "Date", R = false],
        [N = "TransportMode", K = "Text", R = false],
        [N = "Incoterm", K = "Text", R = false],
        [N = "TransitDays", K = "Int", R = false],
        [N = "CustomsDays", K = "Int", R = false],
        [N = "ShipDate", K = "Date", R = false]
    }, {"InboundID"}),
    Dups = fn_DupKeys(Base, {"InboundID"}),
    E1 = fn_AddErr(Base, "DUP_PK", (r) => List.Contains(Dups, r[_K]), (r) => "InboundID=" & r[_K]),
    E2 = fn_AddErr(E1, "DATE_BLANK", (r) => r[Status] = "Received" and r[ReceivedDate] = null, (r) => "Received인데 ReceivedDate 공란"),
    E3 = fn_AddErr(E2, "QTY_BLANK", (r) => r[Status] = "Received" and (r[ReceivedQty] = null or r[ReceivedQty] = 0), (r) => "Received인데 ReceivedQty 공란 또는 0"),
    E4 = fn_AddErr(E3, "DATE_BLANK", (r) => r[Status] = "Open" and r[ReceivedQty] is number and r[ReceivedQty] > 0 and r[ReceivedDate] = null, (r) => "Open인데 ReceivedQty=" & Text.From(r[ReceivedQty], "en-US") & ", ReceivedDate 공란")
in
    E4
