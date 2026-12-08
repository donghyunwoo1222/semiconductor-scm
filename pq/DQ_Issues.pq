// 데이터 품질 결과(계약서 7장·8장). DQ_Found의 후보를 (RuleID, RowKey)로 합치고(같은 키는 한 건, Detail은 이어 붙임) 심각도를 붙여 RuleID, RowKey 오름차순으로 정렬한다.
let
    G = Table.Group(DQ_Found, {"RuleID", "RowKey"}, {
        {"TableName", (g) => List.First(g[TableName]), type text},
        {"Detail", (g) => Text.Combine(List.Distinct(g[Detail]), "; "), type text}}),
    Sev = Record.FromList(Table.Column(DQ_Rules, "Severity"), Table.Column(DQ_Rules, "RuleID")),
    S = Table.AddColumn(G, "Severity", (r) => Record.Field(Sev, r[RuleID]), type text),
    Sel = Table.SelectColumns(S, {"RuleID", "Severity", "TableName", "RowKey", "Detail"})
in
    Table.Sort(Sel, {{"RuleID", Order.Ascending}, {"RowKey", Order.Ascending}})
