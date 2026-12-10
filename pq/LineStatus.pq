// 결과 표 LineStatus(계약서 7장) = LineBase(6.4 값) + 실무 조치 열(6.7: ShortQty, DaysToNeed, SpareOtherCenters, NextAction). 6.4 값은 바꾸지 않는다.
// SpareOtherCenters: 주창고 외 센터마다 max(0, OnHand − Reserve − 그 센터 출발 Selected·Shipped·Received Transfer 합)을 자재별로 더한다(stg_*는 격리 행 제외, OnHand는 이미 max(0)).
// NextAction: 6.7 6항을 순서대로. 진행 중 안 = Allocation 2단계 공급(Q04·Q06 반영됨) + Status Selected인 Reschedule, OptionID 첫 건. 최저안은 OptionCompare[LowestCost].
let
    L = Table.Buffer(LineBase),
    PC = Cfg[PrimaryCenter],
    Asof = Cfg[AsOfDate],
    Inv = Table.Buffer(Table.SelectRows(stg_Inventory, (i) => i[CenterID] <> PC)),
    RO = Table.Buffer(stg_ResponseOptions),
    Held = Table.Buffer(Table.SelectRows(RO, (o) => o[OptionType] = "Transfer" and List.Contains({"Selected", "Shipped", "Received"}, o[Status]))),
    spare = (p as text) as number => List.Sum(List.Transform(Table.ToRecords(Table.SelectRows(Inv, (i) => i[PartID] = p)), (i) =>
        List.Max({0, i[OnHandQty] - (i[ReserveQty] ?? 0) - (List.Sum(Table.Column(Table.SelectRows(Held, (o) => o[PartID] = p and o[SourceCenterID] = i[CenterID]), "Qty")) ?? 0)}))) ?? 0,
    S2 = Table.Buffer(Table.SelectRows(Allocation, (a) => a[Stage] = 2)),
    Resch = Table.Buffer(Table.SelectRows(RO, (o) => o[OptionType] = "Reschedule" and o[Status] = "Selected")),
    Low = Table.Buffer(Table.SelectRows(OptionCompare, (o) => o[LowestCost] = "Y")),
    next = (l as record, short as number, sp as number) as text =>
        let tracked = List.Sort(Table.Column(Table.SelectRows(S2, (a) => a[DemandID] = l[DemandID]), "SupplyID")
                                & Table.Column(Table.SelectRows(Resch, (o) => o[EventID] = l[EventID] and o[PartID] = l[PartID]), "OptionID")),
            low = Table.Column(Table.SelectRows(Low, (o) => o[EventID] = l[EventID] and o[PartID] = l[PartID]), "OptionID")
        in if l[LineStatus] = "정상" and l[DataIncomplete] <> "Y" then ""
           else if l[DataIncomplete] = "Y" then "데이터 확인"
           else if l[LineStatus] = "확인 필요" then "ETA 확인"
           else if not List.IsEmpty(tracked) then "대응안 추적: " & tracked{0}
           else if not List.IsEmpty(low) then "대응안 선택: " & List.Min(low)
           else if sp >= short then "이관안 등록"
           else "대응안 발굴",
    mk = (l as record) as record =>
        let short = l[Qty] - l[OnTimeQty], sp = spare(l[PartID])
        in l & [ShortQty = short, DaysToNeed = Duration.Days(l[EffectiveNeedDate] - Asof), SpareOtherCenters = sp, NextAction = next(l, short, sp)],
    Schema = type table [DemandID = text, EventID = text, PartID = text, Qty = Int64.Type, EffectiveNeedDate = date, CurrentQty = Int64.Type, OnTimeQty = Int64.Type, MissingEtaQty = Int64.Type,
        FillCurrent = number, FillOnTime = number, LineStatus = text, DataIncomplete = text, ShortQty = Int64.Type, DaysToNeed = Int64.Type, SpareOtherCenters = Int64.Type, NextAction = text]
in
    Table.FromRecords(List.Transform(Table.ToRecords(L), mk), Schema)
