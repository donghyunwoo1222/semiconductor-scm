// 선택 표 StatusLog(OptionID, PrevStatus, NewStatus)를 읽는다. 통합문서에 없으면 빈 표(실데이터엔 상태 이력 열이 없다, 시험용).
// Excel.CurrentWorkbook()은 다른 쿼리를 참조하는 쿼리와 섞으면 Formula.Firewall이 막으므로 OptionTransition과 분리했다.
let
    Hit = Table.SelectRows(Excel.CurrentWorkbook(), (t) => t[Name] = "StatusLog")
in
    if Table.RowCount(Hit) = 0 then #table(type table [OptionID = text, PrevStatus = text, NewStatus = text], {})
    else Table.SelectColumns(Hit{0}[Content], {"OptionID", "PrevStatus", "NewStatus"})
