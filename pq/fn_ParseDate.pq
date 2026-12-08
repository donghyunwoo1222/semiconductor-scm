// 날짜 파싱(고정 형식). 빈 값 -> null, 날짜 값 -> 그대로, 글자 -> yyyy-MM-dd 한 가지만 허용(culture 고정 en-US). 그 밖은 오류.
(v as any) as nullable date =>
let
    t = if v is text then Text.Trim(v) else v,
    isDigit = (c as text) as logical => c >= "0" and c <= "9",
    okShape = (s as text) as logical =>
        Text.Length(s) = 10 and Text.At(s, 4) = "-" and Text.At(s, 7) = "-"
        and List.AllTrue(List.Transform({0, 1, 2, 3, 5, 6, 8, 9}, (i) => isDigit(Text.At(s, i))))
in
    if t = null or t = "" then null
    else if t is date then t
    else if t is datetime then DateTime.Date(t)
    else if t is text and okShape(t) then Date.FromText(t, [Format = "yyyy-MM-dd", Culture = "en-US"])
    else error Error.Record("FORMAT", "날짜 형식 오류", t)
