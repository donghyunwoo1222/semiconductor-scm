<#
CSV -> SCM 통합문서 입력 표 10개 적재 (이슈 #5, 계약서 5장).

  powershell -NoProfile -File "verify/load_csv.ps1" -Workbook "work/s5/SCM_Workbench.xlsx" -CsvDir "data/csv/golden/S0" -Create

-Create : 새 통합문서를 만든다(같은 경로 파일이 있으면 교체). 없으면 기존 파일의 표 내용만 지우고 다시 쓴다(표는 유지, 멱등).
종료 코드: 0 성공 / 1 실패(헤더 불일치, 파일 없음, COM 오류 등. 헤더 오류면 파일을 열기 전에 끝나므로 통합문서는 바뀌지 않는다).
-Alt : 대체 스키마 모드(#13). CSV 헤더(원천 열 이름)를 표 머리글로 쓰고 모든 셀을 텍스트로 적재한다(날짜·정수 변환 없음. 변환은 쿼리가 ColumnMap/ValueMap으로 한다).
       표준 모드는 표 머리글을 계약서 열 이름으로 다시 써서 대체 스키마 잔재를 지운다.
날짜는 InvariantCulture 고정 파싱. 변환 실패 값은 원문 텍스트로 적재하고 경고만 낸다(격리는 #6).
Excel은 숨김으로 띄우고 키 입력은 쓰지 않는다.
#>
param(
    [Parameter(Mandatory)][string]$Workbook,
    [Parameter(Mandatory)][string]$CsvDir,
    [switch]$Create,
    [switch]$Alt
)
$ErrorActionPreference = 'Stop'
$inv = [Globalization.CultureInfo]::InvariantCulture

# 표 이름 -> 열 순서(계약서 5장). 형식: D=날짜, I=정수, 나머지=텍스트. (check_workbook.ps1은 이 표를 일부러 복제해 독립 대조한다)
$Schema = [ordered]@{
    Events          = 'EventID:T EventName:T InstallDate:D Status:T Priority:I'
    Demand          = 'DemandID:T EventID:T PartID:T Qty:I NeedDate:D IsRequired:T'
    Inventory       = 'PartID:T CenterID:T OnHandQty:I ReserveQty:I SnapshotDate:D'
    Inbound         = 'InboundID:T PartID:T CenterID:T OpenQty:I ReceivedQty:I ETA:D EtaStatus:T Status:T ReceivedDate:D TransportMode:T Incoterm:T TransitDays:I CustomsDays:I ShipDate:D'
    Returns         = 'ReturnID:T PartID:T CenterID:T Qty:I DueDate:D InspectionStatus:T PassedDate:D'
    CycleCount      = 'CountID:T PartID:T CenterID:T CountDate:D BookQty:I CountQty:I'
    ResponseOptions = 'OptionID:T EventID:T PartID:T OptionType:T SourceCenterID:T Qty:I ETA:D EtaStatus:T ShipDate:D TransportMode:T Incoterm:T TransitDays:I CustomsDays:I AddCost:I RevisedNeedDate:D RevisedInstallDate:D ReceivedDate:D Owner:T ConfirmBy:T Status:T'
    Settings        = 'Key:T Value:T Note:T'
    ColumnMap       = 'TableName:T StandardColumn:T SourceColumn:T'
    ValueMap        = 'TableName:T Column:T SourceValue:T StandardValue:T'
}
$Spec = [ordered]@{}
foreach ($t in $Schema.Keys) {
    $cols = $Schema[$t] -split ' ' | ForEach-Object { $n, $k = $_ -split ':'; [pscustomobject]@{ Name = $n; Kind = $k } }
    $Spec[$t] = @($cols)
}

function Resolve-Abs([string]$p) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($p) }
function Fail([string]$m) { [Console]::Error.WriteLine("FAIL: $m"); exit 1 }

$WbPath = Resolve-Abs $Workbook
$CsvRoot = Resolve-Abs $CsvDir

# --- 1. Excel을 열기 전에 CSV 10개를 전부 읽고 헤더를 검증한다 ---
$Data = @{}
$Warn = 0
foreach ($t in @($Spec.Keys)) {
    $f = Join-Path $CsvRoot "$t.csv"
    if (-not (Test-Path -LiteralPath $f)) { Fail "CSV 없음: $f" }
    $head = (Get-Content -LiteralPath $f -Encoding UTF8 -TotalCount 1).TrimStart([char]0xFEFF)
    if ($Alt) {   # 대체 스키마: 열 수만 표준과 같으면 되고 이름은 CSV 헤더 그대로, 종류는 전부 텍스트
        $hn = @($head -split ',')
        if ($hn.Count -ne $Spec[$t].Count) { Fail "$t.csv 열 수 불일치(대체 스키마도 열 수는 같아야 한다): 기대 $($Spec[$t].Count), 실제 $($hn.Count)" }
        if (@($hn | Select-Object -Unique).Count -ne $hn.Count -or @($hn | Where-Object { $_ -eq '' }).Count) { Fail "$t.csv 헤더에 중복·빈 이름: $head" }
        $Spec[$t] = @($hn | ForEach-Object { [pscustomobject]@{ Name = $_; Kind = 'T' } })
    }
    else {
        $want = ($Spec[$t].Name) -join ','
        if ($head -ne $want) { Fail "$t.csv 헤더 불일치`n  기대: $want`n  실제: $head" }
    }
    $rows = @(Import-Csv -LiteralPath $f -Encoding UTF8)
    $cols = $Spec[$t]
    $arr = New-Object 'object[,]' $rows.Count, $cols.Count
    $raw = New-Object System.Collections.Generic.List[string]   # 원문 텍스트로 둘 셀 "행,열"(0부터)
    for ($r = 0; $r -lt $rows.Count; $r++) {
        for ($c = 0; $c -lt $cols.Count; $c++) {
            $s = $rows[$r].($cols[$c].Name)
            if ([string]::IsNullOrEmpty($s)) { continue }   # 빈 문자열 -> 빈 셀
            switch ($cols[$c].Kind) {
                'D' {
                    $d = [datetime]::MinValue
                    if ([datetime]::TryParseExact($s, 'yyyy-MM-dd', $inv, 'None', [ref]$d)) { $arr[$r, $c] = $d.ToOADate() }
                    else { $arr[$r, $c] = $s; $raw.Add("$r,$c"); $Warn++; Write-Warning "$t 행$($r+2) $($cols[$c].Name): 날짜 형식 오류 '$s' -> 원문 텍스트로 적재" }
                }
                'I' {
                    $n = [long]0
                    if ([long]::TryParse($s, 'AllowLeadingSign', $inv, [ref]$n)) { $arr[$r, $c] = [double]$n }
                    else { $arr[$r, $c] = $s; $raw.Add("$r,$c"); $Warn++; Write-Warning "$t 행$($r+2) $($cols[$c].Name): 정수 형식 오류 '$s' -> 원문 텍스트로 적재" }
                }
                default { $arr[$r, $c] = $s }
            }
        }
    }
    $Data[$t] = @{ Arr = $arr; N = $rows.Count; Raw = $raw }
}

# --- 2. Excel 적재 ---
Add-Type -Namespace W -Name U -MemberDefinition '[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);'
$xl = $null; $wb = $null; $xlPid = [uint32]0; $code = 0
try {
    if ($Create) { New-Item -ItemType Directory -Force -Path (Split-Path -Parent $WbPath) | Out-Null }
    elseif (-not (Test-Path -LiteralPath $WbPath)) { throw "통합문서 없음(새로 만들려면 -Create): $WbPath" }

    $xl = New-Object -ComObject Excel.Application
    $xl.Visible = $false; $xl.DisplayAlerts = $false; $xl.ScreenUpdating = $false; $xl.EnableEvents = $false
    [void][W.U]::GetWindowThreadProcessId([IntPtr]$xl.Hwnd, [ref]$xlPid)

    if ($Create) {
        $wb = $xl.Workbooks.Add()
        $old = @($wb.Worksheets | ForEach-Object { $_ })
        foreach ($t in $Spec.Keys) {
            $ws = $wb.Worksheets.Add([Type]::Missing, $wb.Worksheets.Item($wb.Worksheets.Count))
            $ws.Name = "in_$t"
            $cols = $Spec[$t]
            for ($c = 0; $c -lt $cols.Count; $c++) { $ws.Cells.Item(1, $c + 1).NumberFormat = '@'; $ws.Cells.Item(1, $c + 1).Value2 = $cols[$c].Name }
            $rng = $ws.Range($ws.Cells.Item(1, 1), $ws.Cells.Item(2, $cols.Count))
            $lo = $ws.ListObjects.Add(1, $rng, [Type]::Missing, 1)
            $lo.Name = $t
        }
        foreach ($s in $old) { $s.Delete() }
    }
    else {
        $wb = $xl.Workbooks.Open($WbPath)
        if ($wb.ReadOnly) { throw "읽기 전용으로 열렸다(다른 Excel이 같은 파일을 열고 있을 수 있음): $WbPath" }
    }

    # 표 존재 확인 후 머리글을 쓴다(표준 모드 = 계약서 이름, Alt 모드 = CSV 헤더). 쓴 뒤 다시 읽어 같은지 본다(Excel은 중복 이름에 숫자를 붙인다)
    foreach ($t in $Spec.Keys) {
        $lo = $null
        try { $lo = $wb.Worksheets.Item("in_$t").ListObjects.Item($t) } catch {}
        if (-not $lo) { throw "시트 in_$t 또는 표 $t 없음" }
        if ($lo.ListColumns.Count -ne $Spec[$t].Count) { throw "표 $t 열 수가 다름: 표 $($lo.ListColumns.Count), 기대 $($Spec[$t].Count)" }
        $ws0 = $lo.Parent
        for ($c = 0; $c -lt $Spec[$t].Count; $c++) { $h = $ws0.Cells.Item(1, $c + 1); $h.NumberFormat = '@'; $h.Value2 = $Spec[$t][$c].Name }
        $have = (@($lo.HeaderRowRange.Value2) | ForEach-Object { "$_" }) -join ','
        if ($have -ne (($Spec[$t].Name) -join ',')) { throw "표 $t 머리글을 쓰지 못했다: $have" }
    }

    foreach ($t in $Spec.Keys) {
        $lo = $wb.Worksheets.Item("in_$t").ListObjects.Item($t)
        $ws = $lo.Parent; $cols = $Spec[$t]; $n = $Data[$t].N
        if ($lo.DataBodyRange -ne $null) { [void]$lo.DataBodyRange.Delete() }   # 행 삭제(표 객체는 유지)
        if ($n -gt 0) {
            $lo.Resize($ws.Range($ws.Cells.Item(1, 1), $ws.Cells.Item($n + 1, $cols.Count)))
            for ($c = 0; $c -lt $cols.Count; $c++) {
                $body = $ws.Range($ws.Cells.Item(2, $c + 1), $ws.Cells.Item($n + 1, $c + 1))
                $body.NumberFormat = switch ($cols[$c].Kind) { 'D' { 'yyyy-mm-dd' } 'I' { '0' } default { '@' } }
            }
            foreach ($rc in $Data[$t].Raw) { $a, $b = $rc -split ','; $ws.Cells.Item([int]$a + 2, [int]$b + 1).NumberFormat = '@' }
            $dst = $ws.Range($ws.Cells.Item(2, 1), $ws.Cells.Item($n + 1, $cols.Count))
            $vals = New-Object 'object[,]' $n, $cols.Count
            for ($r = 0; $r -lt $n; $r++) { for ($c = 0; $c -lt $cols.Count; $c++) { $v = $Data[$t].Arr[$r, $c]; if ($v -is [double]) { $vals[$r, $c] = [double]$v } else { $vals[$r, $c] = $v } } }
            # 2차원 배열을 한 번에 쓴다. 이 환경(PS 5.1)에서 Value2 대입은 숫자 배열에서 형식 변환 오류가 나서 Value를 쓴다(값은 같다).
            $dst.Value = $vals
        }
        [void]$ws.Columns.AutoFit()
    }
    $wb.SaveAs($WbPath, 51) | Out-Null
    $summary = ($Spec.Keys | ForEach-Object { "$_=$($Data[$_].N)" }) -join ' '
    Write-Output "OK 적재 완료: $summary (경고 $Warn)"
}
catch { [Console]::Error.WriteLine("FAIL: $($_.Exception.Message) @ line $($_.InvocationInfo.ScriptLineNumber)"); $code = 1 }
finally {
    if ($wb) { try { $wb.Close($false) } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($wb) }
    if ($xl) { try { $xl.Quit() } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($xl) }
    [GC]::Collect(); [GC]::WaitForPendingFinalizers()
    if ($xlPid) { Start-Sleep -Milliseconds 500; Stop-Process -Id $xlPid -Force -ErrorAction SilentlyContinue }   # 우리가 띄운 Excel만 정리
}
exit $code
