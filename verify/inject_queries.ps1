<#
Power Query 쿼리(pq/*.pq)를 통합문서 작업 사본에 주입하고 새로 고친다 (이슈 #6).

  powershell -NoProfile -File "verify/inject_queries.ps1" -Workbook "work/s6/SCM_Workbench.xlsx" -PqDir pq [-DumpDir work/s6/out/S0] [-Diag] [-NoSave]

- 기존 stg_*·Quarantine·배정 단계(#7)·diag_* 시트, 연결, 쿼리를 모두 지우고 다시 주입한다(멱등). 입력 표(in_*)는 건드리지 않는다.
- 주입 순서: fn_* -> Cfg -> prep_* -> stg_* -> Quarantine -> 배정 5개(OptionActive, DemandSorted, AvailableNowDetail, AvailableNow, Allocation). stg_*·Quarantine·배정 5개는 시트 표로 적재하고 나머지는 연결 전용.
- -Diag : 검증용 쿼리 diag_Cfg(Cfg 값), diag_Rows(쿼리별 행 수·오류 메시지)를 추가로 적재한다(pq/에 두지 않는 임시 쿼리).
- -DumpDir : 적재된 표를 <쿼리명>.csv(UTF-8, 날짜 yyyy-MM-dd)로 내보내고, 새로 고침 오류는 _errors.txt에 쓴다.
- -NoSave : 저장하지 않는다.
종료 코드: 0 전부 성공 / 1 새로 고침 오류가 있거나 실패. 새로 고침은 백그라운드를 끄고 CalculateUntilAsyncQueriesDone을 부른다(env-check E3).
Excel은 숨김으로 띄우고 키 입력은 쓰지 않는다. 끝나면 우리가 띄운 Excel만 정리한다.
같은 통합문서를 다른 Excel이 열고 있으면 읽기 전용으로 열려 실패 처리한다.
#>
param(
    [Parameter(Mandatory)][string]$Workbook,
    [string]$PqDir = 'pq',
    [string]$DumpDir,
    [switch]$Diag,
    [switch]$NoSave
)
$ErrorActionPreference = 'Stop'
$inv = [Globalization.CultureInfo]::InvariantCulture
function Resolve-Abs([string]$p) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($p) }
function Fail([string]$m) { [Console]::Error.WriteLine("FAIL: $m"); exit 1 }

$WbPath = Resolve-Abs $Workbook
$PqRoot = Resolve-Abs $PqDir
if (-not (Test-Path -LiteralPath $WbPath)) { Fail "통합문서 없음: $WbPath" }

# --- 1. 쿼리 파일을 Excel을 열기 전에 읽는다(UTF-8) ---
$files = @(Get-ChildItem -LiteralPath $PqRoot -Filter *.pq)
if ($files.Count -eq 0) { Fail "pq 파일 없음: $PqRoot" }
# 배정 단계(#7) 출력 쿼리: 의존 순서대로 주입하고 모두 시트 표로 적재한다
$AllocNames = @('OptionActive', 'DemandSorted', 'AvailableNowDetail', 'AvailableNow', 'Allocation', 'LineStatus', 'EventStatus', 'ResidualSupply', 'Kpi', 'OptionBase', 'OptionCompare', 'Breakeven', 'OptionTransition', 'DQ_Rules', 'IngestNotes', 'DQ_Found', 'DQ_Issues', 'LineIncomplete')
function Order([string]$n) { if ($n -like 'fn_*') { 0 } elseif ($n -eq 'Cfg') { 1 } elseif ($n -like 'prep_*') { 2 } elseif ($n -like 'stg_*') { 3 } elseif ($AllocNames -contains $n) { 5 + [array]::IndexOf($AllocNames, $n) } else { 4 } }
$queries = @($files | ForEach-Object { [pscustomobject]@{ Name = $_.BaseName; Formula = [IO.File]::ReadAllText($_.FullName, (New-Object Text.UTF8Encoding($false))) } } |
    Sort-Object @{ Expression = { Order $_.Name } }, Name)
$loadNames = @($queries | Where-Object { $_.Name -like 'stg_*' -or $_.Name -eq 'Quarantine' -or $AllocNames -contains $_.Name } | ForEach-Object { $_.Name })

if ($Diag) {
    $queries += [pscustomobject]@{ Name = 'diag_Cfg'; Formula = @'
let r = Record.ToTable(Cfg),
    t = Table.TransformColumns(r, {{"Value", (x) => if x is date then Date.ToText(x, [Format = "yyyy-MM-dd", Culture = "en-US"]) else Text.From(x, "en-US")}})
in t
'@ }
    $queries += [pscustomobject]@{ Name = 'diag_Rows'; Formula = @'
let
    f = (n as text, t as record) as list => {n, if t[HasError] then null else t[Value], if t[HasError] then t[Error][Message] else null},
    rows = {
        f("Cfg", try Record.FieldCount(Cfg)),
        f("stg_Events", try Table.RowCount(stg_Events)),
        f("stg_Demand", try Table.RowCount(stg_Demand)),
        f("stg_Inventory", try Table.RowCount(stg_Inventory)),
        f("stg_Inbound", try Table.RowCount(stg_Inbound)),
        f("stg_Returns", try Table.RowCount(stg_Returns)),
        f("stg_CycleCount", try Table.RowCount(stg_CycleCount)),
        f("stg_ResponseOptions", try Table.RowCount(stg_ResponseOptions)),
        f("Quarantine", try Table.RowCount(Quarantine))
    }
in Table.FromRows(rows, {"Query", "Rows", "Error"})
'@ }
    $loadNames += @('diag_Cfg', 'diag_Rows')
}
if ($DumpDir) { $DumpRoot = Resolve-Abs $DumpDir; New-Item -ItemType Directory -Force -Path $DumpRoot | Out-Null }

# --- 2. Excel ---
Add-Type -Namespace W -Name U -MemberDefinition '[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);'
$xl = $null; $wb = $null; $xlPid = [uint32]0; $code = 0
$errs = New-Object System.Collections.Generic.List[string]
try {
    $xl = New-Object -ComObject Excel.Application
    $xl.Visible = $false; $xl.DisplayAlerts = $false; $xl.ScreenUpdating = $false; $xl.EnableEvents = $false
    [void][W.U]::GetWindowThreadProcessId([IntPtr]$xl.Hwnd, [ref]$xlPid)
    $wb = $xl.Workbooks.Open($WbPath)
    if ($wb.ReadOnly) { throw "읽기 전용으로 열렸다(다른 Excel이 같은 파일을 열고 있을 수 있음): $WbPath" }

    # 이전 주입물 제거: 출력 시트 -> 연결 -> 쿼리
    foreach ($ws in @($wb.Worksheets | ForEach-Object { $_ })) {
        if ($ws.Name -like 'stg_*' -or $ws.Name -eq 'Quarantine' -or $ws.Name -like 'diag_*' -or $AllocNames -contains $ws.Name) { [void]$ws.Delete() }
    }
    foreach ($c in @($wb.Connections | ForEach-Object { $_ })) { try { [void]$c.Delete() } catch {} }
    while ($wb.Queries.Count -gt 0) { $wb.Queries.Item(1).Delete() }

    foreach ($q in $queries) { [void]$wb.Queries.Add($q.Name, $q.Formula) }

    foreach ($n in $loadNames) {
        $ws = $wb.Worksheets.Add([Type]::Missing, $wb.Worksheets.Item($wb.Worksheets.Count))
        $ws.Name = $n
        $conn = 'OLEDB;Provider=Microsoft.Mashup.OleDb.1;Data Source=$Workbook$;Location=' + $n + ';Extended Properties=""'
        try {
            $lo = $ws.ListObjects.Add(0, $conn, $true, 1, $ws.Range('A1'))
            $qt = $lo.QueryTable
            $qt.CommandType = 2; $qt.CommandText = "SELECT * FROM [$n]"; $qt.BackgroundQuery = $false
            $qt.Refresh($false)
        }
        catch { $errs.Add("$n :: $($_.Exception.Message)") }
    }
    $xl.CalculateUntilAsyncQueriesDone()

    foreach ($n in $loadNames) {
        $ws = $wb.Worksheets.Item($n)
        $ur = $ws.UsedRange
        $nr = $ur.Rows.Count; $nc = $ur.Columns.Count
        $rows = 0
        $lines = New-Object System.Collections.Generic.List[string]
        for ($r = 1; $r -le $nr; $r++) {
            $cells = New-Object System.Collections.Generic.List[string]; $any = $false
            for ($c = 1; $c -le $nc; $c++) {
                $cell = $ur.Cells.Item($r, $c); $v = $cell.Value2; $s = ''
                if ($null -ne $v) {
                    $any = $true
                    if ($v -is [int]) { $s = '#ERR' }   # 오류 셀
                    elseif ($v -is [double] -and ([string]$cell.NumberFormat) -match 'y') {
                        # Excel은 1900-02-29 버그 때문에 일련번호 61 미만은 .NET OADate보다 하루 뒤다
                        $d0 = if ($v -lt 61) { $v + 1 } else { $v }
                        $s = [datetime]::FromOADate($d0).ToString('yyyy-MM-dd', $inv) }
                    elseif ($v -is [double]) { $s = $v.ToString('R', $inv) }
                    else { $s = [string]$v }
                }
                if ($s -match '[",\r\n]') { $s = '"' + ($s -replace '"', '""') + '"' }
                $cells.Add($s)
            }
            if ($r -eq 1 -or $any) { $lines.Add(($cells -join ',')); if ($r -gt 1) { $rows++ } }
        }
        Write-Output ("{0} rows={1}" -f $n, $rows)
        if ($DumpDir) { [IO.File]::WriteAllText((Join-Path $DumpRoot "$n.csv"), (($lines -join "`n") + "`n"), (New-Object Text.UTF8Encoding($false))) }
    }
    if ($errs.Count -gt 0) { $code = 1; foreach ($e in $errs) { Write-Output "REFRESH-ERROR $e" } }
    if ($DumpDir) { [IO.File]::WriteAllText((Join-Path $DumpRoot '_errors.txt'), (($errs -join "`n") + "`n"), (New-Object Text.UTF8Encoding($false))) }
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
