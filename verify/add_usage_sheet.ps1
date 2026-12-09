<#
통합문서 첫 시트 '사용법'을 만든다 (이슈 #16, 계약서 12장 "원본 Excel: 첫 시트에 사용법").

  powershell -NoProfile -File "verify/add_usage_sheet.ps1" -Workbook "work/final/SCM_Workbench.xlsx" -VerifyFile "work/final/verify_summary.txt"

- 순서: inject_queries.ps1 -> build_dashboard.ps1 -> 이 스크립트. build_dashboard가 첫 시트 앞에 Dashboard를 넣으므로 이 스크립트를 나중에 돌려야 '사용법'이 첫 시트로 남는다.
- 멱등: 기존 '사용법' 시트만 지우고 다시 만든다. 다른 시트·이름·표는 바꾸지 않는다. 쿼리·계산식·숫자 계산 없음(글자만 쓴다).
- -VerifyFile : 검증 요약(⑤)에 넣을 줄(UTF-8, 한 줄에 한 항목). 실제 실행한 값만 파일에 적는다. 없으면 "실행 전" 안내만 쓴다.
- Excel은 숨김, 키 입력 없음. 끝나면 우리가 띄운 Excel만 정리한다. 종료 코드: 0 성공 / 1 실패.
#>
param(
    [Parameter(Mandatory)][string]$Workbook,
    [string]$VerifyFile
)
$ErrorActionPreference = 'Stop'
function Resolve-Abs([string]$p) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($p) }
$WbPath = Resolve-Abs $Workbook
if (-not (Test-Path -LiteralPath $WbPath)) { [Console]::Error.WriteLine("FAIL: 통합문서 없음: $WbPath"); exit 1 }
$verify = @('(검증 요약 파일 없음: 아직 실행한 검증 결과를 적지 않았다)')
if ($VerifyFile) { $verify = @(Get-Content -LiteralPath (Resolve-Abs $VerifyFile) -Encoding UTF8 | Where-Object { $_ -ne '' }) }

# 상태 전환 표(states.json의 패치를 사람이 읽는 말로 옮긴 것. 시트 이름은 in_<표>, 열은 1행 머리글 기준)
$states = @(
    @('S0', '기본', '패치 없음. 새로 고침만.'),
    @('S1', '이관 선택', 'in_ResponseOptions OPT-T 행(2행)의 Status(T열)를 Selected로.'),
    @('S2', 'ETA 지연', 'S1 + OPT-T의 ETA(G열)를 2026-12-12로.'),
    @('S3', '입고 완료', 'in_Settings AsOfDate(2행 Value)를 2026-12-12로, OPT-T Status=Received, ETA=2026-12-12, ReceivedDate(Q열)=2026-12-12.'),
    @('S4', '일정 조정', 'OPT-R 행(4행)의 Status를 Selected로.'),
    @('S5', '긴급 조달', 'OPT-E 행(3행)의 Status를 Selected로.'),
    @('S6', 'ETA 누락', 'S1 + OPT-T의 ETA(G열)와 ShipDate(I열)를 비운다.'),
    @('S7a', '반납 검사 대기', '패치 없음(기본 입력). Dashboard에서 EV-C 줄 확인.'),
    @('S7b', '반납 검사 통과', 'AsOfDate=2026-12-08, in_Returns RET-001(2행)의 InspectionStatus(F열)=Passed, PassedDate(G열)=2026-12-08.'),
    @('S8', '이관 초과', 'S1 + OPT-T의 Qty(F열)를 6으로.')
)

$rows = New-Object System.Collections.Generic.List[object]   # @(종류, 글자들...)
function Add-Line([string]$kind, [string[]]$cells) { $script:rows.Add(@($kind) + $cells) }
Add-Line 'title' @('반도체 장비 설치 자재 부족 대응 대시보드 - 사용법')
Add-Line 'note' @('① 소개: 설치 이벤트에 필요한 자재가 제때 모이는지 미리 보고, 부족하면 이관·긴급 조달·일정 조정을 비교하는 프로토타입입니다. 모든 숫자는 가상(시나리오) 데이터입니다. 실제 회사·고객 데이터와 무관합니다.')
Add-Line 'blank' @()
Add-Line 'head' @('② 열기와 새로 고침 순서')
Add-Line 'text' @('1. 파일을 열고 보호된 보기가 뜨면 "편집 사용"을 누릅니다.')
Add-Line 'text' @('2. 데이터 탭 → "모두 새로 고침"을 누릅니다(쿼리가 순서대로 계산됩니다). 끝날 때까지 기다리고 그동안 다른 조작을 하지 않습니다.')
Add-Line 'text' @('3. 끝나면 Dashboard 시트에서 값을 확인합니다. 새로 고침을 빼먹으면 입력을 바꿔도 화면 값은 낡은 채로 남습니다.')
Add-Line 'text' @('4. 새로 고침 시간은 이 PC에서 측정한 값만 말할 수 있습니다(아래 ⑤). 다른 PC에서의 시간은 확인하지 못했습니다.')
Add-Line 'blank' @()
Add-Line 'head' @('③ 상태 전환 표 (입력 표 시트 이름은 in_<표 이름>, 패치 원천은 verify/states.json)')
Add-Line 'thead' @('상태', '이름', '조작')
foreach ($s in $states) { Add-Line 'trow' $s }
Add-Line 'text' @('순서: 상태를 바꾸기 전에 S0 입력으로 되돌린 뒤 한 상태만 적용합니다(README의 S0 복원 방법). 입력을 바꾼 뒤 저장하고 "모두 새로 고침"을 누릅니다.')
Add-Line 'blank' @()
Add-Line 'head' @('④ 한계 (계약서 6.2, 6.3, 7장의 단순화)')
Add-Line 'text' @('- 스냅샷 이후 소비(출고), 완료·취소 이벤트가 이미 쓴 재고는 반영하지 않습니다(6.2).')
Add-Line 'text' @('- 이미 도착한(Received) 대응안은 해당 이벤트 전용이 아니라 공용 재고로 들어가 앞 순서 이벤트가 가져갈 수 있습니다(6.3).')
Add-Line 'text' @('- 늦게 오는 로트가 앞 순서 이벤트에 묶여 뒤 이벤트의 정시 사용을 막을 수 있고, 비필수 줄도 필수 줄과 같이 소진합니다(6.1, 6.3).')
Add-Line 'text' @('- 지연일은 "필요일과 설치일의 준비 간격이 일정 조정 후에도 유지된다"는 가정에 기댑니다(6.5).')
Add-Line 'text' @('- 결과 표(7장): 잔여 공급 행 범위와 대응안 비교 표기는 구현 중 확정한 값입니다. 화면은 표시 용량이 정해져 있어 넘으면 "표시 N/M건"으로 밝힙니다.')
Add-Line 'text' @('- 이 PC의 Excel(16.0 build 20625)에서만 확인했습니다. 다른 버전은 확인하지 못했습니다. 골든 기대값의 사용자 검산 서명(verified)은 아직 없습니다.')
Add-Line 'blank' @()
Add-Line 'head' @('⑤ 검증 요약 (실제로 실행한 값만)')
foreach ($v in $verify) { Add-Line 'text' @($v) }
Add-Line 'text' @('검증기(verify/spec_calc.py)는 쿼리(pq/)를 보지 않고 계약서만으로 작성했습니다(독립 계산).')
Add-Line 'blank' @()
Add-Line 'head' @('⑥ 가정값 표시')
Add-Line 'assume' @('DelayCostPerDay = 20 (만원/일): 가정값(가상). 실측이 아닙니다. in_Settings에서 바꿀 수 있고, 바꾸면 총비용만 변합니다(손익분기는 AddCost와 지연일만 씁니다).')
Add-Line 'text' @('Dashboard의 [가정]=가정 입력값, [설정]/[입력]=입력 표 값, [계산]=결과 표 값을 그대로 표시한 것, [집계]=행 세기입니다.')

Add-Type -Namespace W -Name U5 -MemberDefinition '[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);'
$xl = $null; $wb = $null; $xlPid = [uint32]0; $code = 0
try {
    $xl = New-Object -ComObject Excel.Application
    $xl.Visible = $false; $xl.DisplayAlerts = $false; $xl.ScreenUpdating = $false; $xl.EnableEvents = $false
    [void][W.U5]::GetWindowThreadProcessId([IntPtr]$xl.Hwnd, [ref]$xlPid)
    $wb = $xl.Workbooks.Open($WbPath)
    if ($wb.ReadOnly) { throw "읽기 전용으로 열렸다: $WbPath" }
    foreach ($w0 in @($wb.Worksheets | ForEach-Object { $_ })) { if ($w0.Name -eq '사용법') { $w0.Delete() } }
    $ws = $wb.Worksheets.Add($wb.Worksheets.Item(1))
    $ws.Name = '사용법'
    $ws.Cells.Font.Name = 'Malgun Gothic'; $ws.Cells.Font.Size = 11
    $ws.Columns.Item(1).ColumnWidth = 2; $ws.Columns.Item(2).ColumnWidth = 8; $ws.Columns.Item(3).ColumnWidth = 16; $ws.Columns.Item(4).ColumnWidth = 110
    $r = 1
    foreach ($row in $rows) {
        $kind = $row[0]
        switch ($kind) {
            'title' { $c = $ws.Cells.Item($r, 2); $c.Value2 = $row[1]; $c.Font.Size = 16; $c.Font.Bold = $true }
            'head' { $c = $ws.Cells.Item($r, 2); $c.Value2 = $row[1]; $c.Font.Bold = $true; $c.Font.Size = 12; $ws.Range($ws.Cells.Item($r, 2), $ws.Cells.Item($r, 4)).Interior.Color = 0xF7EBDD }
            { $_ -in 'text', 'note', 'assume' } {
                $m = $ws.Range($ws.Cells.Item($r, 2), $ws.Cells.Item($r, 4)); $m.Merge(); $m.WrapText = $true; $m.VerticalAlignment = -4160
                $ws.Cells.Item($r, 2).Value2 = $row[1]
                $ws.Rows.Item($r).RowHeight = 18 * [Math]::Max(1, [Math]::Ceiling($row[1].Length / 62))
                if ($kind -eq 'assume') { $m.Interior.Color = 0xCCE5FF }
            }
            'thead' { for ($i = 1; $i -le 3; $i++) { $c = $ws.Cells.Item($r, 1 + $i); $c.Value2 = $row[$i]; $c.Font.Bold = $true; $c.Interior.Color = 0xE6E6E6 } }
            'trow' {
                for ($i = 1; $i -le 3; $i++) { $c = $ws.Cells.Item($r, 1 + $i); $c.NumberFormat = '@'; $c.Value2 = $row[$i]; $c.WrapText = $true; $c.VerticalAlignment = -4160 }
                $ws.Rows.Item($r).RowHeight = 18 * [Math]::Max(1, [Math]::Ceiling($row[3].Length / 80))
            }
        }
        $r++
    }
    try { $ws.Activate(); $xl.ActiveWindow.DisplayGridlines = $false } catch {}
    $xl.Calculate()
    $wb.Save()
    Write-Output ("사용법 시트 만듦: {0}행, 첫 시트 = {1}" -f ($r - 1), $wb.Worksheets.Item(1).Name)
}
catch { [Console]::Error.WriteLine("FAIL: $($_.Exception.Message) @ line $($_.InvocationInfo.ScriptLineNumber)"); $code = 1 }
finally {
    if ($wb) { try { $wb.Close($false) } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($wb) }
    if ($xl) { try { $xl.Quit() } catch {}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($xl) }
    [GC]::Collect(); [GC]::WaitForPendingFinalizers()
    if ($xlPid) { Start-Sleep -Milliseconds 500; Stop-Process -Id $xlPid -Force -ErrorAction SilentlyContinue }
}
exit $code
