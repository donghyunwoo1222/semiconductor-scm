<#
Excel 대시보드 시트(Dashboard)를 만든다 (이슈 #14, 계약서 12장 기준 화면).

  powershell -NoProfile -File "verify/build_dashboard.ps1" -Workbook "work/dash/base/SCM_Workbench.xlsx"

- 순서 주의: inject_queries.ps1이 결과 표 시트를 지우고 다시 만들므로 반드시 inject -> build 순서로 돌린다(대시보드 참조가 #REF!로 깨진다).
- Dashboard 시트와 dash_*/dashh_* 이름만 지우고 다시 만든다(멱등). 입력·결과 표는 바꾸지 않는다. 결과 표의 표(ListObject) 이름을 rt_<시트 이름>으로 바꿔 구조적 참조에 쓴다.
- 화면은 계산하지 않는다: 결과 표·Settings·Returns 값을 참조·표시한다. 표시용 집계(건수)는 COUNTIFS만 쓴다(docs/dashboard-checklist.md "결정 사항").
- 이 PC의 Excel(16.0 build 20625)은 동적 배열·LET·XLOOKUP·FILTER·SORTBY·TEXTJOIN이 없다(시험으로 확인, #NAME?). 그래서 INDEX/MATCH/SMALL/COUNTIFS/IFERROR와 배열 수식만 쓴다.
- TODAY()/NOW() 없음, 수식 안 0·1 이외 숫자 상수 없음(칸 수는 ROWS(범위)로 얻는다). 값 칸은 dash_* 이름, 보조 칸(AB열~)은 dashh_*.
- Excel은 숨김, 키 입력 없음. 저장은 인자 통합문서에만 한다. 끝나면 우리가 띄운 Excel만 정리한다.
종료 코드: 0 성공 / 1 실패.
#>
param(
    [Parameter(Mandatory)][string]$Workbook,
    [switch]$NoSave
)
$ErrorActionPreference = 'Stop'
function Resolve-Abs([string]$p) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($p) }
$WbPath = Resolve-Abs $Workbook
if (-not (Test-Path -LiteralPath $WbPath)) { [Console]::Error.WriteLine("FAIL: 통합문서 없음: $WbPath"); exit 1 }
$ResultSheets = 'Allocation', 'LineStatus', 'EventStatus', 'ResidualSupply', 'OptionCompare', 'Breakeven', 'Kpi', 'DQ_Issues', 'AvailableNow', 'stg_ResponseOptions'

Add-Type -Namespace W -Name U4 -MemberDefinition '[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);'
$xl = $null; $wb = $null; $xlPid = [uint32]0; $code = 0
try {
    $xl = New-Object -ComObject Excel.Application
    $xl.Visible = $false; $xl.DisplayAlerts = $false; $xl.ScreenUpdating = $false; $xl.EnableEvents = $false
    [void][W.U4]::GetWindowThreadProcessId([IntPtr]$xl.Hwnd, [ref]$xlPid)
    $wb = $xl.Workbooks.Open($WbPath)
    if ($wb.ReadOnly) { throw "읽기 전용으로 열렸다: $WbPath" }

    # --- 이전 대시보드 제거 ---
    foreach ($n in @($wb.Names | ForEach-Object { $_ })) { if ($n.Name -like 'dash_*' -or $n.Name -like 'dashh_*') { $n.Delete() } }
    foreach ($ws0 in @($wb.Worksheets | ForEach-Object { $_ })) { if ($ws0.Name -eq 'Dashboard') { $ws0.Delete() } }
    # --- 결과 표 이름 정리(rt_<이름>) ---
    foreach ($s in $ResultSheets) {
        $lo = $wb.Worksheets.Item($s).ListObjects.Item(1)
        if ($lo.Name -ne "rt_$s") { $lo.Name = "rt_$s" }
    }

    $ws = $wb.Worksheets.Add($wb.Worksheets.Item(1))
    $ws.Name = 'Dashboard'
    $ws.Cells.Font.Name = 'Malgun Gothic'; $ws.Cells.Font.Size = 10
    $ws.Columns.Item(1).ColumnWidth = 2
    $ws.Range('B:Z').ColumnWidth = 9.5
    $ws.Range('AA:AI').ColumnWidth = 10
    $ws.Columns.Item(13).ColumnWidth = 19     # M열: 다음 조치 문구('대응안 선택: OPT-T')가 잘리지 않게
    $ws.Range('U:AA').ColumnWidth = 11

    function F([string]$a, [string]$f) { try { $ws.Range($a).Formula = $f } catch { throw "수식 오류 $a : $($_.Exception.Message) :: $f" } }
    function FA([string]$a, [string]$f) { try { $ws.Range($a).FormulaArray = $f } catch { throw "배열 수식 오류 $a : $($_.Exception.Message) :: $f" } }
    function T([string]$a, [string]$t) { $ws.Range($a).Value2 = $t }
    function Nm([string]$n, [string]$a) { [void]$wb.Names.Add($n, "=Dashboard!" + $ws.Range($a).Address($true, $true)) }
    function Fmt([string]$a, [string]$nf) { $ws.Range($a).NumberFormat = $nf }
    # 표에서 행 순서대로 채우는 열. keyCell이 비면 이 열이 키 열. blank = 값이 비었을 때 보일 글자
    function ColRow([string]$col, [int]$r1, [int]$r2, [string]$tbl, [string]$field, [string]$keyCell, [string]$blank) {
        $k = "ROWS($col`$$r1`:$col$r1)"; $v = "INDEX($tbl[$field],$k)"
        if ($keyCell) { $f = "=IF($keyCell=`"`",`"`",IF($v=`"`",`"$blank`",$v))" } else { $f = "=IF($k>ROWS($tbl),`"`",IF($v=`"`",`"`",$v))" }
        F "$col$r1`:$col$r2" $f
    }
    # 정렬 보조 열(hcol, 같은 행에 표 행 번호가 있다)을 거치는 열
    function ColSorted([string]$col, [int]$r1, [int]$r2, [string]$hcol, [string]$tbl, [string]$field, [string]$blank) {
        $h = "`$$hcol$r1"; $v = "INDEX($tbl[$field],$h)"
        F "$col$r1`:$col$r2" "=IF($h=`"`",`"`",IF($v=`"`",`"$blank`",$v))"
    }
    function SetV([string]$key) { "IFERROR(IF(INDEX(Settings[Value],MATCH(`"$key`",Settings[Key],0))=`"`",`"자료 없음`",INDEX(Settings[Value],MATCH(`"$key`",Settings[Key],0))),`"자료 없음`")" }
    function Title([string]$a, [string]$t) { T $a $t; $c = $ws.Range($a); $c.Font.Bold = $true; $c.Font.Size = 12; $c.Font.Color = 0x5B3A1F }
    function Hdr([string]$rng, [string]$kind) {   # kind: 계산 / 가정 / 입력 (색 + 라벨 글자 둘 다)
        $r = $ws.Range($rng); $r.Font.Bold = $true; $r.WrapText = $true; $r.VerticalAlignment = -4108
        $r.Interior.Color = $(switch ($kind) { '가정' { 0xCCE5FF } '입력' { 0xE6E6E6 } default { 0xF7EBDD } })   # BGR
    }
    function NmF([string]$n, [string]$f) { try { [void]$wb.Names.Add($n, $f) } catch { throw "이름 오류 $n : $($_.Exception.Message) :: $f" } }

    # ===== 보조 이름(구조적 참조를 줄여 수식 길이를 줄인다) =====
    NmF 'dashh_lsst' '=rt_LineStatus[LineStatus]'
    NmF 'dashh_lsid' '=rt_LineStatus[DemandID]'
    NmF 'dashh_lsna' '=rt_LineStatus[NextAction]'
    NmF 'dashh_dqsev' '=rt_DQ_Issues[Severity]'
    NmF 'dashh_dqid' '=rt_DQ_Issues[RuleID]'
    # 정렬 키 = 순위 + 표 행 번호/(행 수+1). 순위: 줄 상태 위험<확인 필요<비필수 부족<정상(다음 조치가 있는 정상 줄만, 예: 데이터 확인), 심각도 오류<경고<정보. 같은 순위는 표 순서
    NmF 'dashh_lskey' '=IF(ISNUMBER(MATCH(dashh_lsst,{"위험","확인 필요","비필수 부족","정상"},0))*(dashh_lsid<>"")*(((dashh_lsst<>"정상")+(dashh_lsna<>""))>0),MATCH(dashh_lsst,{"위험","확인 필요","비필수 부족","정상"},0)+(ROW(dashh_lsst)-ROW(LineStatus!$A$1))/(ROWS(dashh_lsst)+1))'
    NmF 'dashh_dqkey' '=IF(ISNUMBER(MATCH(dashh_dqsev,{"오류","경고","정보"},0))*(dashh_dqid<>""),MATCH(dashh_dqsev,{"오류","경고","정보"},0)+(ROW(dashh_dqsev)-ROW(DQ_Issues!$A$1))/(ROWS(dashh_dqsev)+1))'

    # ===== 상단 띠 =====
    T 'B1' '반도체 장비 설치 자재 부족 대응 대시보드 (가상 데이터, 기준 화면)'; $ws.Range('B1').Font.Size = 15; $ws.Range('B1').Font.Bold = $true
    T 'B2' '기준일 [설정]'; F 'B3' ("=" + (SetV 'AsOfDate')); Nm 'dash_asof' 'B3'
    T 'E2' '주창고 [설정]'; F 'E3' ("=" + (SetV 'PrimaryCenter')); Nm 'dash_center' 'E3'
    T 'H2' '지연 단가 [가정, 가상]'; F 'H3' ('=IF(OR(' + (SetV 'DelayCostPerDay') + '="자료 없음",' + (SetV 'CostUnit') + '="자료 없음"),"자료 없음",' + (SetV 'DelayCostPerDay') + '&" "&' + (SetV 'CostUnit') + '&"/일")'); Nm 'dash_delay' 'H3'
    T 'K2' '여유일 [설정]'; F 'K3' ("=" + (SetV 'BufferDays')); Nm 'dash_buffer' 'K3'
    T 'O2' 'Q08 격리 건수 [계산]'; F 'O3' '=COUNTIFS(rt_DQ_Issues[RuleID],"Q08")'; Nm 'dash_q08' 'O3'
    T 'R2' '오류 건수 [계산]'; F 'R3' '=COUNTIFS(rt_DQ_Issues[Severity],"오류")'; Nm 'dash_nerr' 'R3'
    T 'U2' '경고 건수 [계산]'; F 'U3' '=COUNTIFS(rt_DQ_Issues[Severity],"경고")'; Nm 'dash_nwarn' 'U3'
    T 'X2' '정보 건수 [계산]'; F 'X3' '=COUNTIFS(rt_DQ_Issues[Severity],"정보")'; Nm 'dash_ninfo' 'X3'
    $ws.Range('B3:X3').Font.Size = 13; $ws.Range('B3:X3').Font.Bold = $true; $ws.Range('B3:X3').HorizontalAlignment = -4131
    Hdr 'B2:C2' '입력'; Hdr 'E2:F2' '입력'; Hdr 'H2:J2' '가정'; Hdr 'K2:L2' '입력'; Hdr 'O2:Q2' '계산'; Hdr 'R2:T2' '계산'; Hdr 'U2:W2' '계산'; Hdr 'X2:Z2' '계산'
    F 'B4' '="※ 지연 단가 "&dash_delay&"는 가상 가정입니다. 라벨 [가정]=가정 입력값, [설정]/[입력]=입력 표 값, [계산]=결과 표 값을 그대로 표시한 것입니다."'
    $ws.Range('B4').Font.Italic = $true; $ws.Range('B4').Font.Color = 0x555555

    # ===== 운영 요약(KPI) + 자재 선택 =====
    Title 'B6' '운영 요약'
    T 'B7' '자재 선택 [입력]'; Hdr 'B7:C7' '입력'
    T 'B8' 'ALL'; Nm 'dash_sel' 'B8'
    $ws.Range('B8').Interior.Color = 0xCCFFFF; $ws.Range('B8').Font.Bold = $true; $ws.Range('B8').Font.Size = 12; $ws.Range('B8').Borders.LineStyle = 1
    T 'C8' '← 목록에서 고르기'; $ws.Range('C8').Font.Color = 0x777777
    F 'B9' '="선택 범위: "&IF(dash_sel="ALL","전체",dash_sel)'
    T 'AI1' '보조: Kpi 행 번호'
    F 'AI2' '=IFERROR(MATCH(1,INDEX((rt_Kpi[Metric]="KpiFillCurrent")*(rt_Kpi[Scope]=dash_sel),0),0),"")'
    F 'AI3' '=IFERROR(MATCH(1,INDEX((rt_Kpi[Metric]="KpiInventoryAccuracy")*(rt_Kpi[Scope]=dash_sel),0),0),"")'
    T 'F7' '현재 확보율 [계산]'; F 'F8' '=IF(AI2="","자료 없음",IF(ISNUMBER(INDEX(rt_Kpi[Value],AI2)),INDEX(rt_Kpi[Value],AI2),"자료 없음"))'; Nm 'dash_kpi_fill' 'F8'
    T 'I7' '재고 정확도 [계산]'; F 'I8' '=IF(AI3="","자료 없음",IF(ISNUMBER(INDEX(rt_Kpi[Value],AI3)),INDEX(rt_Kpi[Value],AI3),"자료 없음"))'; Nm 'dash_kpi_acc' 'I8'
    T 'L7' '위험 이벤트 수 [집계]'; F 'L8' '=IF(COUNTIFS(rt_EventStatus[EventID],"<>")=0,"자료 없음",COUNTIFS(rt_EventStatus[EventStatus],"위험"))'; Nm 'dash_kpi_evrisk' 'L8'
    T 'O7' '정상 아닌 줄 수 [집계]'
    F 'O8' '=IF(dash_sel="ALL",IF(COUNTIFS(rt_LineStatus[DemandID],"<>")=0,"자료 없음",COUNTIFS(rt_LineStatus[LineStatus],"<>정상",rt_LineStatus[DemandID],"<>")),IF(COUNTIFS(rt_LineStatus[PartID],dash_sel)=0,"자료 없음",COUNTIFS(rt_LineStatus[LineStatus],"<>정상",rt_LineStatus[PartID],dash_sel)))'; Nm 'dash_kpi_lines' 'O8'
    Hdr 'F7:H7' '계산'; Hdr 'I7:K7' '계산'; Hdr 'L7:N7' '계산'; Hdr 'O7:Q7' '계산'
    $ws.Range('F8:Q8').Font.Size = 16; $ws.Range('F8:Q8').Font.Bold = $true; $ws.Range('F8:Q8').HorizontalAlignment = -4131
    Fmt 'F8' '0.00%'; Fmt 'I8' '0.00%'
    foreach ($m in 'F8:H8', 'I8:K8', 'L8:N8', 'O8:Q8') { $ws.Range($m).Merge(); $ws.Range($m).HorizontalAlignment = -4131 }   # 큰 글자가 ####로 잘리지 않게 3칸 병합
    T 'S7' '※ [집계]는 결과 표 행을 세어 보인 값(계산식 아님)'; $ws.Range('S7').Font.Color = 0x777777

    # ===== 이벤트별 준비율(좌) + 잔여 공급(우) =====
    Title 'B11' '이벤트별 준비율 (EventStatus)'
    T 'B12' '이벤트'; T 'C12' '현재 준비율 [계산]'; T 'D12' '확보 전망 [계산]'; T 'E12' '이벤트 상태 [계산]'
    Hdr 'B12:F12' '계산'
    ColRow 'B' 13 20 'rt_EventStatus' 'EventID' '' ''
    foreach ($p in @(@('C', 'ReadinessCurrent'), @('D', 'ReadinessOnTime'))) {
        $c = $p[0]; $v = "INDEX(rt_EventStatus[$($p[1])],ROWS($c`$13:$c`13))"
        F "$c`13:$c`20" "=IF(`$B13=`"`",`"`",IF(ISNUMBER($v),$v,`"자료 없음`"))"
    }
    ColRow 'E' 13 20 'rt_EventStatus' 'EventStatus' '$B13' '자료 없음'
    Fmt 'C13:D20' '0.00%'
    Nm 'dash_events' 'B13:E20'
    F 'B21' '="표시 "&MIN(ROWS(rt_EventStatus),ROWS(B13:B20))&"/"&COUNTIFS(rt_EventStatus[EventID],"<>")&"건"'; $ws.Range('B21').Font.Color = 0x777777
    Title 'H11' '잔여 공급 (ResidualSupply)'
    T 'H12' '공급 종류'; T 'I12' '공급 ID'; T 'J12' '자재'; T 'K12' '총량'; T 'L12' '배정'; T 'M12' '잔여 [계산]'
    Hdr 'H12:M12' '계산'
    ColRow 'H' 13 20 'rt_ResidualSupply' 'SupplyType' '' ''
    foreach ($p in @(@('I', 'SupplyID'), @('J', 'PartID'), @('K', 'TotalQty'), @('L', 'AllocatedQty'), @('M', 'ResidualQty'))) { ColRow $p[0] 13 20 'rt_ResidualSupply' $p[1] '$H13' '' }
    Nm 'dash_resid' 'H13:M20'
    F 'H21' '="표시 "&MIN(ROWS(rt_ResidualSupply),ROWS(H13:H20))&"/"&COUNTIFS(rt_ResidualSupply[SupplyID],"<>")&"건"'; $ws.Range('H21').Font.Color = 0x777777

    # ===== 위험 목록 =====
    Title 'B23' '조치 목록 (정상이 아니거나 다음 조치가 있는 줄: 위험 > 확인 필요 > 비필수 부족 > 정상, 같은 상태는 결과 표 순서. 다음 조치는 계약서 6.7 규칙)'
    $h = 'B24', 'C24', 'D24', 'E24', 'F24', 'G24', 'H24', 'I24', 'J24', 'K24', 'L24', 'M24', 'N24'
    $t = '수요', '이벤트', '자재', '수량', '필요일', '남은 날 [계산]', '부족 수량 [계산]', '현재 수량', '정시 수량', 'ETA 누락', '줄 상태 [계산]', '다음 조치 [계산]', '경고 점(자재 단위, 최대 2)'
    for ($i = 0; $i -lt $h.Count; $i++) { T $h[$i] $t[$i] }
    Hdr 'B24:O24' '계산'
    T 'AB24' '보조: 위험 목록 표 행 번호'
    F 'AB25:AB34' '=IFERROR(ROUND(MOD(SMALL(dashh_lskey,ROWS(AB$25:AB25)),1)*(ROWS(dashh_lsst)+1),0),"")'
    foreach ($p in @(@('B', 'DemandID'), @('C', 'EventID'), @('D', 'PartID'), @('E', 'Qty'), @('F', 'EffectiveNeedDate'), @('H', 'ShortQty'), @('I', 'CurrentQty'), @('J', 'OnTimeQty'), @('K', 'MissingEtaQty'), @('L', 'LineStatus'), @('M', 'NextAction'))) { ColSorted $p[0] 25 34 'AB' 'rt_LineStatus' $p[1] '' }
    Fmt 'F25:F34' 'yyyy-mm-dd'
    # 남은 날: DaysToNeed n -> D-n, 필요일이 지났으면 D+n (데이터 불완전은 다음 조치 '데이터 확인'으로 보인다)
    $dv = 'INDEX(rt_LineStatus[DaysToNeed],$AB25)'
    F 'G25:G34' "=IF(`$AB25=`"`",`"`",IF($dv=`"`",`"`",IF($dv<0,`"D+`"&-$dv,`"D-`"&$dv)))"
    # 경고 점: 같은 자재의 DQ 행(대응안은 (이벤트, 자재), 실사는 자재)에서 앞의 2건
    for ($r = 25; $r -le 34; $r++) {
        $cond = "IF((dashh_dqpart=INDEX(rt_LineStatus[PartID],`$AB$r))*(((dashh_dqev=`"`")+(dashh_dqev=INDEX(rt_LineStatus[EventID],`$AB$r)))>0),ROW(dashh_dqpart))"
        FA "N$r" "=IF(`$AB$r=`"`",`"`",IFERROR(`"●`"&INDEX(dashh_dqrule,SMALL($cond,1)-ROW(Dashboard!`$AF`$2)+1),`"`"))"
        FA "O$r" "=IF(`$AB$r=`"`",`"`",IFERROR(`"●`"&INDEX(dashh_dqrule,SMALL($cond,1+1)-ROW(Dashboard!`$AF`$2)+1),`"`"))"
    }
    Nm 'dash_risk' 'B25:O34'
    F 'B35' '="표시 "&MIN(COUNT(AB25:AB34),ROWS(B25:B34))&"/"&COUNT(dashh_lskey)&"건"'; $ws.Range('B35').Font.Color = 0x777777

    # ===== 경고 목록 =====
    Title 'B37' '경고 레이어 (DQ_Issues: 오류 > 경고 > 정보, 같은 심각도는 결과 표 순서)'
    T 'B38' '규칙'; T 'C38' '심각도'; T 'D38' '표'; T 'E38' '키'; T 'F38' '내용'
    Hdr 'B38:M38' '계산'
    T 'AC38' '보조: 경고 목록 표 행 번호'
    F 'AC39:AC48' '=IFERROR(ROUND(MOD(SMALL(dashh_dqkey,ROWS(AC$39:AC39)),1)*(ROWS(dashh_dqsev)+1),0),"")'
    foreach ($p in @(@('B', 'RuleID'), @('C', 'Severity'), @('D', 'TableName'), @('E', 'RowKey'), @('F', 'Detail'))) { ColSorted $p[0] 39 48 'AC' 'rt_DQ_Issues' $p[1] '' }
    Nm 'dash_dq' 'B39:F48'
    F 'B49' '="표시 "&MIN(COUNT(AC39:AC48),ROWS(B39:B48))&"/"&COUNT(dashh_dqkey)&"건"'; $ws.Range('B49').Font.Color = 0x777777

    # ===== 대응 비교(우상) =====
    Title 'P10' '대응 비교 (OptionCompare, 부족분을 채우는 안끼리 비교)'
    $t = '안', '이벤트', '자재', '유형', '충족', '지연일 [계산]', '여유일 [계산]', '추가비용 [입력]', '총비용 [계산, 단가 가정 포함]', '배지', '출고 마감일 [계산]', '최저 총비용 [계산]'
    $h = 'P11', 'Q11', 'R11', 'S11', 'T11', 'U11', 'V11', 'W11', 'X11', 'Y11', 'Z11', 'AA11'
    for ($i = 0; $i -lt $h.Count; $i++) { T $h[$i] $t[$i] }
    Hdr 'P11:AA11' '계산'; Hdr 'W11' '입력'
    ColRow 'P' 12 19 'rt_OptionCompare' 'OptionID' '' ''
    foreach ($p in @(@('Q', 'EventID', ''), @('R', 'PartID', ''), @('S', 'OptionType', ''), @('T', 'CoversShortfall', ''), @('U', 'DelayDays', '비교 불가'), @('V', 'MarginDays', '–'), @('W', 'AddCost', ''), @('X', 'TotalCost', '비교 불가'), @('Y', 'Badge', ''))) {
        ColRow $p[0] 12 19 'rt_OptionCompare' $p[1] '$P12' $p[2]
    }
    ColRow 'Z' 12 19 'rt_OptionCompare' 'ShipBy' '$P12' '–'
    Fmt 'Z12:Z19' 'yyyy-mm-dd'
    # 최저 총비용(계약서 6.7): Y만 '최저'로 보인다. 권고가 아니라 가정 단가 기준 비용 최저다
    F 'AA12:AA19' '=IF($P12="","",IF(INDEX(rt_OptionCompare[LowestCost],ROWS(AA$12:AA12))="Y","최저",""))'
    Nm 'dash_opts' 'P12:AA19'
    F 'P20' '="표시 "&MIN(ROWS(rt_OptionCompare),ROWS(P12:P19))&"/"&COUNTIFS(rt_OptionCompare[OptionID],"<>")&"건"'; $ws.Range('P20').Font.Color = 0x777777

    Title 'P22' '손익분기 (Breakeven: 하루 지연 손실이 이 값을 넘으면 비용이 낮은 안이 불리)'
    T 'P23' '저비용 안'; T 'Q23' '고비용 안'; T 'R23' '손익분기 단가 [계산]'
    Hdr 'P23:Z23' '계산'
    ColRow 'P' 24 27 'rt_Breakeven' 'OptionLow' '' ''
    ColRow 'Q' 24 27 'rt_Breakeven' 'OptionHigh' '$P24' ''
    $k = 'ROWS(R$24:R24)'
    F 'R24:R27' "=IF(`$P24=`"`",`"`",IF(ISNUMBER(INDEX(rt_Breakeven[PerDay],$k)),INDEX(rt_Breakeven[PerDay],$k),IF(INDEX(rt_Breakeven[Note],$k)=`"`",`"자료 없음`",INDEX(rt_Breakeven[Note],$k))))"
    Fmt 'R24:R27' '0.00'; $ws.Range('R24:R27').HorizontalAlignment = -4131
    Nm 'dash_be' 'P24:R27'
    F 'P28' '="표시 "&MIN(ROWS(rt_Breakeven),ROWS(P24:P27))&"/"&COUNTIFS(rt_Breakeven[OptionLow],"<>")&"건"'; $ws.Range('P28').Font.Color = 0x777777

    # ===== 리드타임 구성(라벨) =====
    Title 'P30' '리드타임 구성 (라벨. stg_ResponseOptions 정규화 표, 계약서 7장 결과 표 아님)'
    T 'P31' '안'; T 'Q31' '운송 모드'; T 'R31' 'Incoterm'; T 'S31' '운송일'; T 'T31' '통관일'; T 'U31' 'ETA'; T 'V31' 'ETA 상태'
    Hdr 'P31:Z31' '입력'
    ColRow 'P' 32 39 'rt_OptionCompare' 'OptionID' '' ''
    foreach ($p in @(@('Q', 'TransportMode'), @('R', 'Incoterm'), @('S', 'TransitDays'), @('T', 'CustomsDays'), @('U', 'ETA'), @('V', 'EtaStatus'))) {
        $m = "MATCH(`$P32,rt_stg_ResponseOptions[OptionID],0)"; $v = "INDEX(rt_stg_ResponseOptions[$($p[1])],$m)"
        F "$($p[0])32:$($p[0])39" "=IF(`$P32=`"`",`"`",IFERROR(IF($v=`"`",`"–`",$v),`"–`"))"
    }
    Fmt 'U32:U39' 'yyyy-mm-dd'
    Nm 'dash_lead' 'P32:V39'

    # ===== 반납 현황 =====
    Title 'P41' '반납 현황 (Returns 입력 표)'
    T 'P42' '검사 대기'; F 'R42' '=COUNTIFS(Returns[InspectionStatus],"Pending")'; Nm 'dash_ret_pending' 'R42'
    T 'P43' '검사 통과'; F 'R43' '=COUNTIFS(Returns[InspectionStatus],"Passed")'; Nm 'dash_ret_passed' 'R43'
    T 'P44' '검사 불합격'; F 'R44' '=COUNTIFS(Returns[InspectionStatus],"Failed")'; Nm 'dash_ret_failed' 'R44'
    T 'P45' 'Q09 경고(검사 대기 기한 초과)'; F 'U45' '=COUNTIFS(rt_DQ_Issues[RuleID],"Q09")'; Nm 'dash_ret_q09' 'U45'
    $ws.Range('R42:R44').Font.Bold = $true; $ws.Range('U45').Font.Bold = $true; $ws.Range('R42:U45').HorizontalAlignment = -4131
    Hdr 'P42:Q45' '입력'
    T 'P46' '반납'; T 'Q46' '자재'; T 'R46' '수량'; T 'S46' '기한'; T 'T46' '검사 상태'; T 'U46' 'Q09'
    Hdr 'P46:Z46' '입력'
    ColRow 'P' 47 51 'Returns' 'ReturnID' '' ''
    foreach ($p in @(@('Q', 'PartID'), @('R', 'Qty'), @('S', 'DueDate'), @('T', 'InspectionStatus'))) { ColRow $p[0] 47 51 'Returns' $p[1] '$P47' '' }
    F 'U47:U51' '=IF($P47="","",IF(COUNTIFS(rt_DQ_Issues[RuleID],"Q09",rt_DQ_Issues[RowKey],$P47)>0,"Q09 경고",""))'
    Fmt 'S47:S51' 'yyyy-mm-dd'
    Nm 'dash_retlist' 'P47:U51'
    T 'P52' '※ 검사 대기·불합격 반납은 가용 재고에 더하지 않습니다. 반납 Passed·PassedDate가 스냅샷일 초과 ~ 기준일 이하일 때만 가산(계약서 6.2).'
    $ws.Range('P52').Font.Color = 0x555555

    # ===== 주창고 가용(보조 표) =====
    Title 'B51' '주창고 가용 재고 (AvailableNow 보조 표, 계약서 7장 결과 표 아님)'
    T 'B52' '자재'; T 'C52' '가용 수량 [계산]'
    Hdr 'B52:D52' '계산'
    ColRow 'B' 53 58 'rt_AvailableNow' 'PartID' '' ''
    ColRow 'C' 53 58 'rt_AvailableNow' 'AvailableNow' '$B53' ''
    Nm 'dash_avail' 'B53:C58'
    T 'B59' '※ 알려진 단순화(계약서 6.3): Received 대응안은 공용 재고로 들어가 앞 순서 이벤트가 가져갈 수 있습니다.'; $ws.Range('B59').Font.Color = 0x555555

    # ===== 보조 열(경고 점 매핑, 자재 목록) =====
    T 'AD1' '보조: DQ 앞 30행 -> 자재·이벤트'
    F 'AD2:AD31' '=IF(ROWS(AD$2:AD2)>ROWS(rt_DQ_Issues),"",IF(INDEX(rt_DQ_Issues[RuleID],ROWS(AD$2:AD2))="","",INDEX(rt_DQ_Issues[RuleID],ROWS(AD$2:AD2))))'
    F 'AE2:AE31' '=IF(ROWS(AE$2:AE2)>ROWS(rt_DQ_Issues),"",IF(INDEX(rt_DQ_Issues[RowKey],ROWS(AE$2:AE2))="","",INDEX(rt_DQ_Issues[RowKey],ROWS(AE$2:AE2))))'
    F 'AF2:AF31' '=IF(AE2="","",IFERROR(INDEX(rt_OptionCompare[PartID],MATCH(AE2,rt_OptionCompare[OptionID],0)),IFERROR(INDEX(CycleCount[PartID],MATCH(AE2,CycleCount[CountID],0)),"")))'
    F 'AG2:AG31' '=IF(AE2="","",IFERROR(INDEX(rt_OptionCompare[EventID],MATCH(AE2,rt_OptionCompare[OptionID],0)),""))'
    NmF 'dashh_dqrule' '=Dashboard!$AD$2:$AD$31'; NmF 'dashh_dqpart' '=Dashboard!$AF$2:$AF$31'; NmF 'dashh_dqev' '=Dashboard!$AG$2:$AG$31'
    T 'AH1' '보조: 자재 목록'
    T 'AH2' 'ALL'
    for ($r = 3; $r -le 22; $r++) {
        FA "AH$r" "=IFERROR(INDEX(rt_Kpi[Scope],SMALL(IF((rt_Kpi[Metric]=`"KpiFillCurrent`")*(rt_Kpi[Scope]<>`"ALL`")*(rt_Kpi[Scope]<>`"`"),ROW(rt_Kpi[Scope])),ROWS(AH`$3:AH$r))-ROW(Kpi!`$A`$1)),`"`")"
    }
    NmF 'dashh_parts' '=OFFSET(Dashboard!$AH$2,0,0,COUNTIF(Dashboard!$AH$2:$AH$22,"?*"),1)'
    $ws.Range('AB:AI').Font.Color = 0x888888
    try { $v = $ws.Range('B8').Validation; $v.Delete(); [void]$v.Add(3, 1, 1, '=dashh_parts'); $v.InCellDropdown = $true; $v.ShowError = $false } catch { Write-Output "WARN 자재 선택 목록 설정 실패: $($_.Exception.Message)" }

    # ===== 서식: 상태 글자·배지(색만으로 구분하지 않고 글자도 함께 표시) =====
    function CF([string]$rng, [string]$text, [int]$fill, [int]$font) {
        $fc = $ws.Range($rng).FormatConditions.Add(1, 3, "=`"$text`"")
        $fc.Interior.Color = $fill; $fc.Font.Color = $font; $fc.Font.Bold = $true
    }
    foreach ($r in 'E13:E20', 'L25:L34') {
        CF $r '위험' 0xCEC7FF 0x06009C; CF $r '확인 필요' 0x9CEBFF 0x00659C; CF $r '비필수 부족' 0xEDE1D6 0x555555; CF $r '정상' 0xCEEFC6 0x006100
    }
    CF 'M25:M34' '데이터 확인' 0x9CEBFF 0x00659C
    $ws.Range('M25:M34').Font.Bold = $true
    CF 'AA12:AA19' '최저' 0xCEEFC6 0x006100
    CF 'U12:U19' '비교 불가' 0xE6E6E6 0x555555; CF 'X12:X19' '비교 불가' 0xE6E6E6 0x555555
    try { [void]$ws.Range('C13:D20').FormatConditions.AddDatabar() } catch { Write-Output "WARN 데이터 막대 실패: $($_.Exception.Message)" }
    foreach ($b in 'B12:F20', 'H12:M20', 'B24:O34', 'B38:M48', 'P11:AA19', 'P23:Z27', 'P31:Z39', 'P46:Z51', 'B52:D58') {
        $bd = $ws.Range($b).Borders; $bd.Item(12).LineStyle = 1; $bd.Item(12).Color = 0xDDDDDD; $bd.Item(9).LineStyle = 1; $bd.Item(9).Color = 0xBBBBBB
    }
    $ws.Range('B1:AA1').Interior.Color = 0xF7EBDD
    # 머리글이 '[설/정]'처럼 괄호 중간에서 꺾이지 않게: 상단 띠·KPI 머리글은 줄바꿈 없이 옆 빈 칸으로 넘긴다
    foreach ($w in 'B2:Z2', 'B7:Q7') { $ws.Range($w).WrapText = $false }
    foreach ($rr in 2, 7, 11, 24) { $ws.Rows.Item($rr).RowHeight = 28 }

    # 화면 보기(숨김 Excel에서 창이 없을 수 있어 실패해도 계속)
    try { $ws.Activate(); $xl.ActiveWindow.DisplayGridlines = $false; $xl.ActiveWindow.Zoom = 80 } catch {}

    $xl.CalculateFull()
    $err = 0
    foreach ($c in $ws.UsedRange.Cells) { if ($c.Value2 -is [int]) { $err++; Write-Output ("ERRCELL {0} {1}" -f $c.Address($false, $false), $c.Text) } }
    Write-Output "Dashboard 만듦: 오류 셀 $err"
    if ($err -gt 0) { throw "Dashboard에 오류 셀 $err 개(저장하지 않는다)" }
    if (-not $NoSave) { $wb.Save() }
}
catch { [Console]::Error.WriteLine("FAIL: $($_.Exception.Message) @ line $($_.InvocationInfo.ScriptLineNumber)"); $code = 1 }
finally {
    if ($wb) { try { $wb.Close($false) } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($wb) }
    if ($xl) { try { $xl.Quit() } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($xl) }
    [GC]::Collect(); [GC]::WaitForPendingFinalizers()
    if ($xlPid) { Start-Sleep -Milliseconds 500; Stop-Process -Id $xlPid -Force -ErrorAction SilentlyContinue }
}
exit $code
