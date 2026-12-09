<#
상태 패치를 통합문서 입력 표에 적용한다 (이슈 #12, 계약서 10장 1항).

  powershell -NoProfile -File "verify/apply_state.ps1" -Workbook "work/reg/SCM_Workbench.xlsx" -State S3 [-StatesJson verify/states.json] [-BaselineCsvDir data/csv/golden/S0] [-NoRestore]

1) 먼저 S0(기본 입력)로 되돌린다: load_csv.ps1로 BaselineCsvDir의 CSV를 입력 표에 다시 쓴다(이전 상태 잔재 방지).
2) states.json의 <State> 패치([표, 행 키, 열, 새 값] 목록)를 입력 표 셀에 적용하고 저장한다. 행 키는 PK 첫 열(Settings는 Key), 값 열은 Settings만 Value.
   빈 문자열은 셀을 비운다. 날짜(yyyy-MM-dd)·정수 열은 숫자로, 나머지는 텍스트로 쓴다(load_csv.ps1과 같은 형식).
종료 코드: 0 성공 / 1 실패(상태 없음, 대상 행 없음, 파일 없음, COM 오류 등).
저장하는 것은 인자로 받은 작업 사본뿐이다(최종 data\SCM_Workbench.xlsx에는 쓰지 않는다). Excel은 숨김, 키 입력 없음. 끝나면 우리가 띄운 Excel만 정리한다.
#>
param(
    [Parameter(Mandatory)][string]$Workbook,
    [Parameter(Mandatory)][string]$State,
    [string]$StatesJson,
    [string]$BaselineCsvDir,
    [switch]$NoRestore
)
$ErrorActionPreference = 'Stop'
# 기본값은 본문에서 채운다: 직접 실행(-File)하면 param 기본값의 $PSScriptRoot가 비어 바인딩 오류가 났다(#16, 원인은 확인하지 못함. 회귀 실행기는 인자를 명시해 영향이 없었다)
if (-not $StatesJson) { $StatesJson = Join-Path $PSScriptRoot 'states.json' }
if (-not $BaselineCsvDir) { $BaselineCsvDir = Join-Path $PSScriptRoot '..\data\csv\golden\S0' }
$inv = [Globalization.CultureInfo]::InvariantCulture
function Resolve-Abs([string]$p) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($p) }
function Fail([string]$m) { [Console]::Error.WriteLine("FAIL: $m"); exit 1 }

$WbPath = Resolve-Abs $Workbook
if (-not (Test-Path -LiteralPath $WbPath)) { Fail "통합문서 없음: $WbPath" }
$StatesPath = Resolve-Abs $StatesJson
if (-not (Test-Path -LiteralPath $StatesPath)) { Fail "states.json 없음: $StatesPath" }
$states = Get-Content -LiteralPath $StatesPath -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not ($states.PSObject.Properties.Name -contains $State)) { Fail "states.json에 상태 없음: $State" }
$patches = @($states.$State)

# 열 종류(load_csv.ps1 표와 같은 정보): D=날짜, I=정수. 나머지는 텍스트
$Dates = @{ Events = 'InstallDate'; Demand = 'NeedDate'; Inventory = 'SnapshotDate'; Inbound = 'ETA ReceivedDate ShipDate'; Returns = 'DueDate PassedDate'
    CycleCount = 'CountDate'; ResponseOptions = 'ETA ShipDate RevisedNeedDate RevisedInstallDate ReceivedDate' }
$Ints = @{ Events = 'Priority'; Demand = 'Qty'; Inventory = 'OnHandQty ReserveQty'; Inbound = 'OpenQty ReceivedQty TransitDays CustomsDays'; Returns = 'Qty'
    CycleCount = 'BookQty CountQty'; ResponseOptions = 'Qty TransitDays CustomsDays AddCost' }
$KeyCol = @{ Settings = 'Key' }   # 나머지 표는 헤더 첫 열이 PK 첫 열

# --- 1. S0 복원 (같은 Excel 세션이 아니라 load_csv.ps1 한 번) ---
if (-not $NoRestore) {
    $base = Resolve-Abs $BaselineCsvDir
    & powershell -NoProfile -File (Join-Path $PSScriptRoot 'load_csv.ps1') -Workbook $WbPath -CsvDir $base | Out-Null
    if ($LASTEXITCODE -ne 0) { Fail "S0 복원 실패(load_csv.ps1 종료 코드 $LASTEXITCODE)" }
}

# --- 2. 패치 ---
Add-Type -Namespace W -Name U2 -MemberDefinition '[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);'
$xl = $null; $wb = $null; $xlPid = [uint32]0; $code = 0
try {
    if ($patches.Count -gt 0) {
        $xl = New-Object -ComObject Excel.Application
        $xl.Visible = $false; $xl.DisplayAlerts = $false; $xl.ScreenUpdating = $false; $xl.EnableEvents = $false
        [void][W.U2]::GetWindowThreadProcessId([IntPtr]$xl.Hwnd, [ref]$xlPid)
        $wb = $xl.Workbooks.Open($WbPath)
        if ($wb.ReadOnly) { throw "읽기 전용으로 열렸다(다른 Excel이 같은 파일을 열고 있을 수 있음): $WbPath" }
        foreach ($p in $patches) {
            $table, $key, $col, $val = [string]$p[0], [string]$p[1], [string]$p[2], [string]$p[3]
            $lo = $wb.Worksheets.Item("in_$table").ListObjects.Item($table)
            $hdr = @($lo.HeaderRowRange.Value2 | ForEach-Object { "$_" })
            $kc = if ($KeyCol.ContainsKey($table)) { $KeyCol[$table] } else { $hdr[0] }
            $ki = [array]::IndexOf($hdr, $kc) + 1; $ci = [array]::IndexOf($hdr, $col) + 1
            if ($ki -lt 1 -or $ci -lt 1) { throw "열 없음: $table.$kc 또는 $table.$col" }
            $rowIdx = 0; $n = if ($lo.DataBodyRange) { $lo.DataBodyRange.Rows.Count } else { 0 }
            for ($r = 1; $r -le $n; $r++) { if ("$($lo.DataBodyRange.Cells.Item($r, $ki).Value2)" -eq $key) { $rowIdx = $r; break } }
            if ($rowIdx -eq 0) { throw "대상 행 없음: $table.$kc=$key" }
            $cell = $lo.DataBodyRange.Cells.Item($rowIdx, $ci)
            if ($val -eq '') { [void]$cell.ClearContents() }
            elseif (@($Dates[$table] -split ' ') -contains $col) {
                $d = [datetime]::MinValue
                if (-not [datetime]::TryParseExact($val, 'yyyy-MM-dd', $inv, 'None', [ref]$d)) { throw "날짜 형식 오류 $table.$col '$val'" }
                $cell.NumberFormat = 'yyyy-mm-dd'; $cell.Value2 = [double]$d.ToOADate()
            }
            elseif (@($Ints[$table] -split ' ') -contains $col) {
                $i = [long]0
                if (-not [long]::TryParse($val, 'AllowLeadingSign', $inv, [ref]$i)) { throw "정수 형식 오류 $table.$col '$val'" }
                $cell.NumberFormat = '0'; $cell.Value2 = [double]$i
            }
            else { $cell.NumberFormat = '@'; $cell.Value2 = $val }
        }
        $wb.Save()
    }
    Write-Output "OK $State 패치 $($patches.Count)건 적용"
}
catch { [Console]::Error.WriteLine("FAIL: $($_.Exception.Message) @ line $($_.InvocationInfo.ScriptLineNumber)"); $code = 1 }
finally {
    if ($wb) { try { $wb.Close($false) } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($wb) }
    if ($xl) { try { $xl.Quit() } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($xl) }
    [GC]::Collect(); [GC]::WaitForPendingFinalizers()
    if ($xlPid) { Start-Sleep -Milliseconds 500; Stop-Process -Id $xlPid -Force -ErrorAction SilentlyContinue }
}
exit $code
