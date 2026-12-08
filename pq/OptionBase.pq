// 대응안 비교의 바탕 표(계약서 6.5). 대응안(Rejected·Cancelled, Shipped·Received인 Reschedule 제외)마다 부족분·유효 필요일(LineStatus)·설치일(stg_Events)을 붙여 지연일·여유일·총비용·배지를 계산한다.
// Step: 줄·이벤트 조회 → 지연일(유형별) → 부족분·CoversShortfall → 여유일 → 배지 → 총비용(DelayCostPerDay는 Cfg, 가정값). 리드타임 값(모드·Incoterm·운송일·통관일·ETA·EtaStatus)은 보존만 한다(가상 확률 없음).
// 해석(계약서에 명시 없음): 줄(LineStatus)이 없는 Transfer/Expedite는 지연일 null(비교 불가)·CoversShortfall N, 지연일을 못 구하는 Reschedule도 비교 불가.
let
    L = Table.Buffer(LineStatus),
    Ev = Table.Buffer(stg_Events),
    // Reschedule의 활성 상태는 Selected뿐(계약서 6.6)이라 Shipped·Received 행은 비교에서 뺀다(Q08 표시는 OptionTransition·#10).
    O = Table.SelectRows(stg_ResponseOptions, (o) => o[Status] <> "Rejected" and o[Status] <> "Cancelled" and not (o[OptionType] = "Reschedule" and (o[Status] = "Shipped" or o[Status] = "Received"))),
    days = (a as date, b as date) as number => Duration.Days(a - b),
    mk = (o as record) as record =>
        let ln = Table.SelectRows(L, (l) => l[EventID] = o[EventID] and l[PartID] = o[PartID]),
            ev = Table.SelectRows(Ev, (e) => e[EventID] = o[EventID]),
            need = if Table.RowCount(ln) = 0 then null else ln{0}[EffectiveNeedDate],
            short = if Table.RowCount(ln) = 0 then null else ln{0}[Qty] - ln{0}[CurrentQty],
            install = if Table.RowCount(ev) = 0 then null else ev{0}[InstallDate],
            isR = o[OptionType] = "Reschedule",
            delay = if isR then (if o[RevisedInstallDate] = null or install = null then null else List.Max({0, days(o[RevisedInstallDate], install)}))
                    else (if o[ETA] = null or need = null then null else List.Max({0, days(o[ETA], need)})),
            covers = if isR then "Y" else if short <> null and o[Qty] >= short then "Y" else "N",
            margin = if isR or o[ETA] = null or need = null then null else days(need, o[ETA]),
            badges = List.RemoveNulls({
                if not isR and short <> null and o[Qty] < short then "미충족 " & Text.From(short - o[Qty], "en-US") else null,
                if delay = null then "비교 불가" else null,
                if margin <> null and margin < 0 then "지연" else if margin <> null and margin <= Cfg[BufferDays] then "여유 부족" else null}),
            lbl = if isR then null else if o[ETA] = null then "ETA 없음" else (o[EtaStatus] ?? "상태 없음") & (if o[EtaSource] = "Derived" then "(파생)" else "")
        in [OptionID = o[OptionID], EventID = o[EventID], PartID = o[PartID], OptionType = o[OptionType], Status = o[Status], Qty = o[Qty],
            ShortfallQty = short, CoversShortfall = covers, EffectiveNeedDate = need, InstallDate = install,
            ETA = o[ETA], EtaStatus = o[EtaStatus], EtaSource = o[EtaSource], EtaLabel = lbl,
            TransportMode = o[TransportMode], Incoterm = o[Incoterm], TransitDays = o[TransitDays], CustomsDays = o[CustomsDays],
            DelayDays = delay, MarginDays = margin, AddCost = o[AddCost],
            TotalCost = if delay = null then null else o[AddCost] + delay * Cfg[DelayCostPerDay],
            Badge = Text.Combine(badges, "; "),
            DelayCostAssumption = "가정: " & Text.From(Cfg[DelayCostPerDay], "en-US") & Cfg[CostUnit] & "/일"],
    Schema = type table [OptionID = text, EventID = text, PartID = text, OptionType = text, Status = text, Qty = Int64.Type, ShortfallQty = nullable Int64.Type,
        CoversShortfall = text, EffectiveNeedDate = nullable date, InstallDate = nullable date, ETA = nullable date, EtaStatus = nullable text, EtaSource = nullable text, EtaLabel = nullable text,
        TransportMode = nullable text, Incoterm = nullable text, TransitDays = nullable Int64.Type, CustomsDays = nullable Int64.Type,
        DelayDays = nullable Int64.Type, MarginDays = nullable Int64.Type, AddCost = number, TotalCost = nullable number, Badge = text, DelayCostAssumption = text]
in
    Table.Sort(Table.FromRecords(List.Transform(Table.ToRecords(O), mk), Schema), {{"OptionID", Order.Ascending}})
