// 행별 오류 목록(_E)에 "코드|설명"을 덧붙인다. Test(행)가 true일 때만.
(T as table, Code as text, Test as function, Detail as function) as table =>
let
    A = Table.AddColumn(T, "_E2", (r) => if Test(r) = true then List.Combine({r[_E], {Code & "|" & Detail(r)}}) else r[_E]),
    B = Table.RemoveColumns(A, {"_E"}),
    C = Table.RenameColumns(B, {{"_E2", "_E"}})
in
    C
