// 정수 파싱(고정 culture en-US). 빈 값 -> null, 소수·글자 -> 오류.
(v as any) as nullable number =>
let
    t = if v is text then Text.Trim(v) else v,
    body = if t is text and Text.Length(t) > 0 and (Text.Start(t, 1) = "-" or Text.Start(t, 1) = "+") then Text.Range(t, 1) else t,
    allDigits = (s as any) as logical =>
        s is text and Text.Length(s) > 0 and List.AllTrue(List.Transform(Text.ToList(s), (c) => c >= "0" and c <= "9"))
in
    if t = null or t = "" then null
    else if t is number then (if t = Number.Round(t, 0) then Int64.From(t) else error Error.Record("FORMAT", "정수 형식 오류", t))
    else if allDigits(body) then Int64.From(Number.FromText(t, "en-US"))
    else error Error.Record("FORMAT", "정수 형식 오류", t)
