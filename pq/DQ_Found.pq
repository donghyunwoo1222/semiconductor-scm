// 규칙별 위반 후보 행 {RuleID, TableName, RowKey, Detail}(중복·정렬·심각도는 DQ_Issues가 한다). 임계값은 Cfg(AsOfDate, ToleranceQty)만 쓴다.
// 범위 해석(계약서에 명시 없음, TIL 기록): Q01은 Open 입고와 취소·거절 아닌 Transfer/Expedite, Q04는 Selected·Shipped Transfer(Received 이관 자체는 제외, 8장), Q01·Q09·Q10은 센터 구분 없이 입력 표 전체,
// Q07은 6.2 가산 후보(주창고, AvailableNowDetail)와 미래 스냅샷 Inventory 행, I01은 이벤트와 연결된 Received 대응안만(Inbound는 이벤트 연결 없음).
let
    Asof = Cfg[AsOfDate],
    Tol = Cfg[ToleranceQty],
    fmt = (d as date) as text => Date.ToText(d, [Format = "yyyy-MM-dd", Culture = "en-US"]),
    n = (x as number) as text => Text.From(x, "en-US"),
    O = Table.Buffer(stg_ResponseOptions),
    OR = Table.ToRecords(O),
    live = (o as record) as logical => o[Status] <> "Rejected" and o[Status] <> "Cancelled",
    ActiveEvents = List.Buffer(Table.Column(Table.SelectRows(stg_Events, (e) => e[Status] = "Planned" or e[Status] = "Confirmed"), "EventID")),
    // 상태상 활성(6.6): Reschedule은 Selected뿐, Transfer/Expedite는 Selected·Shipped·Received. 이벤트가 활성이어야 한다(6.1).
    isActive = (o as record) as logical =>
        List.Contains(ActiveEvents, o[EventID]) and (if o[OptionType] = "Reschedule" then o[Status] = "Selected" else List.Contains({"Selected", "Shipped", "Received"}, o[Status])),
    family = (o as record) as text => if o[OptionType] = "Reschedule" then "R" else "S",
    L = Table.Buffer(LineStatus),
    ln = (e as text, p as text) as nullable record => List.First(Table.ToRecords(Table.SelectRows(L, (l) => l[EventID] = e and l[PartID] = p))),

    Q01 = List.Transform(Table.ToRecords(Table.SelectRows(stg_Inbound, (b) => b[Status] = "Open" and b[ETA] = null)),
              (b) => {"Q01", "Inbound", b[InboundID], "ETA 공란(파생 불가), 자재 " & b[PartID]})
        & List.Transform(List.Select(OR, (o) => o[OptionType] <> "Reschedule" and live(o) and o[ETA] = null),
              (o) => {"Q01", "ResponseOptions", o[OptionID], "ETA 공란(파생 불가), " & o[OptionType] & " " & o[Status]}),

    Q02 = List.Transform(Table.ToRecords(Table.SelectRows(stg_CycleCount, (c) => c[IsLatest] = "Y" and Number.Abs(c[BookQty] - c[CountQty]) > Tol)),
              (c) => {"Q02", "CycleCount", c[CountID], c[PartID] & "/" & c[CenterID] & " 장부 " & n(c[BookQty]) & ", 실사 " & n(c[CountQty]) & ", 차이 " & n(Number.Abs(c[BookQty] - c[CountQty])) & " > 허용 " & n(Tol)}),

    // Q04: 이관 가능량은 OptionActive가 계산한다(배정 제외도 같은 값을 쓴다).
    Tr = Record.FromList(Table.Column(OptionActive, "TransferableQty"), Table.Column(OptionActive, "OptionID")),
    Q04 = List.Transform(List.Select(OR, (o) => o[OptionType] = "Transfer" and List.Contains({"Selected", "Shipped"}, o[Status]) and o[Qty] > Record.Field(Tr, o[OptionID])),
              (o) => {"Q04", "ResponseOptions", o[OptionID], "이관 수량 " & n(o[Qty]) & " > 이관 가능량 " & n(Record.Field(Tr, o[OptionID])) & " (출발 " & (o[SourceCenterID] ?? "없음") & ")"}),

    // Q05: ① 2단계에 투입된 안의 수량이 실제 배정량보다 큼(초과 충족) ② 같은 줄에 Reschedule과 이관·긴급이 함께 활성.
    OQ = Record.FromList(Table.Column(O, "Qty"), Table.Column(O, "OptionID")),
    Q05a = List.Transform(Table.ToRecords(Table.SelectRows(Allocation, (a) => a[Stage] = 2 and Record.Field(OQ, a[SupplyID]) > a[AllocQty])),
              (a) => {"Q05", "ResponseOptions", a[SupplyID], "안 수량 " & n(Record.Field(OQ, a[SupplyID])) & " > 부족분 " & n(a[AllocQty]) & " (초과 충족)"}),
    Act = List.Buffer(List.Select(OR, isActive)),
    LineKey = (o as record) as text => o[EventID] & "/" & o[PartID],
    Q05b = List.Transform(List.Select(Act, (o) =>
                let same = List.Select(Act, (x) => LineKey(x) = LineKey(o))
                in List.AnyTrue(List.Transform(same, (x) => x[OptionType] = "Reschedule")) and List.AnyTrue(List.Transform(same, (x) => x[OptionType] <> "Reschedule"))),
              (o) => {"Q05", "ResponseOptions", o[OptionID], "같은 줄(" & LineKey(o) & ")에 Reschedule과 이관·긴급이 함께 활성"}),

    // Q06: 같은 (이벤트, 자재, 계열)의 활성 안이 2건 이상이면 줄마다 한 행(RowKey = 이벤트/자재). Detail에 안을 모두 적는다.
    Keys6 = List.Distinct(List.Transform(Act, (o) => LineKey(o) & "|" & family(o))),
    Q06 = List.Combine(List.Transform(Keys6, (k) =>
              let m = List.Select(Act, (o) => LineKey(o) & "|" & family(o) = k),
                  ids = List.Sort(List.Transform(m, (o) => o[OptionID]))
              in if List.Count(m) >= 2 then List.Transform(m, (o) => {"Q06", "ResponseOptions", o[OptionID], "같은 줄(" & LineKey(o) & ") 활성 대응안 " & n(List.Count(m)) & "건: " & Text.Combine(ids, ", ") & " (OptionID 첫 건만 배정)"}) else {})),

    // Q07: 6.2 가산 후보 중 일자가 AsOfDate보다 미래이거나 SnapshotDate 이전(이미 재고 포함 가능성). 일자 공란은 Q08이라 DateUsed가 있는 행만.
    TblOf = (t as text) as text => if t = "Option" then "ResponseOptions" else if t = "Return" then "Returns" else "Inbound",
    Q07 = List.Transform(Table.ToRecords(Table.SelectRows(AvailableNowDetail, (d) => d[SourceType] <> "OnHand" and d[DateUsed] <> null and (d[Reason] = "FUTURE" or d[Reason] = "BEFORE_SNAPSHOT"))),
              (d) => {"Q07", TblOf(d[SourceType]), d[SourceID], if d[Reason] = "FUTURE" then "일자 " & fmt(d[DateUsed]) & " > AsOfDate " & fmt(Asof) & " (미래 입고, 가산 안 함)" else "일자 " & fmt(d[DateUsed]) & " ≤ SnapshotDate (이미 재고 포함 가능성, 가산 안 함)"}),

    // Q07(미래 스냅샷): 격리되지 않은 Inventory 행 중 SnapshotDate > AsOfDate. stg_Inventory가 최신 선택에서 뺀다(결정 2). RowKey는 prep_Inventory의 PK 키.
    Q07s = List.Transform(Table.ToRecords(Table.SelectRows(prep_Inventory, (r) => List.IsEmpty(r[_E]) and r[SnapshotDate] > Asof)),
              (i) => {"Q07", "Inventory", i[_K], "SnapshotDate " & fmt(i[SnapshotDate]) & " > AsOfDate " & fmt(Asof) & " (미래 스냅샷, 최신 선택에서 제외)"}),

    // Q09: 검사 대기 반납의 DueDate가 AsOfDate보다 이전(오늘은 해당 없음).
    Q09 = List.Transform(Table.ToRecords(Table.SelectRows(stg_Returns, (r) => r[InspectionStatus] = "Pending" and r[DueDate] <> null and r[DueDate] < Asof)),
              (r) => {"Q09", "Returns", r[ReturnID], "검사 대기, DueDate " & fmt(r[DueDate]) & " < AsOfDate " & fmt(Asof)}),

    // Q10: ETA가 있고 AsOfDate보다 이전인데 아직 입고 안 된 로트(Open)·활성 대응안(Selected·Shipped, Transfer/Expedite).
    Q10 = List.Transform(Table.ToRecords(Table.SelectRows(stg_Inbound, (b) => b[Status] = "Open" and b[ETA] <> null and b[ETA] < Asof)),
              (b) => {"Q10", "Inbound", b[InboundID], "Open, ETA " & fmt(b[ETA]) & " < AsOfDate " & fmt(Asof)})
        & List.Transform(List.Select(OR, (o) => o[OptionType] <> "Reschedule" and (o[Status] = "Selected" or o[Status] = "Shipped") and o[ETA] <> null and o[ETA] < Asof),
              (o) => {"Q10", "ResponseOptions", o[OptionID], o[Status] & ", ETA " & fmt(o[ETA]) & " < AsOfDate " & fmt(Asof)}),

    // I01: Received Transfer/Expedite의 ReceivedDate가 줄의 유효 필요일보다 늦음(줄이 없으면 비교하지 않는다).
    I01 = List.RemoveNulls(List.Transform(List.Select(OR, (o) => o[OptionType] <> "Reschedule" and o[Status] = "Received" and o[ReceivedDate] <> null),
              (o) => let l = ln(o[EventID], o[PartID])
                     in if l <> null and o[ReceivedDate] > l[EffectiveNeedDate]
                        then {"I01", "ResponseOptions", o[OptionID], "입고일 " & fmt(o[ReceivedDate]) & " > 유효 필요일 " & fmt(l[EffectiveNeedDate]) & " (지연 입고 기록)"} else null)),

    // Q08: 수집 단계 격리(Quarantine) + 대응안 상태 위반(OptionTransition). 복합 키는 "/"로 잇는다.
    Q08 = List.Transform(Table.ToRecords(Quarantine), (q) => {"Q08", q[TableName], q[RowKey] ?? "", q[Detail]})
        & List.Transform(Table.ToRecords(OptionTransition), (t) => {"Q08", t[TableName], t[RowKey], t[Detail]}),

    All = Q01 & Q02 & Q04 & Q05a & Q05b & Q06 & Q07 & Q07s & Q08 & Q09 & Q10 & I01 & Table.ToRows(IngestNotes)
in
    Table.FromRows(All, type table [RuleID = text, TableName = text, RowKey = text, Detail = text])
