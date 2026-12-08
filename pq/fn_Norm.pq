// 정규화: Trim, mode="ID"면 대문자까지(고정 culture). 빈 값은 null.
(v as any, mode as text) as nullable text =>
let
    s = if v = null then null else Text.Trim(Text.From(v, "en-US"))
in
    if s = null or s = "" then null
    else if mode = "ID" then Text.Upper(s, "en-US")
    else s
