// 대응안 상태 검사 → #10 DQ_Issues로 넘길 Q08 목록(열은 DQ_Issues와 같다: RuleID, Severity, TableName, RowKey, Detail).
// ① 값 수준(실데이터): Reschedule의 활성 상태는 Selected뿐이므로 Shipped·Received는 오류. ② 이력 수준: prep_StatusLog(선택 표 StatusLog: OptionID, PrevStatus, NewStatus)가 있으면 fn_TransitionOk로 쌍을 검사(시험용, 실데이터엔 없다).
// 허용 목록 밖 상태 값(예: "Done")은 prep_ResponseOptions가 UNMAPPED로 이미 격리한다.
let
    V = Table.SelectRows(stg_ResponseOptions, (o) => o[OptionType] = "Reschedule" and (o[Status] = "Shipped" or o[Status] = "Received")),
    VR = List.Transform(Table.ToRecords(V), (o) => {"Q08", "오류", "ResponseOptions", o[OptionID], "Reschedule에 허용되지 않는 상태: " & o[Status]}),
    Log = prep_StatusLog,
    Bad = Table.SelectRows(Log, (r) => not fn_TransitionOk(r[PrevStatus], r[NewStatus])),
    LR = List.Transform(Table.ToRecords(Bad), (r) => {"Q08", "오류", "ResponseOptions", fn_Norm(r[OptionID], "ID"), "허용되지 않는 전이: " & Text.From(r[PrevStatus], "en-US") & " → " & Text.From(r[NewStatus], "en-US")})
in
    Table.FromRows(VR & LR, type table [RuleID = text, Severity = text, TableName = text, RowKey = text, Detail = text])
