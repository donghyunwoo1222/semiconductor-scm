<#
대시보드 내보내기 함수 모음 (이슈 #14). export_dashboard.ps1과 refresh_export.ps1이 불러와(dot-source) 쓴다. 매개변수 블록이 없어 불러오는 쪽 변수를 덮지 않는다.
Export-Dashboard $wb $outDir $png : dash_values.csv, dash_sel.csv, dash_check.txt를 쓴다(형식은 export_dashboard.ps1 머리말).
#>
$script:inv = [Globalization.CultureInfo]::InvariantCulture
$script:utf8n = New-Object Text.UTF8Encoding($false)

function Export-Dashboard($wb, [string]$outDir, [string]$png) {
    $ws = $wb.Worksheets.Item('Dashboard')
    New-Item -ItemType Directory -Force -Path $outDir | Out-Null
    $lines = New-Object System.Collections.Generic.List[string]; $lines.Add('Name,Row,Col,Text,Value2')
    $missing = 0
    foreach ($n in @($wb.Names | ForEach-Object { $_ } | Where-Object { $_.Name -like 'dash_*' } | Sort-Object Name)) {
        $rg = $null; try { $rg = $n.RefersToRange } catch {}
        if (-not $rg) { $missing++; continue }
        $nr = $rg.Rows.Count; $nc = $rg.Columns.Count
        for ($r = 1; $r -le $nr; $r++) { for ($c = 1; $c -le $nc; $c++) {
            $cell = $rg.Cells.Item($r, $c); $v = $cell.Value2; $s = ''
            if ($null -ne $v) {
                if ($v -is [int]) { $s = '#ERR' }
                elseif ($v -is [double] -and ([string]$cell.NumberFormat) -match 'y') { $d0 = if ($v -lt 61) { $v + 1 } else { $v }; $s = [datetime]::FromOADate($d0).ToString('yyyy-MM-dd', $script:inv) }
                elseif ($v -is [double]) { $s = $v.ToString('R', $script:inv) }
                else { $s = [string]$v }
            }
            $t = [string]$cell.Text
            $q = { param($x) '"' + ($x -replace '"', '""') + '"' }
            $lines.Add("$($n.Name),$r,$c,$(& $q $t),$(& $q $s)")
        } }
    }
    [IO.File]::WriteAllText((Join-Path $outDir 'dash_values.csv'), (($lines -join "`n") + "`n"), $script:utf8n)

    # 자재 선택별 KPI 칸(ALL, 각 자재, 없는 자재 "ZZ-NONE" -> 자료 없음). 선택 칸은 끝에 ALL로 되돌린다
    $sel = New-Object System.Collections.Generic.List[string]; $sel.Add('Sel,Name,Text')
    $parts = @('ALL')
    foreach ($c in $ws.Range('AH3:AH22').Cells) { $t = [string]$c.Value2; if ($t) { $parts += $t } }
    $parts += 'ZZ-NONE'
    $selCell = $wb.Names.Item('dash_sel').RefersToRange
    foreach ($p in $parts) {
        $selCell.Value2 = $p; $wb.Application.Calculate()
        foreach ($nm in 'dash_kpi_fill', 'dash_kpi_acc', 'dash_kpi_lines') { $sel.Add("$p,$nm,`"" + ([string]$wb.Names.Item($nm).RefersToRange.Text) + '"') }
    }
    $selCell.Value2 = 'ALL'; $wb.Application.Calculate()
    [IO.File]::WriteAllText((Join-Path $outDir 'dash_sel.csv'), (($sel -join "`n") + "`n"), $script:utf8n)

    # 점검: 오류 셀, ####, 수식 안 TODAY/NOW/숫자 상수
    $err = 0; $hash = 0; $forms = 0; $tn = 0; $consts = 0; $constList = @()
    foreach ($cell in $ws.UsedRange.Cells) {
        $v = $cell.Value2
        if ($v -is [int]) { $err++ }
        elseif (([string]$cell.Text) -like '#*') { $hash++ }
        if ($cell.HasFormula) {
            $forms++
            $f = [string]$cell.Formula
            if ($f -match '(?i)\b(TODAY|NOW)\s*\(') { $tn++ }
            $g = $f -replace '"[^"]*"', '""' -replace '\[[^\]]*\]', '[]' -replace '\$?[A-Za-z]{1,3}\$?\d+', 'REF'
            foreach ($m in [regex]::Matches($g, '(?<![A-Za-z_\.\d])\d+(\.\d+)?')) { if ($m.Value -ne '0' -and $m.Value -ne '1') { $consts++; $constList += "$($cell.Address($false,$false)):$($m.Value)" } }
        }
    }
    $pngRes = 'skipped'
    if ($png) { $pngRes = Save-DashPng $wb $ws $png }
    $chk = @("error_cells=$err", "hash_cells=$hash", "formulas=$forms", "today_now=$tn", "numeric_consts=$consts", "missing_names=$missing", "png=$pngRes")
    if ($constList.Count) { $chk += ("const_list=" + ($constList -join ' ')) }
    [IO.File]::WriteAllText((Join-Path $outDir 'dash_check.txt'), (($chk -join "`n") + "`n"), $script:utf8n)
    return [pscustomobject]@{ Errors = $err; Hash = $hash; Formulas = $forms; TodayNow = $tn; Consts = $consts; Missing = $missing; Png = $pngRes }
}

# PNG 저장(최선 노력). 반환: ok:<경로> / pdf:<경로> / fail:<이유>
function Save-DashPng($wb, $ws, [string]$png) {
    $dir = Split-Path -Parent $png; New-Item -ItemType Directory -Force -Path $dir | Out-Null
    try {
        $used = $ws.Range('B1:AA59')   # AA열: 최저 총비용(계약서 6.7)
        [void]$used.CopyPicture(1, 2)   # xlScreen, xlBitmap (화면에 보이는 모양)
        $w = $used.Width; $h = $used.Height
        $co = $ws.ChartObjects().Add(0, 0, $w, $h)
        [void]$co.Activate(); [void]$co.Chart.Paste()
        [void]$co.Chart.Export($png)
        [void]$co.Delete()
        if ((Test-Path -LiteralPath $png) -and (Get-Item -LiteralPath $png).Length -gt 30000) { return "ok:$png" }
        Remove-Item -LiteralPath $png -Force -ErrorAction SilentlyContinue
        $why = '그림이 비었다(숨김 Excel CopyPicture)'
    } catch { $why = $_.Exception.Message -replace '\s+', ' ' }
    try {
        $pdf = [IO.Path]::ChangeExtension($png, '.pdf')
        $ws.PageSetup.Orientation = 2; $ws.PageSetup.Zoom = $false; $ws.PageSetup.FitToPagesWide = 1; $ws.PageSetup.FitToPagesTall = 1
        $ws.ExportAsFixedFormat(0, $pdf)
        if ((Test-Path -LiteralPath $pdf) -and (Get-Item -LiteralPath $pdf).Length -gt 2000) { return "pdf:$pdf (PNG 실패: $why)" }
    } catch { $why = "$why / PDF: " + ($_.Exception.Message -replace '\s+', ' ') }
    return "fail:$why"
}

