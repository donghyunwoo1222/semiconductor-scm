<#
변이 시험 (이슈 #12, 계약서 10장 3항). 쿼리 또는 검증기 사본에 결함을 1건씩 넣고 회귀 실행기가 불합격을 내는지 본다.

  powershell -NoProfile -File "verify/mutation_test.ps1" [-Mutants M1,M2] [-Workbook work\reg\SCM_Workbench.xlsx] [-BaselineOut out\regression]

- 결함은 work\mut\<변이>\ 아래 사본에만 넣는다. 저장소의 pq\*.pq, verify\spec_calc.py는 건드리지 않는다(시작·끝에 SHA256을 비교하고 git diff가 비어 있는지 확인한다 = 원복 보장).
- 쿼리 변이(kind=pq): pq 사본에 결함 -> 통합문서 사본(work\mut\<변이>\SCM_Workbench.xlsx)에 inject_queries.ps1로 주입(5분 이상 걸린다) -> run_regression.ps1 -States <그 변이가 잡혀야 할 상태>.
- 검증기 변이(kind=spec): spec_calc.py 사본에 결함 -> run_regression.ps1 -SpecScript 사본 -QueryCsvRoot <기준 실행 결과>. Excel을 쓰지 않는다. 기준 실행(전체 10상태)이 먼저 있어야 한다.
- 판정: 실행기가 비교 단계(query-vs-spec, query-vs-golden)에서 FAIL을 내면 CAUGHT, 전부 PASS면 MISSED(검증 체계의 구멍), 그 밖의 실패(적용·새로 고침 등)는 ERROR.
- 결과: out\mutation\results.csv, 콘솔 요약(잡은 수 / 놓친 수 / 오류 수). 종료 코드는 항상 변이 시험이 끝났으면 0(잡힘·놓침은 정보)이고 원복 확인이 깨지면 1.
#>
param(
    [string[]]$Mutants,
    [string]$Workbook = 'work\reg\SCM_Workbench.xlsx',
    [string]$BaselineOut = 'out\regression',
    [string]$WorkDir = 'work\mut',
    [string]$OutDir = 'out\mutation',
    [int]$RefreshTimeoutSec = 1200
)
$ErrorActionPreference = 'Stop'
function Resolve-Abs([string]$p) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($p) }
$utf8 = New-Object Text.UTF8Encoding($false)
$Repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Wb = Resolve-Abs $Workbook; $Base = Resolve-Abs $BaselineOut; $Work = Resolve-Abs $WorkDir; $Out = Resolve-Abs $OutDir

# 변이 목록. Find는 원본 파일에 정확히 1번 나와야 한다(아니면 ERROR: 변이가 적용되지 않았다).
$All = @(
    @{ Id = 'M1'; Kind = 'pq'; File = 'LineStatus.pq'; Find = 'a[SupplyEta] <= d[EffectiveNeedDate]'; Replace = 'a[SupplyEta] < d[EffectiveNeedDate]'; States = @('S5'); Desc = '정시 판정 ETA <= 유효 필요일 을 < 로(비교 연산자)' },
    @{ Id = 'M2'; Kind = 'pq'; File = 'AvailableNowDetail.pq'; Find = 'if r[InspectionStatus] <> "Passed" then "NOT_PASSED" else why(r[PartID], r[PassedDate])'; Replace = 'null'; States = @('S7a'); Desc = '가용 재고가 반납 검사 상태를 무시(Pending 반납도 가산)' },
    @{ Id = 'M3'; Kind = 'pq'; File = 'DQ_Found.pq'; Find = 'and o[Qty] > Record.Field(Tr, o[OptionID])'; Replace = 'and false'; States = @('S8'); Desc = 'Q04 판정 제거(DQ 행만. 배정 제외는 OptionActive 소관이라 그대로)' },
    @{ Id = 'M4'; Kind = 'pq'; File = 'EventStatus.pq'; Find = 'ReadinessCurrent = List.Min(Table.Column(req, "FillCurrent")), ReadinessOnTime = List.Min(Table.Column(req, "FillOnTime"))'; Replace = 'ReadinessCurrent = List.Average(Table.Column(req, "FillCurrent")), ReadinessOnTime = List.Average(Table.Column(req, "FillOnTime"))'; States = @('seed1', 'seed5'); Desc = '이벤트 준비율을 최솟값 대신 평균으로(골든 S0/S1/S5는 이벤트당 필수 줄이 1개라 #12에서 MISSED. #13: 필수 줄 2개 이상이고 최솟값!=평균인 무작위 seed 1·5로 다시 시험. seed는 Excel 전에 검증기 출력만 보고 골랐다)' },
    @{ Id = 'M5'; Kind = 'pq'; File = 'DemandSorted.pq'; Find = '{{"EffectiveNeedDate", Order.Ascending}, {"_pn"'; Replace = '{{"EffectiveNeedDate", Order.Descending}, {"_pn"'; States = @('S0'); Desc = '수요 정렬 첫 키(유효 필요일)를 내림차순으로(정렬 키)' },
    @{ Id = 'M6'; Kind = 'pq'; File = 'OptionBase.pq'; Find = 'margin <= Cfg[BufferDays]'; Replace = 'margin < Cfg[BufferDays]'; States = @('S5'); Desc = '여유 부족 임계 0 <= 여유일 <= BufferDays 를 < 로(임계값 경계)' },
    @{ Id = 'V1'; Kind = 'spec'; File = 'spec_calc.py'; Find = 'eta <= l["Need"]'; Replace = 'eta < l["Need"]'; States = @('S4', 'S5'); Desc = '검증기: 정시 판정 <= 를 < 로' },
    @{ Id = 'V2'; Kind = 'spec'; File = 'spec_calc.py'; Find = 'margin <= S["BufferDays"]'; Replace = 'margin < S["BufferDays"]'; States = @('S5'); Desc = '검증기: 여유 부족 임계 <= 를 < 로' },
    @{ Id = 'M7'; Kind = 'pq'; File = 'OptionCompare.pq'; Find = ' and not List.Contains(Bad, o[OptionID])'; Replace = ''; States = @('S8'); Desc = '최저 총비용 후보에서 Q04·Q08(실행 불가) 안을 빼지 않음(계약서 6.7 4항)' },
    @{ Id = 'M8'; Kind = 'pq'; File = 'LineStatus.pq'; Find = 'else if not List.IsEmpty(tracked) then "대응안 추적: " & tracked{0}'; Replace = ''; States = @('S2'); Desc = '다음 조치에서 진행 중 안 추적 분기 누락(6.7 6항 4번)' },
    @{ Id = 'V4'; Kind = 'spec'; File = 'spec_calc.py'; Find = 'rule in ("Q04", "Q08")'; Replace = 'rule in ("Q08",)'; States = @('S8'); Desc = '검증기: 최저 총비용 후보에서 Q04 안을 빼지 않음' },
    @{ Id = 'V5'; Kind = 'spec'; File = 'spec_calc.py'; Find = 'r["Reserve"] - taken)'; Replace = 'r["Reserve"])'; States = @('S1'); Desc = '검증기: 타 센터 여유 재고에서 이미 잡힌 이관을 빼지 않음' },
    @{ Id = 'V3'; Kind = 'spec'; File = 'spec_calc.py'; Find = 'lines.sort(key=lambda l: (l["Need"], '; Replace = 'lines.sort(key=lambda l: (-l["Need"].toordinal(), '; States = @('S0'); Desc = '검증기: 수요 정렬 첫 키를 내림차순으로' }
)
$Mutants = @($Mutants | ForEach-Object { $_ -split ',' } | Where-Object { $_ })   # -File로 부르면 M1,M2가 한 문자열로 온다
if ($Mutants) { $All = @($All | Where-Object { $Mutants -contains $_.Id }) }

function Snapshot { $h = @{}; foreach ($f in (Get-ChildItem -LiteralPath (Join-Path $Repo 'pq') -Filter *.pq) + (Get-Item -LiteralPath (Join-Path $Repo 'verify\spec_calc.py'))) { $h[$f.FullName] = (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash }; $h }
$before = Snapshot
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$results = New-Object System.Collections.Generic.List[object]

foreach ($m in $All) {
    $dir = Join-Path $Work $m.Id
    if (Test-Path -LiteralPath $dir) { Remove-Item -LiteralPath $dir -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $res = 'ERROR'; $detail = ''; $failStates = ''
    try {
        $srcRoot = if ($m.Kind -eq 'pq') { Join-Path $Repo 'pq' } else { Join-Path $Repo 'verify' }
        $text = [IO.File]::ReadAllText((Join-Path $srcRoot $m.File), $utf8)
        $i = $text.IndexOf($m.Find, [StringComparison]::Ordinal)
        if ($i -lt 0 -or $text.IndexOf($m.Find, $i + 1, [StringComparison]::Ordinal) -ge 0) { throw "변이 적용 실패: $($m.File)에서 대상 문자열이 정확히 1번 나오지 않는다" }
        $mut = $text.Substring(0, $i) + $m.Replace + $text.Substring($i + $m.Find.Length)
        $ro = Join-Path $Out $m.Id
        if ($m.Kind -eq 'pq') {
            $pqDir = Join-Path $dir 'pq'
            Copy-Item -LiteralPath (Join-Path $Repo 'pq') -Destination $pqDir -Recurse
            [IO.File]::WriteAllText((Join-Path $pqDir $m.File), $mut, $utf8)
            $wbCopy = Join-Path $dir 'SCM_Workbench.xlsx'
            Copy-Item -LiteralPath $Wb -Destination $wbCopy
            & powershell -NoProfile -File (Join-Path $PSScriptRoot 'inject_queries.ps1') -Workbook $wbCopy -PqDir $pqDir | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "변이 쿼리 주입 실패(inject_queries.ps1 종료 코드 $LASTEXITCODE)" }
            & powershell -NoProfile -File (Join-Path $PSScriptRoot 'run_regression.ps1') -States ($m.States -join ',') -Workbook $wbCopy -OutDir $ro -RefreshTimeoutSec $RefreshTimeoutSec | Out-Null
        }
        else {
            $specCopy = Join-Path $dir $m.File
            [IO.File]::WriteAllText($specCopy, $mut, $utf8)
            & powershell -NoProfile -File (Join-Path $PSScriptRoot 'run_regression.ps1') -States ($m.States -join ',') -SpecScript $specCopy -QueryCsvRoot $Base -OutDir $ro | Out-Null
        }
        $sum = @(Import-Csv -LiteralPath (Join-Path $ro 'summary.csv') -Encoding UTF8)
        $cmp = @($sum | Where-Object { $_.Result -eq 'FAIL' -and $_.Check -like 'query-vs-*' })
        $infra = @($sum | Where-Object { $_.Result -eq 'FAIL' -and $_.Check -notlike 'query-vs-*' })
        $failStates = (($cmp | ForEach-Object { $_.State } | Sort-Object -Unique) -join ' ')
        if ($infra.Count -gt 0) { $res = 'ERROR'; $detail = "실행기 단계 실패: $($infra[0].State) $($infra[0].Check) $($infra[0].Detail)" }
        elseif ($cmp.Count -gt 0) { $res = 'CAUGHT'; $detail = "불합격 $($cmp.Count)건 예: $($cmp[0].State) $($cmp[0].Table) $($cmp[0].Check): $($cmp[0].Detail)" }
        else { $res = 'MISSED'; $detail = '대상 상태가 모두 PASS: 이 변이는 골든 상태에서 잡히지 않는다' }
    }
    catch { $res = 'ERROR'; $detail = $_.Exception.Message }
    $results.Add([pscustomobject]@{ Id = $m.Id; Kind = $m.Kind; Result = $res; States = ($m.States -join ' '); FailStates = $failStates; Desc = $m.Desc; Detail = ($detail -replace '[\r\n]+', ' ') })
    Write-Host ("{0} {1,-6} 불합격 상태: {2}  ({3})" -f $m.Id, $res, $failStates, $m.Desc)
}

$lines = @('Id,Kind,Result,States,FailStates,Desc,Detail')
foreach ($r in $results) { $lines += (($r.Id, $r.Kind, $r.Result, $r.States, $r.FailStates, $r.Desc, $r.Detail | ForEach-Object { '"' + ($_ -replace '"', '""') + '"' }) -join ',') }
[IO.File]::WriteAllText((Join-Path $Out 'results.csv'), (($lines -join "`n") + "`n"), $utf8)

# 원복 확인: 저장소 파일이 그대로인지(해시) + git diff 비어 있음
$after = Snapshot; $same = $true
foreach ($k in $before.Keys) { if ($before[$k] -ne $after[$k]) { $same = $false } }
& git -C $Repo diff --quiet -- pq verify/spec_calc.py; $gitClean = ($LASTEXITCODE -eq 0)
Write-Host ("`n잡은 {0} / 놓친 {1} / 오류 {2}   원복 확인: 해시 {3}, git diff(pq, spec_calc.py) {4}" -f @($results | Where-Object Result -eq 'CAUGHT').Count, @($results | Where-Object Result -eq 'MISSED').Count, @($results | Where-Object Result -eq 'ERROR').Count, $(if ($same) { '같음' } else { '다름' }), $(if ($gitClean) { '비어 있음' } else { '변경 있음' }))
exit $(if ($same -and $gitClean) { 0 } else { 1 })
