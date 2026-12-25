<#
  hermes-health-probe.ps1 — Hermes CN 桌面版【只读】健康探针

  用法:  pwsh -NoProfile -File .\hermes-health-probe.ps1

  保证:  全部为只读查询 —— 不删文件、不重启进程、不改配置、不建连接。
         可直接在用户在场时跑，用于「Hermes 健康体检」或「评估他人的审计报告」。

  对应 skill: hermes-install-topology-audit 第 9 原则
#>
$ErrorActionPreference = 'Continue'
$H = Join-Path $env:LOCALAPPDATA 'hermes'
$R = Join-Path $env:APPDATA 'cn.org.hermesagent.desktop\runtime'

function Line($t) { "`n===== $t =====" }

Line '1. 路径归属（Junction 判定：只查入口，目标端 LinkType 为空）'
foreach ($p in @((Join-Path $env:USERPROFILE '.hermes'), (Join-Path $R 'hermes-home'), $H)) {
  $i = Get-Item $p -Force -ErrorAction SilentlyContinue
  if ($i) { "{0}  LinkType={1}  Target={2}" -f $p, $i.LinkType, ($i.Target -join ',') }
  else    { "{0}  不存在" -f $p }
}

Line '2. 版本权威记录 current.json'
$cur = Join-Path $R 'current.json'
if (Test-Path $cur) {
  $j = Get-Content $cur -Raw -Encoding UTF8 | ConvertFrom-Json
  "runtimeVersion = $($j.runtimeVersion)   kernel = $($j.kernelVersion)"
  "sourceRepo     = $($j.sourceRepo)"
  "installedAt    = $($j.installedAt)    previous = $($j.previousRuntimeVersion)"
  $EXE = $j.executablePath
} else { 'current.json 不存在'; $EXE = $null }

Line '3. 真身进程 + 端口（判「网关在不在」看端口，不看进程名）'
Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'hermes|node\.exe|python' } |
  Select-Object ProcessId, ParentProcessId, Name, ExecutablePath |
  Format-Table -AutoSize -Wrap | Out-String -Width 400

$own = Join-Path $R 'desktop-owner.json'
if (Test-Path $own) {
  $o = Get-Content $own -Raw -Encoding UTF8 | ConvertFrom-Json
  '--- desktop-owner.json（应用自写的权威记录）---'
  "desktopPid=$($o.desktopPid)  dashboardPid=$($o.dashboardPid)  runtimeVersion=$($o.runtimeVersion)"
  "apiBaseUrl=$($o.apiBaseUrl)  claimedPorts=$($o.claimedPorts -join ',')"
  "startedAtMs=$($o.startedAtMs)  （用于「配置快照时间」判据）"
  $port = ([uri]$o.apiBaseUrl).Port
  $c = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
  if ($c) { "→ 端口 $port 监听中 PID=$($c[0].OwningProcess)  ⇒ 网关在跑" } else { "→ 端口 $port 无监听  ⇒ 网关未跑" }
}

Line '4. pid / lock 文件存活核查（指向已退出进程是常态，非故障）'
foreach ($f in @('gateway.pid','gateway.lock','gateway_state.json')) {
  $p = Join-Path $H $f
  if (-not (Test-Path $p)) { "$f  不存在"; continue }
  $raw = Get-Content $p -Raw -Encoding UTF8 -ErrorAction SilentlyContinue
  $id  = ([regex]::Match($raw, '"pid"\s*:\s*(\d+)')).Groups[1].Value
  if ($id) {
    $pr = Get-Process -Id ([int]$id) -ErrorAction SilentlyContinue
    "{0}  pid={1}  {2}  mtime={3}" -f $f, $id, $(if ($pr) { '存活' } else { '已退出' }), (Get-Item $p).LastWriteTime
  } else { "$f  无 pid 字段" }
}
$gl = Join-Path $env:USERPROFILE '.local\state\hermes\gateway-locks'
if (Test-Path $gl) {
  '--- gateway-locks ---'
  Get-ChildItem $gl -Force | ForEach-Object {
    $raw = Get-Content $_.FullName -Raw -Encoding UTF8 -ErrorAction SilentlyContinue
    $id  = ([regex]::Match($raw, '"pid"\s*:\s*(\d+)')).Groups[1].Value
    $pr  = if ($id) { Get-Process -Id ([int]$id) -ErrorAction SilentlyContinue } else { $null }
    "{0}  pid={1}  {2}  mtime={3}" -f $_.Name, $id, $(if ($pr) { '存活' } else { '已退出' }), $_.LastWriteTime
  }
}

Line '5. 日志时效性对照 ★ 最关键 —— 判断任何日志报错是否「当前」'
Get-ChildItem (Join-Path $H 'logs') -File -Force -ErrorAction SilentlyContinue |
  Sort-Object LastWriteTime -Descending |
  Select-Object Name, @{n='MB';e={[math]::Round($_.Length/1MB,2)}}, LastWriteTime |
  Format-Table -AutoSize | Out-String
'--- 根目录 gateway-stderr.log（最常见的「僵尸报错」来源）---'
$gs = Join-Path $H 'gateway-stderr.log'
if (Test-Path $gs) { Get-Item $gs | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize | Out-String }
'判读: lastWriteTime 早于最近一次配置修改 → 其中报错按「历史」处理，勿当现状。'

Line '6. 密钥分布（打码；已读过的密钥会被 redact_secrets 回写成占位符，只数非占位符的）'
foreach ($f in @((Join-Path $H 'config.yaml'), (Join-Path $H '.env'), (Join-Path $H '-01.env'))) {
  if (-not (Test-Path $f)) { continue }
  '--- {0} ---' -f (Split-Path $f -Leaf)
  Get-Content $f -Encoding UTF8 | Where-Object { $_ -match '(?i)^[A-Z_]*(KEY|TOKEN|SECRET|PASSWORD)\s*=' -and $_ -notmatch 'redacted' } | ForEach-Object {
    if ($_ -match '^([^=]+)=(.*)$') {
      $k = $matches[1]; $v = $matches[2].Trim()
      if ($v.Length -gt 12) { "$k=" + $v.Substring(0,6) + '***' + $v.Substring($v.Length-4) } else { "$k=$v" }
    }
  }
}
Get-ChildItem $H -File -Force -Filter '*.env*' -ErrorAction SilentlyContinue | ForEach-Object {
  $n = (Get-Content $_.FullName -Encoding UTF8 | Where-Object { $_ -match '(?i)(KEY|TOKEN|SECRET|PASSWORD)\s*=' -and $_ -notmatch 'redacted' }).Count
  if ($n -gt 0) { '⚠ 遗留密钥文件: {0}  含密钥行={1}  mtime={2}' -f $_.Name, $n, $_.LastWriteTime }
}

Line '7. hermes doctor（权威健康源：FTS 完整性 / SQLite WAL bug / 配置版本 / 废弃键）'
if ($EXE -and (Test-Path $EXE)) { & $EXE doctor } else { '真身 exe 不可达，跳过 doctor' }

Line '探针结束（全程只读，未做任何改动）'
