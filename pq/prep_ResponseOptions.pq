// ResponseOptions 준비 단계: 파싱 + 격리 사유(_E) 부여(PK 중복, Reschedule 외 Qty<=0, Received인데 ReceivedDate 공란).
// 상태 전이 검사는 #9 담당. EventID·PartID 참조 검사는 이슈 규칙 4가 Demand에만 적용하므로 하지 않는다.
let
    Base = fn_Prep("ResponseOptions", {
        [N = "OptionID", K = "ID", R = true],
        [N = "EventID", K = "ID", R = true],
        [N = "PartID", K = "ID", R = true],
        [N = "OptionType", K = "Enum", R = true, A = {"Transfer", "Expedite", "Reschedule"}],
        [N = "SourceCenterID", K = "ID", R = false],
        [N = "Qty", K = "Int", R = true],
        [N = "ETA", K = "Date", R = false],
        [N = "EtaStatus", K = "Enum", R = false, A = {"확정", "미확정", "지연이력"}],
        [N = "ShipDate", K = "Date", R = false],
        [N = "TransportMode", K = "Text", R = false],
        [N = "Incoterm", K = "Text", R = false],
        [N = "TransitDays", K = "Int", R = false],
        [N = "CustomsDays", K = "Int", R = false],
        [N = "AddCost", K = "Int", R = true],
        [N = "RevisedNeedDate", K = "Date", R = false],
        [N = "RevisedInstallDate", K = "Date", R = false],
        [N = "ReceivedDate", K = "Date", R = false],
        [N = "Owner", K = "Text", R = false],
        [N = "ConfirmBy", K = "Text", R = false],
        [N = "Status", K = "Enum", R = true, A = {"Proposed", "Selected", "Shipped", "Received", "Rejected", "Cancelled"}]
    }, {"OptionID"}),
    Dups = fn_DupKeys(Base, {"OptionID"}),
    E1 = fn_AddErr(Base, "DUP_PK", (r) => List.Contains(Dups, r[_K]), (r) => "OptionID=" & r[_K]),
    E2 = fn_AddErr(E1, "QTY_LE_0", (r) => r[OptionType] <> "Reschedule" and r[Qty] is number and r[Qty] <= 0, (r) => "Qty=" & Text.From(r[Qty], "en-US")),
    E3 = fn_AddErr(E2, "DATE_BLANK", (r) => r[Status] = "Received" and r[ReceivedDate] = null, (r) => "Received인데 ReceivedDate 공란")
in
    E3
