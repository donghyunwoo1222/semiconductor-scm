// 대응안 상태 전이 허용 여부(계약서 6.6). (이전, 이후) → true/false. 같은 상태끼리는 전이가 아니므로 true. 허용 목록 밖은 Q08 대상.
(prev as nullable text, next as nullable text) as logical =>
let
    ok = {{"PROPOSED", "SELECTED"}, {"SELECTED", "SHIPPED"}, {"SHIPPED", "RECEIVED"}, {"SELECTED", "PROPOSED"},
          {"PROPOSED", "CANCELLED"}, {"SELECTED", "CANCELLED"}, {"SHIPPED", "CANCELLED"}, {"PROPOSED", "REJECTED"}},
    p = fn_Norm(prev, "ID"), n = fn_Norm(next, "ID")
in
    p = n or List.Contains(ok, {p, n})
