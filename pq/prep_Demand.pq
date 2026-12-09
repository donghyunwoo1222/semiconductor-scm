// Demand 준비 단계: 파싱 + 격리 사유(_E) 부여(PK 중복, (EventID,PartID) 중복, Qty<=0, 참조 오류).
// 참조 기준: EventID는 prep_Events의 유효 행, PartID는 Demand를 뺀 입력 표 5개(Inventory·Inbound·Returns·CycleCount·ResponseOptions)의 PartID 합집합(격리 행 포함, 결정 5).
let
    Base = fn_Prep("Demand", {
        [N = "DemandID", K = "ID", R = true],
        [N = "EventID", K = "ID", R = true],
        [N = "PartID", K = "ID", R = true],
        [N = "Qty", K = "Int", R = true],
        [N = "NeedDate", K = "Date", R = true],
        [N = "IsRequired", K = "Enum", R = true, A = {"Y", "N"}]
    }, {"DemandID"}),
    EvOk = Table.Column(Table.SelectRows(prep_Events, (r) => List.IsEmpty(r[_E])), "EventID"),
    PartOk = List.Buffer(List.RemoveNulls(List.Combine(List.Transform({prep_Inventory, prep_Inbound, prep_Returns, prep_CycleCount, prep_ResponseOptions}, (t) => Table.Column(t, "PartID"))))),
    DupPk = fn_DupKeys(Base, {"DemandID"}),
    DupLine = fn_DupKeys(Base, {"EventID", "PartID"}),
    lineKey = (r as record) as nullable text => if r[EventID] = null or r[PartID] = null then null else r[EventID] & "|" & r[PartID],
    badEvent = (r as record) as logical => r[EventID] <> null and not List.Contains(EvOk, r[EventID]),
    badPart = (r as record) as logical => r[PartID] <> null and not List.Contains(PartOk, r[PartID]),
    E1 = fn_AddErr(Base, "DUP_PK", (r) => List.Contains(DupPk, r[_K]), (r) => "DemandID=" & r[_K]),
    E2 = fn_AddErr(E1, "DUP_DEMAND_LINE", (r) => lineKey(r) <> null and List.Contains(DupLine, lineKey(r)), (r) => "EventID|PartID=" & lineKey(r)),
    E3 = fn_AddErr(E2, "QTY_LE_0", (r) => r[Qty] is number and r[Qty] <= 0, (r) => "Qty=" & Text.From(r[Qty], "en-US")),
    E4 = fn_AddErr(E3, "REF_MISSING", (r) => badEvent(r) or badPart(r),
        (r) => (if badEvent(r) then "EventID=" & r[EventID] & " " else "") & (if badPart(r) then "PartID=" & r[PartID] else ""))
in
    E4
