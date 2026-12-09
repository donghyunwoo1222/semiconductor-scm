// 입력 표 열 정의(계약서 5장)를 한 곳에 둔다. prep_*(fn_Prep의 Spec)와 IngestNotes(선택 열 I02 검사)가 같은 목록을 쓴다.
// 열 정의 [N=열명, Q=열은 필수이나 셀은 빈 값 허용(5장 Priority*, 4항 null은 최후순), K="ID"|"Text"|"Date"|"Int"|"Enum", R=필수 여부, A=허용 값(Enum), C=파싱 실패 코드]. Settings는 fn_Prep을 거치지 않고 Cfg가 읽는다.
[
    Events = {
        [N = "EventID", K = "ID", R = true],
        [N = "EventName", K = "Text", R = false],
        [N = "InstallDate", K = "Date", R = true],
        [N = "Status", K = "Enum", R = true, A = {"Planned", "Confirmed", "Done", "Cancelled"}],
        [N = "Priority", K = "Int", R = false, Q = true, C = "BAD_PRIORITY"]
    },
    Demand = {
        [N = "DemandID", K = "ID", R = true],
        [N = "EventID", K = "ID", R = true],
        [N = "PartID", K = "ID", R = true],
        [N = "Qty", K = "Int", R = true],
        [N = "NeedDate", K = "Date", R = true],
        [N = "IsRequired", K = "Enum", R = true, A = {"Y", "N"}]
    },
    Inventory = {
        [N = "PartID", K = "ID", R = true],
        [N = "CenterID", K = "ID", R = true],
        [N = "OnHandQty", K = "Int", R = true],
        [N = "ReserveQty", K = "Int", R = false],
        [N = "SnapshotDate", K = "Date", R = true]
    },
    Inbound = {
        [N = "InboundID", K = "ID", R = true],
        [N = "PartID", K = "ID", R = true],
        [N = "CenterID", K = "ID", R = true],
        [N = "OpenQty", K = "Int", R = true],
        [N = "ReceivedQty", K = "Int", R = false],
        [N = "ETA", K = "Date", R = false],
        [N = "EtaStatus", K = "Enum", R = false, A = {"확정", "미확정", "지연이력"}],
        [N = "Status", K = "Enum", R = true, A = {"Open", "Received"}],
        [N = "ReceivedDate", K = "Date", R = false],
        [N = "TransportMode", K = "Text", R = false],
        [N = "Incoterm", K = "Text", R = false],
        [N = "TransitDays", K = "Int", R = false],
        [N = "CustomsDays", K = "Int", R = false],
        [N = "ShipDate", K = "Date", R = false]
    },
    Returns = {
        [N = "ReturnID", K = "ID", R = true],
        [N = "PartID", K = "ID", R = true],
        [N = "CenterID", K = "ID", R = true],
        [N = "Qty", K = "Int", R = true],
        [N = "DueDate", K = "Date", R = false],
        [N = "InspectionStatus", K = "Enum", R = true, A = {"Pending", "Passed", "Failed"}],
        [N = "PassedDate", K = "Date", R = false]
    },
    CycleCount = {
        [N = "CountID", K = "ID", R = true],
        [N = "PartID", K = "ID", R = true],
        [N = "CenterID", K = "ID", R = true],
        [N = "CountDate", K = "Date", R = true],
        [N = "BookQty", K = "Int", R = true],
        [N = "CountQty", K = "Int", R = true]
    },
    ResponseOptions = {
        [N = "OptionID", K = "ID", R = true],
        [N = "EventID", K = "ID", R = true],
        [N = "PartID", K = "ID", R = true],
        [N = "OptionType", K = "Enum", R = true, A = {"Transfer", "Expedite", "Reschedule"}],
        [N = "SourceCenterID", K = "ID", R = false],
        [N = "Qty", K = "Int", R = true],
        [N = "ETA", K = "Date", R = false],
        [N = "EtaStatus", K = "Enum", R = false, A = {"확정", "미확정", "지연이력"}],
        [N = "ShipDate", K = "Date", R = false],
        [N = "TransportMode", K = "Text", R = false],
        [N = "Incoterm", K = "Text", R = false],
        [N = "TransitDays", K = "Int", R = false],
        [N = "CustomsDays", K = "Int", R = false],
        [N = "AddCost", K = "Int", R = true],
        [N = "RevisedNeedDate", K = "Date", R = false],
        [N = "RevisedInstallDate", K = "Date", R = false],
        [N = "ReceivedDate", K = "Date", R = false],
        [N = "Owner", K = "Text", R = false],
        [N = "ConfirmBy", K = "Text", R = false],
        [N = "Status", K = "Enum", R = true, A = {"Proposed", "Selected", "Shipped", "Received", "Rejected", "Cancelled"}]
    },
    Settings = {
        [N = "Key", K = "Text", R = true],
        [N = "Value", K = "Text", R = true],
        [N = "Note", K = "Text", R = false]
    }
]
