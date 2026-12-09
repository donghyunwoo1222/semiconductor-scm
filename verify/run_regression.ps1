<#
회귀 실행기 (이슈 #12, 계약서 10장). 명령 1개로 골든 상태 10개와 대체 스키마(ALT)를 돌려 합격/불합격을 한눈에 낸다.

  powershell -NoProfile -File "verify/run_regression.ps1" -Workbook "work/reg/SCM_Workbench.xlsx" -OutDir "out/regression"
  powershell -NoProfile -File "verify/run_regression.ps1" -States S0,S3 -Workbook "work/reg/SCM_Workbench.xlsx" -OutDir "out/regression"

상태마다 순서:
 1. OutDir\<상태> 를 비운다(이전 결과를 이번 결과로 오인하지 않게).
 2. apply_state.ps1: S0로 되돌린 뒤 states.json 패치를 입력 표에 적용(작업 사본에 저장).
 3. check_workbook.ps1: 패치된 입력 표가 data\csv\golden\<상태>\*.csv와 같은지 읽기 전용으로 대조(검증기가 읽는 입력 = 쿼리가 읽는 입력).
 4. refresh_export.ps1: RefreshAll + CalculateUntilAsyncQueriesDone(백그라운드 끔), 0x80040E4E는 재시도, 결과 표 8개를 OutDir\<상태>\query\*.csv로 내보낸다. 시간 제한(RefreshTimeoutSec) 초과면 실패로 기록하고 Excel을 정리한다.
 5. python -I verify\spec_calc.py <입력 폴더> OutDir\<상태>\spec : 검증기. 종료 코드 0이 아니면 그 상태는 "검증기 오류".
 6. python -I verify\reg_compare.py : 쿼리 CSV <-> 검증기 CSV, 쿼리 CSV <-> golden.json 대사(정규화 없이 문자열 그대로, 숫자 열만 반올림 허용).
ALT: data\csv\alt(ColumnMap/ValueMap 대체 스키마)를 검증기에 넣어 S0 검증기 출력과 같은지, 골든 S0 기대값과 같은지 본다(Excel 안 씀. 대체 스키마를 통합문서로 돌리는 것은 #13).
출력: OutDir\summary.csv (State, Table, Check, Result, Detail), 콘솔 요약 표. 종료 코드: 전부 통과 0, 하나라도 실패 1.
-Parallel N : (1~4, 기본 1) 작업 사본 통합문서를 N개(<OutDir>\.par\<k>\wb\) 따로 만들어 상태를 나눠 동시에 돌리고 상태 폴더·요약을 한곳으로 합친다. 같은 xlsx를 두 프로세스가 저장하지 않는다. ALT는 부모가 돌린다.
-QueryCsvRoot <폴더> : Excel 대신 이미 내보낸 <폴더>\<상태>\query\*.csv를 쓴다(검증기 쪽 변이 시험용. 이 옵션을 쓰면 Refresh 행이 "재사용"으로 표시된다).
-SpecScript <경로> : 다른 검증기 스크립트를 쓴다(변이 시험용). 기본 verify\spec_calc.py.
Excel은 숨김이고 키 입력은 쓰지 않는다. 작업 사본(-Workbook)에만 쓰고, 끝나면 우리가 띄운 Excel만 정리한다.
#>
param(
    [string]$Workbook = 'work\reg\SCM_Workbench.xlsx',
    [string]$OutDir = 'out\regression',
    [string[]]$States = @('S0', 'S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7a', 'S7b', 'S8', 'ALT'),
    [string]$CsvRoot = (Join-Path $PSScriptRoot '..\data\csv'),
    [string]$StatesJson = (Join-Path $PSScriptRoot 'states.json'),
    [string]$Golden = (Join-Path $PSScriptRoot 'golden.json'),
    [string]$SpecScript = (Join-Path $PSScriptRoot 'spec_calc.py'),
    [string]$QueryCsvRoot,
    [int]$RefreshTimeoutSec = 900,
    [int]$MaxRetry = 3,
    [ValidateRange(1, 4)][int]$Parallel = 1,
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
function Resolve-Abs([string]$p) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($p) }
$utf8 = New-Object Text.UTF8Encoding($false)
$Wb = Resolve-Abs $Workbook; $Out = Resolve-Abs $OutDir; $Csv = Resolve-Abs $CsvRoot; $Here = $PSScriptRoot
$Sj = Resolve-Abs $StatesJson; $Gj = Resolve-Abs $Golden; $Spec = Resolve-Abs $SpecScript
$Tables = 'Allocation', 'LineStatus', 'EventStatus', 'ResidualSupply', 'OptionCompare', 'Breakeven', 'Kpi', 'DQ_Issues'
$Short = @{ Allocation = 'Alloc'; LineStatus = 'Line'; EventStatus = 'Event'; ResidualSupply = 'Resid'; OptionCompare = 'OptCmp'; Breakeven = 'BrkEv'; Kpi = 'Kpi'; DQ_Issues = 'DQ' }
$AllStates = 'S0', 'S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7a', 'S7b', 'S8', 'ALT'
$States = @($States | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
foreach ($s in $States) { if ($AllStates -notcontains $s) { [Console]::Error.WriteLine("알 수 없는 상태: $s (가능: $($AllStates -join ', '))"); exit 2 } }
if (-not (Test-Path -LiteralPath $Spec)) { [Console]::Error.WriteLine("검증기 없음: $Spec"); exit 2 }
if (-not $QueryCsvRoot -and -not (Test-Path -LiteralPath $Wb)) { [Console]::Error.WriteLine("통합문서 없음: $Wb"); exit 2 }

$rows = New-Object System.Collections.Generic.List[object]   # State, Table, Check, Result, Detail
function Add-Row($s, $t, $c, $r, $d) { $script:rows.Add([pscustomobject]@{ State = $s; Table = $t; Check = $c; Result = $r; Detail = ([string]$d -replace '[\r\n]+', ' ') }) }

# OutDir 비우기: 이 실행기가 만드는 것(상태 폴더, summary.csv)만 지운다
function Clear-Own([string]$state) {
    $d = Join-Path $Out $state
    if (Test-Path -LiteralPath $d) { Remove-Item -LiteralPath $d -Recurse -Force }
}
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$sumPath = Join-Path $Out 'summary.csv'
if (Test-Path -LiteralPath $sumPath) { Remove-Item -LiteralPath $sumPath -Force }

function Invoke-Py([string[]]$a) {
    $ErrorActionPreference = 'Continue'   # 파이썬이 stderr에 쓰는 것을 예외로 만들지 않는다(종료 코드로 판정)
    $o = & $Python -I @a 2>&1 | Out-String
    return [pscustomobject]@{ Code = $LASTEXITCODE; Out = $o.Trim() }
}
function Merge-Compare([string]$part) {
    if (Test-Path -LiteralPath $part) { foreach ($r in (Import-Csv -LiteralPath $part -Encoding UTF8)) { Add-Row $r.State $r.Table $r.Check $r.Result $r.Detail } }
}

function Invoke-State([string]$st) {
    Clear-Own $st
    $sd = Join-Path $Out $st
    $qd = Join-Path $sd 'query'; $spd = Join-Path $sd 'spec'
    New-Item -ItemType Directory -Force -Path $sd | Out-Null
    $inDir = Join-Path $Csv "golden\$st"

    if ($st -eq 'ALT') {   # 검증기만: 대체 스키마 입력 -> S0 검증기 출력과 같아야 한다
        $r = Invoke-Py @($Spec, (Join-Path $Csv 'alt'), $spd)
        if ($r.Code -ne 0) { Add-Row $st '-' 'spec' 'FAIL' "검증기 오류(종료 코드 $($r.Code)): $($r.Out)"; return }
        Add-Row $st '-' 'spec' 'PASS' 'data\csv\alt -> 검증기 종료 코드 0'
        $ref = Join-Path $sd 'ref-S0'
        $r = Invoke-Py @($Spec, (Join-Path $Csv 'golden\S0'), $ref)
        if ($r.Code -ne 0) { Add-Row $st '-' 'spec-ref' 'FAIL' "S0 검증기 오류(종료 코드 $($r.Code)): $($r.Out)"; return }
        $part = Join-Path $sd 'compare.csv'
        $r = Invoke-Py @((Join-Path $Here 'reg_compare.py'), '--state', $st, '--query', $spd, '--spec', $ref, '--golden', $Gj, '--golden-state', 'S0', '--label', 'alt-vs-S0-spec', '--left-name', 'ALT', '--right-name', 'S0', '--out', $part)
        Merge-Compare $part
        return
    }

    # 2. 입력 적용 + 3. 입력 대조 (Excel 쓰는 경우만)
    if (-not $QueryCsvRoot) {
        & powershell -NoProfile -File (Join-Path $Here 'apply_state.ps1') -Workbook $Wb -State $st -StatesJson $Sj -BaselineCsvDir (Join-Path $Csv 'golden\S0') 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) { Add-Row $st '-' 'apply_state' 'FAIL' "상태 패치 적용 실패(종료 코드 $LASTEXITCODE)"; return }
        Add-Row $st '-' 'apply_state' 'PASS' 'S0 복원 후 states.json 패치 적용'
        $chk = & powershell -NoProfile -File (Join-Path $Here 'check_workbook.ps1') -Workbook $Wb -CsvDir $inDir 2>&1 | Out-String
        if ($LASTEXITCODE -ne 0) { Add-Row $st '-' 'input' 'FAIL' "패치된 입력 표가 CSV와 다름: $($chk.Trim())"; return }
        Add-Row $st '-' 'input' 'PASS' '입력 표 = data\csv\golden\<상태> CSV'

        # 4. 새로 고침 + 내보내기(자식 프로세스, 시간 제한)
        $pidFile = Join-Path $sd 'excel.pid'; $logFile = Join-Path $sd 'refresh.log'
        $argv = @('-NoProfile', '-File', ('"{0}"' -f (Join-Path $Here 'refresh_export.ps1')), '-Workbook', ('"{0}"' -f $Wb), '-OutDir', ('"{0}"' -f $qd),
            '-MaxRetry', $MaxRetry, '-PidFile', ('"{0}"' -f $pidFile), '-LogFile', ('"{0}"' -f $logFile))
        $p = Start-Process -FilePath 'powershell' -ArgumentList $argv -PassThru -WindowStyle Hidden
        $t0 = Get-Date
        if (-not $p.WaitForExit($RefreshTimeoutSec * 1000)) {
            try { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue } catch {}
            if (Test-Path -LiteralPath $pidFile) { $xp = [int](Get-Content -LiteralPath $pidFile -Raw); Stop-Process -Id $xp -Force -ErrorAction SilentlyContinue }
            Add-Row $st '-' 'refresh' 'FAIL' "새로 고침 시간 초과(제한 ${RefreshTimeoutSec}초). Excel 프로세스를 정리했다"
            return
        }
        $secs = [int]((Get-Date) - $t0).TotalSeconds
        $logText = if (Test-Path -LiteralPath $logFile) { [IO.File]::ReadAllText($logFile, $utf8) } else { '' }
        $res = ($logText -split "`n" | Where-Object { $_ -like 'RESULT*' } | Select-Object -Last 1)
        if ($p.ExitCode -ne 0) {
            $why = ($logText -split "`n" | Where-Object { $_ -like 'FAIL*' } | Select-Object -First 1)
            Add-Row $st '-' 'refresh' 'FAIL' "$res ${secs}초 $why"; return
        }
        Add-Row $st '-' 'refresh' 'PASS' "$res ${secs}초"
    }
    else {
        $src = Join-Path (Resolve-Abs $QueryCsvRoot) "$st\query"
        if (-not (Test-Path -LiteralPath $src)) { Add-Row $st '-' 'refresh' 'FAIL' "재사용할 쿼리 CSV 없음: $src"; return }
        New-Item -ItemType Directory -Force -Path $qd | Out-Null
        Copy-Item -Path (Join-Path $src '*.csv') -Destination $qd
        Add-Row $st '-' 'refresh' 'PASS' "재사용(-QueryCsvRoot): $src"
    }

    # 5. 검증기
    $r = Invoke-Py @($Spec, $inDir, $spd)
    if ($r.Code -ne 0) { Add-Row $st '-' 'spec' 'FAIL' "검증기 오류(종료 코드 $($r.Code)): $($r.Out)"; return }
    Add-Row $st '-' 'spec' 'PASS' '검증기 종료 코드 0'

    # 6. 대사
    $part = Join-Path $sd 'compare.csv'
    [void](Invoke-Py @((Join-Path $Here 'reg_compare.py'), '--state', $st, '--query', $qd, '--spec', $spd, '--golden', $Gj, '--out', $part))
    Merge-Compare $part
}

if ($Parallel -gt 1 -and -not $QueryCsvRoot) {
    $xs = @($States | Where-Object { $_ -ne 'ALT' }); $n = [Math]::Min($Parallel, [Math]::Max(1, $xs.Count)); $procs = @()
    for ($k = 0; $k -lt $n; $k++) {
        $grp = @(); for ($i = $k; $i -lt $xs.Count; $i += $n) { $grp += $xs[$i] }
        $wd = Join-Path $Out ".par\$k"
        if (Test-Path -LiteralPath $wd) { Remove-Item -LiteralPath $wd -Recurse -Force }
        New-Item -ItemType Directory -Force -Path (Join-Path $wd 'wb') | Out-Null
        Copy-Item -LiteralPath $Wb -Destination (Join-Path $wd 'wb\SCM_Workbench.xlsx')
        $argv = @('-NoProfile', '-File', ('"{0}"' -f $PSCommandPath), '-States', ($grp -join ','), '-Workbook', ('"{0}"' -f (Join-Path $wd 'wb\SCM_Workbench.xlsx')), '-OutDir', ('"{0}"' -f (Join-Path $wd 'out')),
            '-CsvRoot', ('"{0}"' -f $Csv), '-StatesJson', ('"{0}"' -f $Sj), '-Golden', ('"{0}"' -f $Gj), '-SpecScript', ('"{0}"' -f $Spec), '-RefreshTimeoutSec', $RefreshTimeoutSec, '-MaxRetry', $MaxRetry, '-Python', $Python)
        $procs += Start-Process -FilePath 'powershell' -ArgumentList $argv -PassThru -WindowStyle Hidden
    }
    foreach ($p in $procs) { $p.WaitForExit() }
    for ($k = 0; $k -lt $n; $k++) {
        $wo = Join-Path $Out ".par\$k\out"
        if (Test-Path -LiteralPath (Join-Path $wo 'summary.csv')) {
            foreach ($r in (Import-Csv -LiteralPath (Join-Path $wo 'summary.csv') -Encoding UTF8)) { Add-Row $r.State $r.Table $r.Check $r.Result $r.Detail }
            foreach ($d in (Get-ChildItem -LiteralPath $wo -Directory)) { Clear-Own $d.Name; Move-Item -LiteralPath $d.FullName -Destination (Join-Path $Out $d.Name) }
        }
        else { Add-Row "worker$k" '-' 'runner' 'FAIL' "병렬 작업자 $k 의 summary.csv 없음(종료 코드 $($procs[$k].ExitCode))" }
    }
    if ($States -contains 'ALT') { try { Invoke-State 'ALT' } catch { Add-Row 'ALT' '-' 'runner' 'FAIL' "실행기 예외: $($_.Exception.Message)" } }
    $States = @($States | Where-Object { $rows | Where-Object State -eq $_ } | Select-Object -Unique)
    $States = @($AllStates | Where-Object { $_ -in @($rows | ForEach-Object State) -and ($_ -in $xs -or $_ -eq 'ALT') })
}
else {
foreach ($st in $States) {
    $t0 = Get-Date
    try { Invoke-State $st }
    catch { Add-Row $st '-' 'runner' 'FAIL' "실행기 예외: $($_.Exception.Message)" }
    $bad = @($rows | Where-Object { $_.State -eq $st -and $_.Result -eq 'FAIL' }).Count
    Write-Host ("{0,-4} {1} ({2}초)" -f $st, $(if ($bad) { "FAIL x$bad" } else { 'PASS' }), [int]((Get-Date) - $t0).TotalSeconds)
}
}

# summary.csv
$lines = @('State,Table,Check,Result,Detail')
foreach ($r in $rows) { $lines += (($r.State, $r.Table, $r.Check, $r.Result, $r.Detail | ForEach-Object { '"' + ($_ -replace '"', '""') + '"' }) -join ',') }
[IO.File]::WriteAllText($sumPath, (($lines -join "`n") + "`n"), $utf8)

# 콘솔 요약: 상태 x (단계, 결과 표 8개). 표 칸은 검증기 대사와 골든 대사가 모두 통과면 P, 하나라도 실패면 F, 대사 없음 -
function Cell($st, $chk) { $x = @($rows | Where-Object { $_.State -eq $st -and $_.Check -eq $chk }); if ($x.Count -eq 0) { '-' } elseif (@($x | Where-Object Result -eq 'FAIL').Count) { 'FAIL' } else { 'PASS' } }
$sum = @(foreach ($st in $States) {
    $o = [ordered]@{ State = $st; Apply = (Cell $st 'apply_state'); Input = (Cell $st 'input'); Refresh = (Cell $st 'refresh'); Spec = (Cell $st 'spec') }
    foreach ($t in $Tables) {
        $x = @($rows | Where-Object { $_.State -eq $st -and $_.Table -eq $t -and $_.Result -ne 'N/A' })
        $o[$Short[$t]] = if ($x.Count -eq 0) { '-' } elseif (@($x | Where-Object Result -eq 'FAIL').Count) { 'F' } else { 'P' }
    }
    $stBad = @($rows | Where-Object { $_.State -eq $st -and $_.Result -eq 'FAIL' }).Count
    $o['Result'] = if ($stBad) { 'FAIL' } else { 'PASS' }
    [pscustomobject]$o
})
Write-Host ''
# Format-Table은 콘솔 폭에서 잘리므로 직접 맞춘다
$names = @($sum[0].PSObject.Properties.Name)
Write-Host (($names | ForEach-Object { $_.PadRight(7) }) -join ' ')
foreach ($row in $sum) { Write-Host (($names | ForEach-Object { ([string]$row.$_).PadRight(7) }) -join ' ') }
$failRows = @($rows | Where-Object Result -eq 'FAIL')
$nPass = @($sum | Where-Object Result -eq 'PASS').Count
Write-Host ("상태 통과 {0}/{1}  실패 행 {2}  요약 파일: {3}" -f $nPass, $sum.Count, $failRows.Count, $sumPath)
foreach ($r in ($failRows | Select-Object -First 30)) { Write-Host ("  FAIL {0} {1} {2}: {3}" -f $r.State, $r.Table, $r.Check, $r.Detail) }
if ($failRows.Count -gt 30) { Write-Host "  ... 외 $($failRows.Count - 30)건 (summary.csv 참고)" }
exit $(if ($failRows.Count) { 1 } else { 0 })
