<#
  制度 docx 表格宽度实测：只读打开、不存盘、不产生预览件。
  用法： pwsh -NoProfile -File measure_table_width.ps1 "<docx 绝对路径>" ["<可选 UTF-8 结果文件>"]
  输出：PAGE / MARGIN / TEXT-WIDTH / PAGES / 每张表列宽明细与超出右边界量。
  依赖：本机以 WPS 提供 Word COM（KWPS.Application）；ProgID 对 Excel 是 KET.Application。

  输出标签一律用 ASCII：GBK 终端下中文会乱码（数值仍准，但标签一乱就不好核对）。
  判据：列宽合计 <= TEXT-WIDTH 才合规；overflow 为正即右边线凸出版心。
  只改 tblW 无效——WPS 按 tblGrid/tcW 渲染，修正须 tblW + tblGrid + 每格 tcW 三处同步写 dxa。
#>
param(
  [Parameter(Mandatory = $true)][string]$Path,
  [string]$OutFile = ''
)
$ErrorActionPreference = 'Stop'
$PSDefaultParameterValues['*:Encoding'] = 'utf8'
$PT_PER_CM = 28.3465
$lines = New-Object System.Collections.Generic.List[string]

if (-not (Test-Path -LiteralPath $Path)) { Write-Output "ERR not found: $Path"; exit 1 }

$app = New-Object -ComObject KWPS.Application
$app.Visible = $false
$app.DisplayAlerts = 0
try {
  $doc = $app.Documents.Open($Path, $false, $true)   # 第 3 参 = ReadOnly
  $ps = $doc.PageSetup
  $avail = $ps.PageWidth - $ps.LeftMargin - $ps.RightMargin
  $lines.Add(('PAGE {0:N1} x {1:N1} pt' -f $ps.PageWidth, $ps.PageHeight))
  $lines.Add(('MARGIN L/R {0:N1}/{1:N1}  T/B {2:N1}/{3:N1} pt' -f `
      $ps.LeftMargin, $ps.RightMargin, $ps.TopMargin, $ps.BottomMargin))
  $lines.Add(('TEXT-WIDTH {0:N1} pt = {1:N2} cm' -f $avail, ($avail / $PT_PER_CM)))
  $lines.Add(('PAGES {0}' -f $doc.ComputeStatistics(2)))
  $i = 0
  foreach ($t in $doc.Tables) {
    $sum = 0.0
    $ws = @()
    for ($c = 1; $c -le $t.Columns.Count; $c++) {
      $w = $t.Columns.Item($c).Width
      $ws += ('{0:N1}' -f $w)
      $sum += $w
    }
    $over = ($sum - $avail) / $PT_PER_CM
    if ([math]::Abs($over) -lt 0.005) { $flag = 'OK' }
    elseif ($over -gt 0) { $flag = 'OVER' }
    else { $flag = 'UNDER' }
    $lines.Add(('TABLE {0}: {1} rows x {2} cols | cols(pt) [{3}] | sum {4:N1} pt = {5:N2} cm | overflow {6:N2} cm | {7}' -f `
        $i, $t.Rows.Count, $t.Columns.Count, ($ws -join ', '), $sum, ($sum / $PT_PER_CM), $over, $flag))
    $i++
  }
  $doc.Close($false)                                  # 不保存
}
finally {
  $app.Quit()
  [System.Runtime.InteropServices.Marshal]::ReleaseComObject($app) | Out-Null
}

$lines | ForEach-Object { Write-Output $_ }
if ($OutFile -ne '') {
  ($lines -join "`r`n") | Out-File -LiteralPath $OutFile -Encoding UTF8
  Write-Output ('WROTE ' + $OutFile)
}
