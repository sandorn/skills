<#
.SYNOPSIS
  桌面交付件冒烟：启动 -> 等待 -> 判定「是否有窗口的存活进程」，并只取本次启动之后的崩溃事件。
.USAGE
  pwsh -NoProfile -File smoke_exe.ps1 -Exe D:\deploy\App.exe -WorkDir D:\deploy [-Wait 15] [-Keep]
.RETURNS
  ALIVE / EXITED / BADPATH；退出码 0=存活 1=启动即退 2=路径错
  别用 cmd start 代替：它只回一个提示符，进程根本没起也会看起来成功（假阴性）。
#>
param(
    [Parameter(Mandatory = 1)][string]$Exe,
    [string]$WorkDir,
    [int]$Wait = 15,
    [switch]$Keep
)
$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }
if (-not (Test-Path -LiteralPath $Exe)) { "BADPATH $Exe"; exit 2 }
if (-not $WorkDir) { $WorkDir = Split-Path -Parent $Exe }

# 时间窗起点必须取本次启动时刻；用相对窗口（最近 N 分钟）会把上一轮的旧崩溃当成本次证据。
$startAt = Get-Date
$name = [IO.Path]::GetFileNameWithoutExtension($Exe)
$p = Start-Process -FilePath $Exe -WorkingDirectory $WorkDir -PassThru
Start-Sleep -Seconds $Wait

$a = Get-Process -Id $p.Id -ErrorAction SilentlyContinue
if ($a) {
    $title = $a.MainWindowTitle
    "ALIVE  PID=$($p.Id)  内存=$([math]::Round($a.WorkingSet64 / 1MB, 1))MB  窗口标题='$title'"
    if (-not $title) { "  ! 进程在但拿不到窗口标题，可能卡在初始化 —— 不算通过" }
    if (-not $Keep) { Stop-Process -Id $p.Id -Force; Start-Sleep 2 }
    "残留同名进程=$(@(Get-Process -Name $name -ErrorAction SilentlyContinue).Count)"
    $rc = 0
}

"--- 本次启动后的 WER / .NET Runtime 事件 ---"
Get-WinEvent -FilterHashtable @{ LogName = 'Application'; StartTime = $startAt } -ErrorAction SilentlyContinue |
    Where-Object { $_.ProviderName -match 'Application Error|\.NET Runtime' -and $_.Message -match [regex]::Escape($name) } |
    Select-Object -First 4 | ForEach-Object {
        "[$($_.TimeCreated)] $($_.ProviderName)"
        (($_.Message -split "`n") | Where-Object { $_ -match 'Exception Info|Description|异常代码|出错模块' } |
            Select-Object -First 4) | ForEach-Object { "    $($_.Trim())" }
    }
exit $rc
