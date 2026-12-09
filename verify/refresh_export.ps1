<#
통합문서를 한꺼번에 새로 고치고(RefreshAll) 결과 표 8개를 CSV로 내보낸다 (이슈 #12). run_regression.ps1이 상태마다 자식 프로세스로 부른다.

  powershell -NoProfile -File "verify/refresh_export.ps1" -Workbook "work/reg/SCM_Workbench.xlsx" -OutDir "out/regression/S0/query" [-MaxRetry 3] [-PidFile <경로>] [-LogFile <경로>]

- 백그라운드 새로 고침을 끈다(연결·쿼리 표 BackgroundQuery=False, DisplayAlerts=False). RefreshAll 뒤 CalculateUntilAsyncQueriesDone으로 끝날 때까지 기다린다.
- Excel이 가끔 내는 HRESULT 0x80040E4E(새 로고침 간헐 오류)는 최대 MaxRetry번 다시 시도하고 시도 횟수·오류를 LogFile에 기록한다. 다른 오류는 바로 실패.
- 표는 통합문서 시트 이름과 같다. CSV는 UTF-8(BOM 없음), 날짜 yyyy-MM-dd, 숫자는 왕복 형식(R). 빈 셀은 빈 문자열, 오류 셀은 #ERR. 통합문서는 저장하지 않는다.
- (#13) 새로 고침 전에 결과 표 8개의 셀 내용을 비운다. RefreshAll은 쿼리 오류(예: 필수 열 없음)를 예외로 내지 않고 이전 결과를 그대로 두기 때문에, 비우지 않으면 실패한 새로 고침이 직전 사례의 결과로 "성공"처럼 보인다. 비운 뒤 Kpi 표(항상 ALL 행이 있다)가 비어 있으면 실패로 보고 그 표를 한 번 더 새로 고쳐 오류 메시지를 LogFile에 남긴다.
- (#14) -DashDir <폴더> : 새로 고침 뒤 같은 Excel 세션에서 Dashboard 시트의 dash_* 값을 내보내고(dash_lib.ps1) AvailableNow 표도 결과 CSV 폴더에 AvailableNow.csv로 내보낸다. 오류 셀·#### 가 있으면 실패. -SaveCopyAs <경로> : 새로 고친 통합문서를 그 경로에 사본으로 저장(작업 사본은 그대로).
- PidFile에 우리가 띄운 Excel PID를 적는다(부모가 시간 초과 때 정리하려고). 끝나면 우리 Excel만 정리한다.
종료 코드: 0 성공 / 1 실패. LogFile 마지막 줄: RESULT attempts=N retries=K status=OK|FAIL ...
#>
param(
    [Parameter(Mandatory)][string]$Workbook,
    [Parameter(Mandatory)][string]$OutDir,
    [int]$MaxRetry = 3,
    [string]$PidFile,
    [string]$LogFile,
    [string]$DashDir,
    [string]$SaveCopyAs
)
$ErrorActionPreference = 'Stop'
if ($DashDir) { . (Join-Path $PSScriptRoot 'dash_lib.ps1') }
$inv = [Globalization.CultureInfo]::InvariantCulture
$utf8 = New-Object Text.UTF8Encoding($false)
function Resolve-Abs([string]$p) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($p) }
$Tables = 'Allocation', 'LineStatus', 'EventStatus', 'ResidualSupply', 'OptionCompare', 'Breakeven', 'Kpi', 'DQ_Issues'
$WbPath = Resolve-Abs $Workbook
$Out = Resolve-Abs $OutDir
$log = New-Object System.Collections.Generic.List[string]
function Log([string]$m) { $script:log.Add($m); Write-Output $m }
function Save-Log { if ($LogFile) { [IO.File]::WriteAllText((Resolve-Abs $LogFile), (($script:log -join "`n") + "`n"), $utf8) } }

Add-Type -Namespace W -Name U3 -MemberDefinition '[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);'
$xl = $null; $wb = $null; $xlPid = [uint32]0; $code = 0; $kpiRows = -1; $attempts = 0; $retries = 0; $status = 'FAIL'
try {
    if (-not (Test-Path -LiteralPath $WbPath)) { throw "통합문서 없음: $WbPath" }
    $xl = New-Object -ComObject Excel.Application
    $xl.Visible = $false; $xl.DisplayAlerts = $false; $xl.ScreenUpdating = $false; $xl.EnableEvents = $false
    [void][W.U3]::GetWindowThreadProcessId([IntPtr]$xl.Hwnd, [ref]$xlPid)
    if ($PidFile) { [IO.File]::WriteAllText((Resolve-Abs $PidFile), "$xlPid", $utf8) }
    $wb = $xl.Workbooks.Open($WbPath)
    foreach ($c in @($wb.Connections | ForEach-Object { $_ })) { try { $c.OLEDBConnection.BackgroundQuery = $false } catch {} }
    foreach ($ws in @($wb.Worksheets | ForEach-Object { $_ })) { foreach ($lo in @($ws.ListObjects | ForEach-Object { $_ })) { try { $lo.QueryTable.BackgroundQuery = $false } catch {} } }

    # 이전 결과 비우기(위 설명). 표 안의 빈 행은 내보내기에서 건너뛴다
    $clearFail = @()
    $clearTables = if ($DashDir) { $Tables + 'AvailableNow' + 'stg_ResponseOptions' } else { $Tables }
    foreach ($n in $clearTables) { try { $b = $wb.Worksheets.Item($n).ListObjects.Item(1).DataBodyRange; if ($b) { [void]$b.ClearContents() } } catch { $clearFail += "$n($($_.Exception.Message -replace '\s+', ' '))" } }
    if ($clearFail.Count) { throw "결과 표 비우기 실패(이전 결과가 남아 성공처럼 보일 수 있다): $($clearFail -join '; ')" }

    # RefreshAll. 0x80040E4E는 다시 시도한다(이월 항목: 간헐 오류 원인은 확인하지 못했고 재시도로만 처리한다).
    while ($true) {
        $attempts++
        try { $wb.RefreshAll(); $xl.CalculateUntilAsyncQueriesDone(); Log "refresh attempt=$attempts OK"; break }
        catch {
            $hr = '{0:X8}' -f $_.Exception.HResult
            $msg = $_.Exception.Message -replace '\s+', ' '
            if (($hr -eq '80040E4E' -or $msg -match '80040E4E') -and $retries -lt $MaxRetry) { $retries++; Log "refresh attempt=$attempts HRESULT=0x80040E4E 재시도 $retries/$MaxRetry : $msg"; Start-Sleep -Seconds 2; continue }
            throw "RefreshAll 실패(attempt=$attempts HRESULT=0x$hr): $msg"
        }
    }

    New-Item -ItemType Directory -Force -Path $Out | Out-Null
    $errCells = 0
    $expTables = if ($DashDir) { $Tables + 'AvailableNow' } else { $Tables }
    foreach ($n in $expTables) {
        $ws = $wb.Worksheets.Item($n)
        $ur = $ws.UsedRange; $nr = $ur.Rows.Count; $nc = $ur.Columns.Count
        $lines = New-Object System.Collections.Generic.List[string]; $rows = 0
        for ($r = 1; $r -le $nr; $r++) {
            $cells = New-Object System.Collections.Generic.List[string]; $any = $false
            for ($c = 1; $c -le $nc; $c++) {
                $cell = $ur.Cells.Item($r, $c); $v = $cell.Value2; $s = ''
                if ($null -ne $v) {
                    $any = $true
                    if ($v -is [int]) { $s = '#ERR'; $errCells++ }
                    elseif ($v -is [double] -and ([string]$cell.NumberFormat) -match 'y') {
                        $d0 = if ($v -lt 61) { $v + 1 } else { $v }   # 1900-02-29 버그 보정(inject_queries.ps1과 같음)
                        $s = [datetime]::FromOADate($d0).ToString('yyyy-MM-dd', $inv) }
                    elseif ($v -is [double]) { $s = $v.ToString('R', $inv) }
                    else { $s = [string]$v }
                }
                if ($s -match '[",\r\n]') { $s = '"' + ($s -replace '"', '""') + '"' }
                $cells.Add($s)
            }
            if ($r -eq 1 -or $any) { $lines.Add(($cells -join ',')); if ($r -gt 1) { $rows++ } }
        }
        [IO.File]::WriteAllText((Join-Path $Out "$n.csv"), (($lines -join "`n") + "`n"), $utf8)
        if ($n -eq 'Kpi') { $kpiRows = $rows }
        Log ("export {0} rows={1}" -f $n, $rows)
    }
    if ($errCells -gt 0) { throw "내보낸 표에 오류 셀 $errCells 개(#ERR)" }
    if ($kpiRows -eq 0) {
        $why = ''
        try { [void]$wb.Worksheets.Item('Kpi').ListObjects.Item(1).QueryTable.Refresh($false) } catch { $why = $_.Exception.Message -replace '\s+', ' ' }
        throw "새로 고침 실패: Kpi 표가 비었다(쿼리 오류로 결과가 만들어지지 않음). $why"
    }
    if ($DashDir) {
        $xl.CalculateFull()
        $d = Export-Dashboard $wb (Resolve-Abs $DashDir) ''
        Log ("dashboard errors={0} hash={1} today_now={2} numeric_consts={3} missing_names={4}" -f $d.Errors, $d.Hash, $d.TodayNow, $d.Consts, $d.Missing)
        if ($d.Errors -or $d.Hash -or $d.TodayNow -or $d.Consts -or $d.Missing) { throw "대시보드 점검 실패(오류 셀 $($d.Errors), ####  $($d.Hash), TODAY/NOW $($d.TodayNow), 숫자 상수 $($d.Consts), 없는 이름 $($d.Missing))" }
    }
    if ($SaveCopyAs) { $sp = Resolve-Abs $SaveCopyAs; New-Item -ItemType Directory -Force -Path (Split-Path -Parent $sp) | Out-Null; $wb.SaveCopyAs($sp); Log "사본 저장: $sp" }
    $status = 'OK'
}
catch { Log "FAIL: $($_.Exception.Message) @ line $($_.InvocationInfo.ScriptLineNumber)"; $code = 1 }
finally {
    Log "RESULT attempts=$attempts retries=$retries status=$status"
    Save-Log
    if ($wb) { try { $wb.Close($false) } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($wb) }
    if ($xl) { try { $xl.Quit() } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($xl) }
    [GC]::Collect(); [GC]::WaitForPendingFinalizers()
    if ($xlPid) { Start-Sleep -Milliseconds 500; Stop-Process -Id $xlPid -Force -ErrorAction SilentlyContinue }
}
exit $code
