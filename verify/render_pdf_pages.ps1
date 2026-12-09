<#
PDF 쪽을 PNG로 렌더링한다(이슈 #17). Windows 기본 PDF 렌더러(Windows.Data.Pdf)만 쓰며 새 설치가 없다.
  powershell -NoProfile -File verify/render_pdf_pages.ps1 -Pdf out/x.pdf -OutPrefix out/captures/S0 [-Width 2400]
쪽이 1개면 <OutPrefix>.png, 여러 개면 <OutPrefix>_p<N>.png. 마지막 줄에 "pages=<N>"을 낸다.
#>
param(
    [Parameter(Mandatory)][string]$Pdf,
    [Parameter(Mandatory)][string]$OutPrefix,
    [int]$Width = 2400
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType = WindowsRuntime]
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime]
$asOp = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
$asAct = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' })[0]
function Wait-Op($op, $type) { $t = $asOp.MakeGenericMethod($type).Invoke($null, @($op)); [void]$t.Wait(-1); $t.Result }
$abs = (Resolve-Path -LiteralPath $Pdf).Path
$file = Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync($abs)) ([Windows.Storage.StorageFile])
$doc = Wait-Op ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($file)) ([Windows.Data.Pdf.PdfDocument])
$n = [int]$doc.PageCount
New-Item -ItemType Directory -Force -Path (Split-Path -Parent ([IO.Path]::GetFullPath($OutPrefix))) | Out-Null
for ($i = 0; $i -lt $n; $i++) {
    $page = $doc.GetPage($i)
    $opt = New-Object Windows.Data.Pdf.PdfPageRenderOptions
    $opt.DestinationWidth = [uint32]$Width
    $ms = New-Object Windows.Storage.Streams.InMemoryRandomAccessStream
    $t = $asAct.Invoke($null, @($page.RenderToStreamAsync($ms, $opt))); [void]$t.Wait(-1)
    $ms.Seek(0)
    $bytes = New-Object byte[] ([int]$ms.Size)
    $reader = New-Object Windows.Storage.Streams.DataReader($ms)
    [void](Wait-Op ($reader.LoadAsync([uint32]$ms.Size)) ([uint32]))
    $reader.ReadBytes($bytes)
    $out = if ($n -eq 1) { "$OutPrefix.png" } else { "{0}_p{1}.png" -f $OutPrefix, ($i + 1) }
    [IO.File]::WriteAllBytes([IO.Path]::GetFullPath($out), $bytes)
    $page.Dispose()
}
"pages=$n"
