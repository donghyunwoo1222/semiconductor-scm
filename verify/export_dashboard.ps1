<#
Dashboard 시트의 dash_* 값을 CSV로 내보내고 점검한다 (이슈 #14).

  powershell -NoProfile -File "verify/export_dashboard.ps1" -Workbook "work/dash/S0.xlsx" -OutDir "out/dash/S0" [-Png "out/dash/S0/dashboard.png"] [-Recalc]

내보내는 것(OutDir):
  dash_values.csv : Name,Row,Col,Text,Value2 (dash_* 이름마다 셀 하나가 한 줄. Row·Col은 이름 범위 안의 1부터 센 위치. Text = 화면에 보이는 글자, Value2 = 원래 값(날짜는 yyyy-MM-dd, 숫자는 왕복 형식))
  dash_check.txt  : error_cells(오류 셀 수), hash_cells(#### 로 보이는 셀 수), formulas(수식 칸 수), today_now(TODAY/NOW 사용 수), numeric_consts(0·1 이외 숫자 상수 수), 시트에 값이 안 보이는 이름 수
  dashboard.png   : -Png를 주면 그림 저장을 시도한다(숨김 Excel에서 빈 그림이면 PDF로 대체, 둘 다 안 되면 "사용자 캡처"로 넘긴다. 결과는 dash_check.txt의 png= 줄)
-Recalc : 열기만 하고 새로 고침 없이 전체 다시 계산(CalculateFull)한 뒤 내보낸다. 통합문서는 저장하지 않는다.
함수는 dash_lib.ps1에 있다(refresh_export.ps1이 같은 Excel 세션에서 부른다).
Excel은 숨김, 키 입력 없음.
#>
param(
    [string]$Workbook,
    [string]$OutDir,
    [string]$Png,
    [switch]$Recalc
)
. (Join-Path $PSScriptRoot 'dash_lib.ps1')

if ($Workbook) {
    $ErrorActionPreference = 'Stop'
    function Resolve-Abs([string]$p) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($p) }
    Add-Type -Namespace W -Name U5 -MemberDefinition '[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);'
    $xl = $null; $wb = $null; $xlPid = [uint32]0; $code = 0
    try {
        if (-not $OutDir) { throw '-OutDir 필요' }
        $xl = New-Object -ComObject Excel.Application
        $xl.Visible = $false; $xl.DisplayAlerts = $false; $xl.ScreenUpdating = $false; $xl.EnableEvents = $false
        [void][W.U5]::GetWindowThreadProcessId([IntPtr]$xl.Hwnd, [ref]$xlPid)
        $wb = $xl.Workbooks.Open((Resolve-Abs $Workbook))
        if ($Recalc) { $xl.CalculateFull() }
        $r = Export-Dashboard $wb (Resolve-Abs $OutDir) $(if ($Png) { Resolve-Abs $Png } else { '' })
        Write-Output ("export_dashboard: errors={0} hash={1} formulas={2} today_now={3} numeric_consts={4} missing_names={5} png={6}" -f $r.Errors, $r.Hash, $r.Formulas, $r.TodayNow, $r.Consts, $r.Missing, $r.Png)
        if ($r.Errors -or $r.Hash -or $r.TodayNow -or $r.Consts -or $r.Missing) { $code = 1 }
    }
    catch { [Console]::Error.WriteLine("FAIL: $($_.Exception.Message) @ line $($_.InvocationInfo.ScriptLineNumber)"); $code = 1 }
    finally {
        if ($wb) { try { $wb.Close($false) } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($wb) }
        if ($xl) { try { $xl.Quit() } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($xl) }
        [GC]::Collect(); [GC]::WaitForPendingFinalizers()
        if ($xlPid) { Start-Sleep -Milliseconds 500; Stop-Process -Id $xlPid -Force -ErrorAction SilentlyContinue }
    }
    exit $code
}
