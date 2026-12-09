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
ALT(상태 이름 그대로): data\csv\alt(ColumnMap/ValueMap 대체 스키마)를 검증기에 넣어 S0 검증기 출력과 같은지, 골든 S0 기대값과 같은지 본다(Excel 안 씀).
이식성(#13):
 -Schema Alt  : 골든 10상태를 대체 스키마(열 이름·상태 코드가 다름)로 바꿔(gen_data.py alt --state) <OutDir>\.alt\wb\ 사본 통합문서에 load_csv -Alt(모든 셀 텍스트, 머리글=원천 열 이름)로 적재 ->
                 check_workbook -Alt -> 새로 고침(쿼리 M 코드는 그대로, ColumnMap/ValueMap만 다름) -> 검증기, 골든 기대값 대사. 상태 이름은 ALT-S0 ... ALT-S8. -States S3,S5처럼 일부만 고를 수 있다. -Schema Both = 표준 + 대체.
 -Seeds 1..10 : data\csv\random\seed<N>를 패치 없이 적재 -> 새로 고침 -> 검증기 대사(골든 기대값 없음). 상태 이름은 seed1 ... . 쉼표 목록(1,3,5)도 된다.
 -DataDirs <폴더,...> : 임의의 표준 스키마 CSV 폴더를 같은 방식으로 돌린다(큰 데이터 성능 측정용. 상태 이름은 dir-<폴더 이름>).
 -Schema/-States를 안 쓰고 -Seeds/-DataDirs만 쓰면 그것들만 돈다. 쿼리(pq\)는 건드리지 않는다.
출력: OutDir\summary.csv (State, Table, Check, Result, Detail), 콘솔 요약 표. 종료 코드: 전부 통과 0, 하나라도 실패 1.
-DashExport : (#14) 새로 고침 뒤 Dashboard 시트의 dash_* 값을 OutDir\<상태>\dash\로 내보내고(오류 셀·TODAY·숫자 상수 점검 포함) dash_compare.py로 화면 <-> 같은 실행의 결과 표 CSV(+골든) 대사한다(표준 스키마 입력만). 통합문서에 Dashboard 시트가 있어야 한다(inject -> build_dashboard 순서). 병렬 작업자에게도 전달된다.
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
    [string]$Python = 'python',
    [ValidateSet('Std', 'Alt', 'Both')][string]$Schema = 'Std',
    [string[]]$Seeds,
    [string[]]$DataDirs,
    [switch]$DashExport
)
$ErrorActionPreference = 'Stop'
function Resolve-Abs([string]$p) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($p) }
$utf8 = New-Object Text.UTF8Encoding($false)
$Wb = Resolve-Abs $Workbook; $Out = Resolve-Abs $OutDir; $Csv = Resolve-Abs $CsvRoot; $Here = $PSScriptRoot
$Sj = Resolve-Abs $StatesJson; $Gj = Resolve-Abs $Golden; $Spec = Resolve-Abs $SpecScript
$Tables = 'Allocation', 'LineStatus', 'EventStatus', 'ResidualSupply', 'OptionCompare', 'Breakeven', 'Kpi', 'DQ_Issues'
$Short = @{ Allocation = 'Alloc'; LineStatus = 'Line'; EventStatus = 'Event'; ResidualSupply = 'Resid'; OptionCompare = 'OptCmp'; Breakeven = 'BrkEv'; Kpi = 'Kpi'; DQ_Issues = 'DQ' }
$AllStates = 'S0', 'S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7a', 'S7b', 'S8', 'ALT'
$Ten = @($AllStates | Where-Object { $_ -ne 'ALT' })
$statesGiven = $PSBoundParameters.ContainsKey('States')
$States = @($States | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
$DirMap = @{}   # 상태 이름 dir-<폴더 이름> -> 절대 경로
foreach ($d in @($DataDirs | ForEach-Object { $_ -split ',' } | Where-Object { $_ })) { $DirMap['dir-' + (Split-Path -Leaf (Resolve-Abs $d))] = Resolve-Abs $d }
$seedNums = @(foreach ($x in @($Seeds | ForEach-Object { $_ -split ',' } | Where-Object { $_ })) {
    if ($x -match '^(\d+)\.\.(\d+)$') { [int]$Matches[1]..[int]$Matches[2] } elseif ($x -match '^\d+$') { [int]$x } else { [Console]::Error.WriteLine("-Seeds 형식 오류: $x (예: 1..10 또는 1,3,5)"); exit 2 } })
# 사례 목록: 이름이 이미 ALT-S3 / seed2 / dir-big 이면 그대로(병렬 작업자가 이 형태로 받는다)
$extra = @(@($seedNums | ForEach-Object { "seed$_" }) + @($DirMap.Keys | Sort-Object))
$explicit = $statesGiven -or $PSBoundParameters.ContainsKey('Schema')
$base10 = if ($statesGiven) { @($States | Where-Object { $_ -notlike 'ALT-*' -and $_ -notlike 'seed*' -and $_ -notlike 'dir-*' -and $_ -ne 'ALT' }) } else { $Ten }
$Cases = @()
if ($explicit -or -not $extra) {
    if ($Schema -in 'Std', 'Both') { $Cases += @($States | Where-Object { $_ -notlike 'ALT-*' -and $_ -notlike 'seed*' -and $_ -notlike 'dir-*' }) }
    if ($Schema -in 'Alt', 'Both') { $Cases += @($base10 | ForEach-Object { "ALT-$_" }) }
    $Cases += @($States | Where-Object { $_ -like 'ALT-*' -or $_ -like 'seed*' -or $_ -like 'dir-*' })
}
$Cases = @(($Cases + $extra) | Select-Object -Unique)
foreach ($s in $Cases) {
    $ok = ($AllStates -contains $s) -or ($s -match '^ALT-(.+)$' -and $Ten -contains $Matches[1]) -or ($s -match '^seed\d+$') -or ($s -like 'dir-*' -and $DirMap.ContainsKey($s))
    if (-not $ok) { [Console]::Error.WriteLine("알 수 없는 상태: $s (가능: $($AllStates -join ', '), ALT-<상태>, seed<N>, dir-<폴더>)"); exit 2 }
}
foreach ($s in $Cases) { if ($s -match '^seed(\d+)$' -and -not (Test-Path -LiteralPath (Join-Path $Csv "random\seed$($Matches[1])"))) { [Console]::Error.WriteLine("seed 폴더 없음: $s"); exit 2 } }
if ($Cases.Count -eq 0) { [Console]::Error.WriteLine("선택한 사례가 0개다(-Schema/-States/-Seeds/-DataDirs 조합 확인). 아무것도 돌리지 않았다."); exit 2 }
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
# 이전 실행의 ALT 사본·작업 사본이 남아 있으면 이전 M 코드로 통과할 수 있다. 시작 때 지운다
foreach ($d in '.alt', '.par') { $x = Join-Path $Out $d; if (Test-Path -LiteralPath $x) { Remove-Item -LiteralPath $x -Recurse -Force } }
$sumPath = Join-Path $Out 'summary.csv'
if (Test-Path -LiteralPath $sumPath) { Remove-Item -LiteralPath $sumPath -Force }

function Invoke-Py([string[]]$a) {
    $ErrorActionPreference = 'Continue'   # 파이썬이 stderr에 쓰는 것을 예외로 만들지 않는다(종료 코드로 판정)
    $o = & $Python -I @a 2>&1 | Out-String
    return [pscustomobject]@{ Code = $LASTEXITCODE; Out = $o.Trim() }
}
# 파워셸 하위 스크립트(적재·대조·상태 적용)를 시간 제한과 함께 실행. 제한을 넘기면 프로세스 트리를 끊고 Code=-1.
# shortcut: 시간 초과 때 Excel(COM, 자식 아님)은 남을 수 있다, 끝에 남은 Excel을 직접 확인한다.
function Invoke-Ps([string[]]$a) {
    $of = [IO.Path]::GetTempFileName(); $ef = [IO.Path]::GetTempFileName()
    $q = @('-NoProfile', '-File') + @($a | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } })
    $p = Start-Process -FilePath 'powershell' -ArgumentList $q -PassThru -WindowStyle Hidden -RedirectStandardOutput $of -RedirectStandardError $ef
    $null = $p.Handle   # 핸들을 미리 잡아 둬야 리디렉션 사용 시 ExitCode가 빈 값이 되지 않는다(PowerShell 5.1)
    if (-not $p.WaitForExit($RefreshTimeoutSec * 1000)) {
        & taskkill /T /F /PID $p.Id 2>&1 | Out-Null
        $o = "시간 초과(제한 ${RefreshTimeoutSec}초)"; $code = -1
    }
    else { $p.WaitForExit(); $code = $p.ExitCode; $o = ([IO.File]::ReadAllText($of) + [IO.File]::ReadAllText($ef)).Trim() }
    Remove-Item -LiteralPath $of, $ef -Force -ErrorAction SilentlyContinue
    return [pscustomobject]@{ Code = $code; Out = $o }
}
# reg_compare 호출. 종료 코드 2 이상이거나 compare.csv가 없으면 대사가 안 된 것이므로 FAIL 행을 남긴다(1은 불일치 있음: 행으로 들어온다)
function Invoke-Compare([string]$st, [string[]]$a, [string]$part) {
    $r = Invoke-Py $a
    if ($r.Code -ge 2 -or -not (Test-Path -LiteralPath $part)) { Add-Row $st '-' 'compare' 'FAIL' "reg_compare 실패(종료 코드 $($r.Code), compare.csv $(if (Test-Path -LiteralPath $part) { '있음' } else { '없음' })): $($r.Out)"; return }
    Merge-Compare $part
}
function Merge-Compare([string]$part) {
    if (Test-Path -LiteralPath $part) { foreach ($r in (Import-Csv -LiteralPath $part -Encoding UTF8)) { Add-Row $r.State $r.Table $r.Check $r.Result $r.Detail } }
}

# 새로 고침 + 내보내기(자식 프로세스, 시간 제한). 성공하면 $true
function Invoke-Refresh([string]$st, [string]$wbp, [string]$sd, [string]$qd) {
    $pidFile = Join-Path $sd 'excel.pid'; $logFile = Join-Path $sd 'refresh.log'
    $argv = @('-NoProfile', '-File', ('"{0}"' -f (Join-Path $Here 'refresh_export.ps1')), '-Workbook', ('"{0}"' -f $wbp), '-OutDir', ('"{0}"' -f $qd),
        '-MaxRetry', $MaxRetry, '-PidFile', ('"{0}"' -f $pidFile), '-LogFile', ('"{0}"' -f $logFile))
    if ($DashExport) { $argv += @('-DashDir', ('"{0}"' -f (Join-Path $sd 'dash')), '-SaveCopyAs', ('"{0}"' -f (Join-Path $sd 'refreshed.xlsx'))) }  # 새로 고친 사본(화면 재계산 확인용)
    $p = Start-Process -FilePath 'powershell' -ArgumentList $argv -PassThru -WindowStyle Hidden
    $t0 = Get-Date
    if (-not $p.WaitForExit($RefreshTimeoutSec * 1000)) {
        try { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue } catch {}
        if (Test-Path -LiteralPath $pidFile) { $pt = ([string](Get-Content -LiteralPath $pidFile -Raw)).Trim(); if ($pt -match '^\d+$') { Stop-Process -Id ([int]$pt) -Force -ErrorAction SilentlyContinue } }
        Add-Row $st '-' 'refresh' 'FAIL' "새로 고침 시간 초과(제한 ${RefreshTimeoutSec}초). Excel 프로세스를 정리했다"
        return $false
    }
    $secs = [int]((Get-Date) - $t0).TotalSeconds
    $logText = if (Test-Path -LiteralPath $logFile) { [IO.File]::ReadAllText($logFile, $utf8) } else { '' }
    $res = ($logText -split "`n" | Where-Object { $_ -like 'RESULT*' } | Select-Object -Last 1)
    if ($p.ExitCode -ne 0) {
        $why = ($logText -split "`n" | Where-Object { $_ -like 'FAIL*' } | Select-Object -First 1)
        Add-Row $st '-' 'refresh' 'FAIL' "$res ${secs}초 $why"; return $false
    }
    Add-Row $st '-' 'refresh' 'PASS' "$res ${secs}초"
    return $true
}

function Invoke-State([string]$st) {
    Clear-Own $st
    $sd = Join-Path $Out $st
    $qd = Join-Path $sd 'query'; $spd = Join-Path $sd 'spec'
    New-Item -ItemType Directory -Force -Path $sd | Out-Null
    $isAlt = $st -match '^ALT-(.+)$'; $goldenState = $null
    if ($isAlt) { $goldenState = $Matches[1]; $inDir = Join-Path $sd 'input' }
    elseif ($st -match '^seed(\d+)$') { $inDir = Join-Path $Csv "random\seed$($Matches[1])" }
    elseif ($st -like 'dir-*') { $inDir = $DirMap[$st] }
    else { $inDir = Join-Path $Csv "golden\$st" }
    $isGolden = $Ten -contains $st
    # 대체 스키마 입력: ALT-<상태>, 또는 ColumnMap.csv에 행이 있는 -DataDirs 폴더(음성 시험용). 이쪽은 load_csv -Alt 로 적재한다
    $altIn = $isAlt -or ($st -like 'dir-*' -and (Test-Path -LiteralPath (Join-Path $inDir 'ColumnMap.csv')) -and @(Get-Content -LiteralPath (Join-Path $inDir 'ColumnMap.csv')).Count -gt 1)

    if ($st -eq 'ALT') {   # 검증기만: 대체 스키마 입력 -> S0 검증기 출력과 같아야 한다
        $r = Invoke-Py @($Spec, (Join-Path $Csv 'alt'), $spd)
        if ($r.Code -ne 0) { Add-Row $st '-' 'spec' 'FAIL' "검증기 오류(종료 코드 $($r.Code)): $($r.Out)"; return }
        Add-Row $st '-' 'spec' 'PASS' 'data\csv\alt -> 검증기 종료 코드 0'
        $ref = Join-Path $sd 'ref-S0'
        $r = Invoke-Py @($Spec, (Join-Path $Csv 'golden\S0'), $ref)
        if ($r.Code -ne 0) { Add-Row $st '-' 'spec-ref' 'FAIL' "S0 검증기 오류(종료 코드 $($r.Code)): $($r.Out)"; return }
        $part = Join-Path $sd 'compare.csv'
        Invoke-Compare $st @((Join-Path $Here 'reg_compare.py'), '--state', $st, '--query', $spd, '--spec', $ref, '--golden', $Gj, '--golden-state', 'S0', '--label', 'alt-vs-S0-spec', '--left-name', 'ALT', '--right-name', 'S0', '--out', $part) $part
        return
    }

    $wbp = $Wb
    if ($isAlt) {   # 골든 상태를 열 이름·코드만 바꾼 대체 스키마 CSV로 만든다
        $r = Invoke-Py @((Join-Path $Here 'gen_data.py'), 'alt', '--state', $goldenState, '--out', $inDir)
        if ($r.Code -ne 0) { Add-Row $st '-' 'apply_state' 'FAIL' "대체 스키마 CSV 생성 실패: $($r.Out)"; return }
    }
    if ($altIn) {   # ALT 전용 사본 통합문서(표준 통합문서는 머리글이 그대로)
        if (-not $QueryCsvRoot) {
            $wbp = Join-Path $Out '.alt\wb\SCM_Workbench.xlsx'
            if (-not (Test-Path -LiteralPath $wbp)) { New-Item -ItemType Directory -Force -Path (Split-Path -Parent $wbp) | Out-Null; Copy-Item -LiteralPath $Wb -Destination $wbp }
        }
    }

    # 2. 입력 적용 + 3. 입력 대조 (Excel 쓰는 경우만)
    if (-not $QueryCsvRoot) {
        if ($isGolden) {
            $ap = Invoke-Ps @((Join-Path $Here 'apply_state.ps1'), '-Workbook', $Wb, '-State', $st, '-StatesJson', $Sj, '-BaselineCsvDir', (Join-Path $Csv 'golden\S0'))
            if ($ap.Code -ne 0) { Add-Row $st '-' 'apply_state' 'FAIL' "상태 패치 적용 실패(종료 코드 $($ap.Code)): $($ap.Out)"; return }
            Add-Row $st '-' 'apply_state' 'PASS' 'S0 복원 후 states.json 패치 적용'
        }
        else {   # 대체 스키마·seed·큰 데이터: 패치 없이 CSV 그대로 적재
            $lf = @((Join-Path $Here 'load_csv.ps1'), '-Workbook', $wbp, '-CsvDir', $inDir)
            if ($altIn) { $lf += '-Alt' }
            $lo = Invoke-Ps $lf
            if ($lo.Code -ne 0) { Add-Row $st '-' 'apply_state' 'FAIL' "CSV 적재 실패(종료 코드 $($lo.Code)): $($lo.Out)"; return }
            Add-Row $st '-' 'apply_state' 'PASS' $(if ($altIn) { '대체 스키마 CSV 적재(load_csv -Alt, 모든 셀 텍스트, 머리글=원천 열 이름)' } else { 'CSV 적재(load_csv, 패치 없음)' })
        }
        $ck = @((Join-Path $Here 'check_workbook.ps1'), '-Workbook', $wbp, '-CsvDir', $inDir)
        if ($altIn) { $ck += '-Alt' }
        $chk = Invoke-Ps $ck
        if ($chk.Code -ne 0) { Add-Row $st '-' 'input' 'FAIL' "입력 표가 CSV와 다름(종료 코드 $($chk.Code)): $($chk.Out)"; return }
        Add-Row $st '-' 'input' 'PASS' "입력 표 = $(if ($isGolden) { 'data\csv\golden\<상태>' } else { $inDir }) CSV"
        if (-not (Invoke-Refresh $st $wbp $sd $qd)) { return }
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

    # 6. 대사(골든 상태와 ALT-<상태>만 골든 기대값 있음. seed·큰 데이터는 쿼리 <-> 검증기만)
    $part = Join-Path $sd 'compare.csv'
    $cmp = @((Join-Path $Here 'reg_compare.py'), '--state', $st, '--query', $qd, '--spec', $spd, '--out', $part)
    if ($isGolden -or $isAlt) { $cmp += @('--golden', $Gj) }
    if ($isAlt) { $cmp += @('--golden-state', $goldenState) }
    Invoke-Compare $st $cmp $part
    # 7. 불변식 3종(계약서 8장 말미)을 쿼리 출력에 직접 검사
    $iv = Invoke-Py @((Join-Path $Here 'check_invariants.py'), $qd)
    Add-Row $st '-' 'invariants' $(if ($iv.Code -eq 0) { 'PASS' } else { 'FAIL' }) (($iv.Out -split "`n" | Select-Object -Last 3) -join ' / ')
    # 8. (#14) 대시보드 화면 값 <-> 같은 실행의 결과 표 CSV(+골든)
    if ($DashExport -and -not $isAlt) {
        $dpart = Join-Path $sd 'dash_compare.csv'
        $dc = @((Join-Path $Here 'dash_compare.py'), '--state', $st, '--dash', (Join-Path $sd 'dash'), '--query', $qd, '--input', $inDir, '--out', $dpart)
        if ($isGolden) { $dc += @('--golden', $Gj) }
        if (Test-Path -LiteralPath $dpart) { Remove-Item -LiteralPath $dpart -Force }
        $r = Invoke-Py $dc
        if ($r.Code -ge 2 -or -not (Test-Path -LiteralPath $dpart)) { Add-Row $st 'Dashboard' 'dash' 'FAIL' "dash_compare 실패(종료 코드 $($r.Code)): $($r.Out)" }
        else { Merge-Compare $dpart; Add-Row $st 'Dashboard' 'dash' $(if ($r.Code -eq 0) { 'PASS' } else { 'FAIL' }) ($r.Out -split "`n" | Select-Object -First 1) }
    }
}

if ($Parallel -gt 1 -and -not $QueryCsvRoot) {
    $xs = @($Cases | Where-Object { $_ -ne 'ALT' }); $n = [Math]::Min($Parallel, [Math]::Max(1, $xs.Count)); $procs = @(); $groups = @()
    for ($k = 0; $k -lt $n; $k++) {
        $grp = @(); for ($i = $k; $i -lt $xs.Count; $i += $n) { $grp += $xs[$i] }
        $wd = Join-Path $Out ".par\$k"
        if (Test-Path -LiteralPath $wd) { Remove-Item -LiteralPath $wd -Recurse -Force }
        New-Item -ItemType Directory -Force -Path (Join-Path $wd 'wb') | Out-Null
        Copy-Item -LiteralPath $Wb -Destination (Join-Path $wd 'wb\SCM_Workbench.xlsx')
        $argv = @('-NoProfile', '-File', ('"{0}"' -f $PSCommandPath), '-States', ($grp -join ','), '-Workbook', ('"{0}"' -f (Join-Path $wd 'wb\SCM_Workbench.xlsx')), '-OutDir', ('"{0}"' -f (Join-Path $wd 'out')),
            '-CsvRoot', ('"{0}"' -f $Csv), '-StatesJson', ('"{0}"' -f $Sj), '-Golden', ('"{0}"' -f $Gj), '-SpecScript', ('"{0}"' -f $Spec), '-RefreshTimeoutSec', $RefreshTimeoutSec, '-MaxRetry', $MaxRetry, '-Python', $Python)
        if ($DashExport) { $argv += '-DashExport' }
        $mine = @($grp | Where-Object { $DirMap.ContainsKey($_) } | ForEach-Object { $DirMap[$_] }); if ($mine.Count) { $argv += @('-DataDirs', ('"{0}"' -f ($mine -join ','))) }   # 작업자에게는 자기 몫의 폴더만
        $procs += Start-Process -FilePath 'powershell' -ArgumentList $argv -PassThru -WindowStyle Hidden; $groups += ,$grp
    }
    # 작업자 한 명 몫 = 사례 수 x 사례당 제한 x 3(적재·새로 고침·대조 여유). 넘기면 끊고, 결과 행이 없는 사례는 아래에서 FAIL
    for ($k = 0; $k -lt $n; $k++) {
        $ms = [int][Math]::Min(2000000000, [double]([Math]::Max(1, $groups[$k].Count)) * $RefreshTimeoutSec * 3 * 1000)
        if (-not $procs[$k].WaitForExit($ms)) { & taskkill /T /F /PID $procs[$k].Id 2>&1 | Out-Null; Add-Row "worker$k" '-' 'runner' 'FAIL' "병렬 작업자 $k 시간 초과($([int]($ms / 1000))초). Excel이 남았을 수 있다" }
    }
    for ($k = 0; $k -lt $n; $k++) {
        $wo = Join-Path $Out ".par\$k\out"
        if (Test-Path -LiteralPath (Join-Path $wo 'summary.csv')) {
            foreach ($r in (Import-Csv -LiteralPath (Join-Path $wo 'summary.csv') -Encoding UTF8)) { Add-Row $r.State $r.Table $r.Check $r.Result $r.Detail }
            foreach ($d in (Get-ChildItem -LiteralPath $wo -Directory | Where-Object { $_.Name -notlike '.*' })) { Clear-Own $d.Name; Move-Item -LiteralPath $d.FullName -Destination (Join-Path $Out $d.Name) }
        }
        else { Add-Row "worker$k" '-' 'runner' 'FAIL' "병렬 작업자 $k 의 summary.csv 없음(종료 코드 $($procs[$k].ExitCode))" }
    }
    if ($Cases -contains 'ALT') { try { Invoke-State 'ALT' } catch { Add-Row 'ALT' '-' 'runner' 'FAIL' "실행기 예외: $($_.Exception.Message)" } }
    # 요약에 행이 없는 사례는 조용히 빠지면 안 된다. 작업자가 비정상 종료했는데 FAIL 행이 없어도 FAIL
    for ($k = 0; $k -lt $n; $k++) {
        $have = @($rows | ForEach-Object State)
        foreach ($c in $groups[$k]) { if ($c -notin $have) { Add-Row $c '-' 'runner' 'FAIL' "병렬 작업자 $k 가 이 사례의 결과 행을 내지 않았다(종료 코드 $($procs[$k].ExitCode))" } }
        $mineFail = @($rows | Where-Object { $_.Result -eq 'FAIL' -and ($_.State -in $groups[$k] -or $_.State -eq "worker$k") }).Count
        if ($procs[$k].HasExited -and $procs[$k].ExitCode -ne 0 -and $mineFail -eq 0) { Add-Row "worker$k" '-' 'runner' 'FAIL' "병렬 작업자 $k 종료 코드 $($procs[$k].ExitCode)인데 FAIL 행이 없다" }
    }
    $Cases = @(@($Cases) + @($rows | ForEach-Object State | Where-Object { $_ -like 'worker*' }) | Select-Object -Unique)
}
else {
foreach ($st in $Cases) {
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
$sum = @(foreach ($st in $Cases) {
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
Write-Host (($names | ForEach-Object { $_.PadRight(8) }) -join ' ')
foreach ($row in $sum) { Write-Host (($names | ForEach-Object { ([string]$row.$_).PadRight(8) }) -join ' ') }
$failRows = @($rows | Where-Object Result -eq 'FAIL')
$nPass = @($sum | Where-Object Result -eq 'PASS').Count
Write-Host ("상태 통과 {0}/{1}  실패 행 {2}  요약 파일: {3}" -f $nPass, $sum.Count, $failRows.Count, $sumPath)
foreach ($r in ($failRows | Select-Object -First 30)) { Write-Host ("  FAIL {0} {1} {2}: {3}" -f $r.State, $r.Table, $r.Check, $r.Detail) }
if ($failRows.Count -gt 30) { Write-Host "  ... 외 $($failRows.Count - 30)건 (summary.csv 참고)" }
exit $(if ($failRows.Count) { 1 } else { 0 })
