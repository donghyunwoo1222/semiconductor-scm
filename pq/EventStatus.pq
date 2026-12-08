// 이벤트 상태(계약서 6.4). 활성 이벤트(Planned·Confirmed)마다 한 행. 상태 = 줄 상태 중 가장 나쁜 것, 준비율 = 필수 줄의 최솟값(필수 줄이 없으면 null).
// 줄이 없는 이벤트는 상태 "자료 없음"(계약서에 없는 값, 이슈 #8 제안).
let
    Rank = {"위험", "확인 필요", "비필수 부족", "정상"},
    Req = Table.Buffer(Table.SelectColumns(DemandSorted, {"DemandID", "IsRequired"})),
    L = Table.Buffer(Table.AddColumn(LineStatus, "IsRequired", (r) => Table.SelectRows(Req, (x) => x[DemandID] = r[DemandID]){0}[IsRequired], type text)),
    Ev = Table.SelectRows(stg_Events, (e) => e[Status] = "Planned" or e[Status] = "Confirmed"),
    mk = (id as text) as record =>
        let ls = Table.SelectRows(L, (r) => r[EventID] = id),
            req = Table.SelectRows(ls, (r) => r[IsRequired] = "Y"),
            worst = List.Min(List.Transform(Table.Column(ls, "LineStatus"), (s) => List.PositionOf(Rank, s)))
        in [EventID = id, ReadinessCurrent = List.Min(Table.Column(req, "FillCurrent")), ReadinessOnTime = List.Min(Table.Column(req, "FillOnTime")),
            EventStatus = if worst = null then "자료 없음" else Rank{worst}],
    Schema = type table [EventID = text, ReadinessCurrent = nullable number, ReadinessOnTime = nullable number, EventStatus = text]
in
    Table.Sort(Table.FromRecords(List.Transform(Table.Column(Ev, "EventID"), mk), Schema), {{"EventID", Order.Ascending}})
