# ============================================================
# Hermes 安装拓扑体检 — 只读，不改动任何文件
#
# 用途：一次跑完，输出真身 / 版本池 / 体积 / 进程占用 / PATH 遮蔽
# 执行：pwsh -NoProfile -File audit-hermes-topology.ps1
#
# 注意：脚本内含反引号与特殊符号，必须落地为文件执行，
#       不要尝试在终端里单行内联（会被守卫拒绝或转义出错）。
# ============================================================
$ErrorActionPreference = 'Continue'

function Get-DirSize($p) {
    if (-not (Test-Path $p)) { return 0 }
    $m = Get-ChildItem $p -Recurse -Force -File -ErrorAction SilentlyContinue |
         Measure-Object -Property Length -Sum
    return [math]::Round($m.Sum / 1MB, 1)
}

function Line($t) { Write-Output ""; Write-Output ("=" * 60); Write-Output $t; Write-Output ("=" * 60) }

$R   = "$env:APPDATA\cn.org.hermesagent.desktop\runtime"
$HH  = "$env:LOCALAPPDATA\hermes"

# ---------- 1. 真身判定：进程树，不看版本号 ----------
Line "1. 真身判定（进程树）"
Get-CimInstance Win32_Process |
    Where-Object { $_.Name -match 'hermes' } |
    Select-Object ProcessId, ParentProcessId, Name |
    Format-Table -AutoSize
Write-Output "↑ 最上层 hermes-agent-cn-runtime-*.exe 即真身"

# ---------- 2. 版本权威记录 ----------
Line "2. 版本权威记录 (current.json)"
if (Test-Path "$R\current.json") {
    Get-Content "$R\current.json" -Encoding UTF8
} else { Write-Output "未找到 current.json" }

# ---------- 3. 版本池全量枚举（关键：不只查指针！） ----------
Line "3. 版本池全量枚举（勿只看 current.json 指向的那个）"
if (Test-Path "$R\versions") {
    Get-ChildItem "$R\versions" -Force | ForEach-Object {
        Write-Output ("{0,10} MB  {1}" -f (Get-DirSize $_.FullName), $_.Name)
    }
}

# ---------- 4. runtime 各面体积 ----------
Line "4. runtime 各面体积"
if (Test-Path $R) {
    Get-ChildItem $R -Force | ForEach-Object {
        $sz = if ($_.PSIsContainer) { Get-DirSize $_.FullName } else { [math]::Round($_.Length / 1MB, 2) }
        $lk = if ($_.LinkType) { " -> $($_.Target)" } else { "" }
        Write-Output ("{0,10} MB  {1}{2}" -f $sz, $_.Name, $lk)
    }
}

# ---------- 5. hermes-home 可回收面 ----------
Line "5. hermes-home 可回收面"
foreach ($d in @('backups', 'state-snapshots', 'logs', 'hermes-agent')) {
    $p = "$HH\$d"
    if (Test-Path $p) { Write-Output ("{0,10} MB  {1}" -f (Get-DirSize $p), $d) }
}
Get-ChildItem $HH -Filter "state-backup-*.db" -Force -ErrorAction SilentlyContinue | ForEach-Object {
    Write-Output ("{0,10} MB  {1}" -f [math]::Round($_.Length / 1MB, 2), $_.Name)
}

# ---------- 6. 进程占用（决定可删性，不可跳过） ----------
Line "6. 进程占用核查（占用中的目录绝不可删）"
$procs = Get-CimInstance Win32_Process |
    Where-Object { $_.CommandLine -match 'hermes-agent|hermes\\|novel-pipeline' }
if ($procs) {
    $procs | Select-Object ProcessId, Name,
        @{n = 'Cmd'; e = { $_.CommandLine.Substring(0, [Math]::Min(120, $_.CommandLine.Length)) } } |
        Format-List
} else { Write-Output "无进程引用" }

# ---------- 7. Junction 别名（查入口，不查目标端） ----------
Line "7. Junction 别名检查"
foreach ($p in @("$env:USERPROFILE\.hermes", "$R\hermes-home")) {
    $i = Get-Item $p -Force -ErrorAction SilentlyContinue
    if ($i) { Write-Output ("{0}`n   LinkType={1}  Target={2}" -f $p, $i.LinkType, $i.Target) }
}

# ---------- 8. PATH 遮蔽（工具行为异常的常见根因） ----------
Line "8. PATH 遮蔽检查（顺序即优先级）"
$i = 0
$env:PATH -split ';' |
    Where-Object { $_ -match 'uv|hermes|Scoop|\.cargo|\.local' } |
    ForEach-Object { $i++; Write-Output ("[{0,2}] {1}" -f $i, $_) }

Line "体检完成"
Write-Output "提示：本脚本只读。执行清理前请先按三级分类与用户确认。"
