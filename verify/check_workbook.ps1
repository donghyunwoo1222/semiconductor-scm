<#
적재된 통합문서를 원본 CSV와 대조한다 (이슈 #5). 통합문서는 읽기 전용으로 열고 저장하지 않는다.

  powershell -NoProfile -File "verify/check_workbook.ps1" -Workbook "work/s5/SCM_Workbench.xlsx" -CsvDir "data/csv/golden/S0"

표마다 `MATCH <표> 행수=N` 또는 `MISMATCH <표> ...`를 출력한다. 모두 MATCH면 종료 코드 0, 하나라도 아니면 1.
대조 항목: 시트 in_<표>·표 이름·헤더(열 이름과 순서)·행 수·셀 값(날짜는 yyyy-MM-dd로 다시 직렬화)·열 서식.
-Alt : 대체 스키마 모드(#13). 머리글은 CSV 헤더와 같아야 하고 모든 열이 텍스트('@')이며 셀 값이 CSV 문자열 그대로여야 한다(열 수는 표준과 같아야 한다).
열 정의는 load_csv.ps1과 일부러 따로 적었다(적재기의 정의가 틀려도 잡기 위해).
#>
param(
    [Parameter(Mandatory)][string]$Workbook,
    [Parameter(Mandatory)][string]$CsvDir,
    [switch]$Alt
)
$ErrorActionPreference = 'Stop'
$inv = [Globalization.CultureInfo]::InvariantCulture

$Dates = @{
    Events = 'InstallDate'; Demand = 'NeedDate'; Inventory = 'SnapshotDate'; Inbound = 'ETA ReceivedDate ShipDate'
    Returns = 'DueDate PassedDate'; CycleCount = 'CountDate'; ResponseOptions = 'ETA ShipDate RevisedNeedDate RevisedInstallDate ReceivedDate'
}
$Ints = @{
    Events = 'Priority'; Demand = 'Qty'; Inventory = 'OnHandQty ReserveQty'; Inbound = 'OpenQty ReceivedQty TransitDays CustomsDays'
    Returns = 'Qty'; CycleCount = 'BookQty CountQty'; ResponseOptions = 'Qty TransitDays CustomsDays AddCost'
}
$Heads = [ordered]@{
    Events          = 'EventID EventName InstallDate Status Priority'
    Demand          = 'DemandID EventID PartID Qty NeedDate IsRequired'
    Inventory       = 'PartID CenterID OnHandQty ReserveQty SnapshotDate'
    Inbound         = 'InboundID PartID CenterID OpenQty ReceivedQty ETA EtaStatus Status ReceivedDate TransportMode Incoterm TransitDays CustomsDays ShipDate'
    Returns         = 'ReturnID PartID CenterID Qty DueDate InspectionStatus PassedDate'
    CycleCount      = 'CountID PartID CenterID CountDate BookQty CountQty'
    ResponseOptions = 'OptionID EventID PartID OptionType SourceCenterID Qty ETA EtaStatus ShipDate TransportMode Incoterm TransitDays CustomsDays AddCost RevisedNeedDate RevisedInstallDate ReceivedDate Owner ConfirmBy Status'
    Settings        = 'Key Value Note'
    ColumnMap       = 'TableName StandardColumn SourceColumn'
    ValueMap        = 'TableName Column SourceValue StandardValue'
}

function Resolve-Abs([string]$p) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($p) }
$WbPath = Resolve-Abs $Workbook; $CsvRoot = Resolve-Abs $CsvDir
if (-not (Test-Path -LiteralPath $WbPath)) { [Console]::Error.WriteLine("FAIL: 통합문서 없음: $WbPath"); exit 1 }

Add-Type -Namespace W -Name U -MemberDefinition '[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);'
$xl = $null; $wb = $null; $xlPid = [uint32]0; $bad = 0
try {
    $xl = New-Object -ComObject Excel.Application
    $xl.Visible = $false; $xl.DisplayAlerts = $false
    [void][W.U]::GetWindowThreadProcessId([IntPtr]$xl.Hwnd, [ref]$xlPid)
    $wb = $xl.Workbooks.Open($WbPath, 0, $true)   # ReadOnly

    foreach ($t in $Heads.Keys) {
        $err = New-Object System.Collections.Generic.List[string]
        $names = $Heads[$t] -split ' '
        if ($Alt) {
            $f0 = Join-Path $CsvRoot "$t.csv"
            if (-not (Test-Path -LiteralPath $f0)) { $err.Add("CSV 없음: $f0") }
            else { $hn = @((Get-Content -LiteralPath $f0 -Encoding UTF8 -TotalCount 1).TrimStart([char]0xFEFF) -split ','); if ($hn.Count -ne $names.Count) { $err.Add("CSV 열 수 $($hn.Count) (표준 $($names.Count))") } else { $names = $hn } }
            $dateCols = @(); $intCols = @()
        }
        else { $dateCols = @($Dates[$t] -split ' ' | Where-Object { $_ }); $intCols = @($Ints[$t] -split ' ' | Where-Object { $_ }) }
        $lo = $null
        try { $lo = $wb.Worksheets.Item("in_$t").ListObjects.Item($t) } catch {}
        if (-not $lo) { $err.Add("시트 in_$t 또는 표 $t 없음") }
        elseif ($err.Count) { }
        else {
            $have = @($lo.HeaderRowRange.Value2) | ForEach-Object { "$_" }
            if (($have -join ' ') -ne ($names -join ' ')) { $err.Add("헤더 다름: $($have -join ',')") }
            $f = Join-Path $CsvRoot "$t.csv"
            $csvHead = (Get-Content -LiteralPath $f -Encoding UTF8 -TotalCount 1).TrimStart([char]0xFEFF)
            if ($csvHead -ne ($names -join ',')) { $err.Add("CSV 헤더가 계약서와 다름: $csvHead") }
            if ($Alt -and $err.Count) { $names = @() }
            $rows = @(Import-Csv -LiteralPath $f -Encoding UTF8)
            $body = $lo.DataBodyRange
            $n = if ($body -eq $null) { 0 } else { $body.Rows.Count }
            if ($n -ne $rows.Count) { $err.Add("행 수 다름: 표 $n, CSV $($rows.Count)") }
            elseif ($n -gt 0) {
                $v = $body.Value2
                if ($n -eq 1 -and $names.Count -eq 1) { $v = ,@($v) }
                for ($c = 0; $c -lt $names.Count -and $err.Count -lt 5; $c++) {
                    $col = $names[$c]
                    $fmt = $lo.ListColumns.Item($c + 1).DataBodyRange.NumberFormat
                    $wantFmt = if ($dateCols -contains $col) { 'yyyy-mm-dd' } elseif ($intCols -contains $col) { '0' } else { '@' }
                    # 변환 실패 값만 원문 텍스트 셀이라 서식이 섞일 수 있다(DBNull은 서식이 한 가지가 아님). 한 가지일 때만 비교.
                    if ($fmt -is [string] -and $fmt -ne $wantFmt) { $err.Add("열 $col 서식 '$fmt' (기대 '$wantFmt')") }
                    for ($r = 0; $r -lt $n -and $err.Count -lt 5; $r++) {
                        $cell = $v[($r + 1), ($c + 1)]; $want = [string]$rows[$r].$col
                        $got = if ($cell -eq $null) { '' } else { [string]$cell }
                        if ($cell -is [double]) {
                            if ($dateCols -contains $col) { $got = [datetime]::FromOADate($cell).ToString('yyyy-MM-dd', $inv) }
                            elseif ($intCols -contains $col) { $got = $cell.ToString('0', $inv) }
                            else { $got = $cell.ToString('R', $inv) }   # 텍스트 열에 숫자가 들어간 것(서식 오류) -> 아래서 불일치로 잡힘
                        }
                        if ($got -cne $want) { $err.Add("행$($r+2) 열 ${col}: 표 '$got' / CSV '$want'") }
                    }
                }
            }
            if ($err.Count -eq 0) { $rowN = $n }
        }
        if ($err.Count -eq 0) { Write-Output "MATCH $t 행수=$rowN" }
        else { $bad++; Write-Output "MISMATCH $t : $($err -join ' | ')" }
    }
}
catch { [Console]::Error.WriteLine("FAIL: $($_.Exception.Message)"); $bad++ }
finally {
    if ($wb) { try { $wb.Close($false) } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($wb) }
    if ($xl) { try { $xl.Quit() } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($xl) }
    [GC]::Collect(); [GC]::WaitForPendingFinalizers()
    if ($xlPid) { Start-Sleep -Milliseconds 500; Stop-Process -Id $xlPid -Force -ErrorAction SilentlyContinue }
}
if ($bad -gt 0) { Write-Output "RESULT FAIL ($bad)"; exit 1 }
Write-Output 'RESULT ALL MATCH'; exit 0
