---
name: hermes-install-topology-audit
description: Hermes 多安装形态盘点、升级目标定位、共享依赖解耦与磁盘回收 —— 当机器上并存多个 Hermes 实体（Desktop CN 运行时 / CLI 源码树 / 旧 Web UI 运行时 / Junction 别名）时，判定「我究竟跑在哪一套」「该升级哪一个」「哪些是可回收的废弃飞溅」「删除前要解耦哪些共享消费者」。适用于"升级你自己"、"Hermes 版本是多少"、"我是不是最新版"、"hermes update 说不支持"、"清理废弃文件"、"磁盘占用排查"、"这个目录还能删吗"、"为某服务建独立 venv"、"删了会不会影响别的服务"类任务。
version: 1.10.0
author: Sandhill
platforms: [windows]
metadata:
  hermes:
    tags: [hermes, upgrade, install-topology, disk-cleanup, junction, desktop, windows, venv-decoupling, shared-dependency]
    related_skills: [mcp-diagnostics, windows-file-management, windows-autostart-and-services]
---

# Hermes 多安装形态盘点与升级定位

## 触发条件

- 用户说 **「升级你自己」/「更新 Hermes」/「升级 Hermes」**
- 用户问 **「当前是什么版本」/「装了几套」/「这个目录还有用吗」**
- 用户要求 **「清理废弃文件」/「释放磁盘」/「这些旧版本能删吗」**
- 看到多处 `hermes` 路径，需要判断**哪一套真正在运行**
- 用户问 **「启动器版本对吗」/「开始菜单（快速启动）快捷方式指向对吗」/「点这个图标打不开」** —— 见「第 7 原则：启动器与快捷方式审计」
- 用户贴出 **`hermes update` 的「不支持此命令」提示**，或问 **「我是不是最新版 / 要不要升级 / 更新一下」** —— 见「第 8 原则：核实「我是不是最新版」的只读核查链」
- 用户**贴来另一份 AI 生成的 Hermes 配置审计报告**要求评估准确性，或要求**对 Hermes 做一次全面健康体检 / 配置优化建议** —— 见「第 9 原则：评估他人的 Hermes 审计报告」
- 用户说 **「再检测一下 Hermes 整体环境和配置」/「复检」**（周期性体检，非首次）—— 走第 8 + 第 9 + **第 10 原则**的只读链，并**逐条重新跑命令**，不复述上轮结论
- 用户要求 **「检测分析当前电脑 agent 环境」「skill 管理情况」「注意软链接」「自定义 skill 存在哪 / 真相源是哪」**（环境全景体检）—— 跑第 8 原则版本链 + `hermes doctor` + **第 12 原则**的 skills 软链接网络盘点；全程只读，输出分级问题清单 + 编号选项（用户习惯回数字）
- 用户说 **「装官方版」「装 Hermes Desktop 官方版」「官方版与 CN 版共存 / 共用一套配置」** —— 见 **第 13 原则**（渠道辨伪、LTSC 取包、MSIX 旁加载、AppXSVC 卡死陷阱）

## 🔴 第 0 原则：「升级你自己」≠ 跑 `pip install --upgrade hermes-agent`

**这是本类任务最大的陷阱。** `hermes --version` 会给出 `Update available: ... run 'uv pip install --upgrade hermes-agent'`，
**这条提示可能是错的**，直接照做会：

1. 从 PyPI 装回**英文原版**，覆盖 **CN 分支**（`Hermes-CN-Core`）的定制
2. 报的版本号来自**另一套已废弃的安装**，与实际运行实体无关
3. `pip` **根本无法升级**桌面端绑定的运行时（它由 `current.json` 锁定，只能整包替换）

**正确第一步永远是：先确定"我"跑在哪一套上。** 见下文「判定当前运行实体」。

### ⚠️ 同族陷阱：`hermes update` 子命令在 CN 桌面版被显式禁用

用户直接敲 `hermes update` 会得到：

```
This Hermes build is the CN portable desktop runtime, which is updated by the desktop app itself
(Settings → Check for updates). `hermes update` is not supported here.
```

**这不是报错、不是环境损坏，是分支级拦截。** 照原文转述给用户即可。原因与第 0 原则同源：
运行时是自包含整包（`_internal\` 内嵌全部 Python 依赖 + node/tui），
由 `current.json` 锁定目录，**没有可写的 pip 包可供 upgrade**。正确的升级入口只有
**桌面端 → 设置 → 检查更新**（走 `hot-update.hermesagent.org.cn` 壳更新 + `Eynzof/Hermes-CN-Core` 运行时清单）。

**别把 `logs\update.log` 里的失败当证据**：那里面 `hermes update started …` 与 `✗ ZIP update failed: HTTP Error 500`
是旧的 **PyPI 自更新路径**留下的历史记录，与桌面版整包替换机制无关。

「我到底是不是最新」的完整只读核查链见 **第 8 原则**。

### 判据：看进程树，不看版本号

版本号会骗人，**进程命令行不会**：

```powershell
Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'python|hermes|node' } |
  Select-Object ProcessId, ParentProcessId, Name,
    @{n='Cmd';e={ if ($_.CommandLine) { $_.CommandLine.Substring(0,[Math]::Min(140,$_.CommandLine.Length)) } else { '' } }} |
  Format-Table -AutoSize -Wrap
```

**关键动作：抓「最顶层那个 hermes 进程」的可执行路径** —— 那才是真身。

实测形态（本机）：

```
hermes-agent-cn-desktop.exe          ← 桌面壳（用户双击的那个）
 └─ hermes-agent-cn-runtime-win32-x64.exe   ← 真正的运行时 ★
     ├─ python.exe (novel-doubao)            ← 运行时拉起的 MCP 子进程
     └─ python.exe (novel-deepseek)
```

## 🔴 第 1 原则：CN 桌面版的版本权威记录是 `current.json`

桌面端不用 pip 管理版本，用一份 JSON 锁定当前激活运行时：

```
…\cn.org.hermesagent.desktop\runtime\current.json
```

字段与用途：

| 字段 | 含义 | 用途 |
|---|---|---|
| `runtimeVersion` | 如 `0.19.0-cn.7` | 当前版本 |
| `kernelVersion` | 如 `0.19.0` | 内核版本（与 CN 修订号分离） |
| `runtimeFlavor` / `runtimeRevision` | `cn` / `7` | 分支与修订 |
| `path` | 运行时目录 | 定位实体 |
| `executablePath` | 启动 exe | 路径漂移核查 |
| `source` | `bundled` | 随桌面端捆绑，非 pip |
| `sourceRepo` | `Eynzof/Hermes-CN-Core` | **升级渠道** |
| `sourceCommit` | git sha | 精确版本 |
| `installedAt` | 安装时间 | 判断是否陈旧 |
| `previousRuntimeVersion` | 上一版 | 回滚参照 |

同目录的 `manifest.json` **自带下载地址与校验和**，是升级的关键情报：

```json
{
  "channel": "stable",
  "runtimeVersion": "0.19.0-cn.7",
  "artifactUrl": "https://github.com/<repo>/releases/download/runtime-v0.19.0-cn.7/hermes-agent-cn-runtime-win32-x64.zip",
  "sha256": "b1846dcb...",
  "signature": "vziJWzBN..."
}
```

**升级方式 = 换 URL 里的版本号 → 下载 zip → 解压到 `runtime\versions\<新版本>\` → 更新 `current.json` 的 `path`/`executablePath`/`runtimeVersion`。**

### 桌面端运行时是自包含的，别按源码树理解

```
0.19.0-cn.7\
├── hermes-agent-cn-runtime-win32-x64.exe   55 MB   ← 打包入口
├── _internal\    ← 内嵌全部 Python 依赖（anthropic\ aiohttp\ …）
├── node\         ← 内嵌 Node
├── tui\          ← 内嵌 TUI
└── manifest.json
```

**换目录即完成升级**，不碰任何外部 venv。

## 🔴 第 2 原则：盘点必须扫「同级目录」，不能只读指针

**踩坑实录（必读）**：我读了 `current.json` 拿到 `path`，看到那个目录，就宣布「`versions\` 下只有 1 个版本」。
实测**有 4 个**：

| 版本目录 | 体积 | 状态 |
|---|---|---|
| `0.17.0-cn.1` | 126.9 MB | 废弃 |
| `0.17.0-cn.5` | 228.4 MB | 废弃 |
| `0.18.2-cn.2` | 237.6 MB | 废弃 |
| `0.19.0-cn.7` | 261.9 MB | **当前激活**（当时） |

> **2026-10-12 复测**（同一台机器，说明这个面会随时间收敛）：`versions\` 下只剩 **2 个** ——
> `0.19.0-cn.7`（273 MB，上一版，`current.json.previousRuntimeVersion` 指向它）与
> `0.21.0-cn.18`（547 MB，**当前激活**）。另有 `runtime\downloads\0.21.0-cn.18.zip`（241 MB，已解压的安装包缓存）。
> **教训不变：每次都要现场枚举，别引用本 skill 的历史数字下结论。**

**教训：指针指向的是「当前」，不是「全部」。** 盘点体积/清理时，**必须对父目录做全量枚举**：

```powershell
function Get-DirSize($p) {
  if (-not (Test-Path $p)) { return 0 }
  $m = Get-ChildItem $p -Recurse -Force -File -ErrorAction SilentlyContinue | Measure-Object -Property Length -Sum
  return [math]::Round($m.Sum/1MB,1)
}
# 对 runtime 下每一层都枚举，不要只看 current.json 指的那个
Get-ChildItem "<runtime>" -Force | ForEach-Object {
  $sz = if ($_.PSIsContainer) { Get-DirSize $_.FullName } else { [math]::Round($_.Length/1MB,2) }
  $lk = if ($_.LinkType) { " -> $($_.Target)" } else { "" }
  "{0,10} MB  {1}{2}" -f $sz, $_.Name, $lk
}
```

## 🔴 第 3 原则：Junction 别名不是独立实体

**同一条 `Get-ChildItem` 输出里出现的多个 `hermes-agent` 路径，可能是同一个目录。**

实测：`.hermes\hermes-agent` 与 `AppData\Local\hermes\hermes-agent` 看似两套，实为**同一物理目录**：

```
.hermes  →  Junction  →  C:\Users\Administrator\AppData\Local\hermes
```

**双保险验证法（属性 + 内容指纹，缺一不可）**：

```powershell
# ① 查顶层入口的 LinkType（查入口，不查目标端！目标端 LinkType 为空）
Get-Item "C:\Users\Administrator\.hermes" -Force |
  Select-Object Attributes, LinkType, Target
#   → Directory, ReparsePoint | Junction | C:\Users\...\AppData\Local\hermes

# ② 内容指纹比对：同实体则关键文件哈希一致
foreach ($f in @("AGENTS.md","pyproject.toml")) {
  $h1 = (Get-FileHash "$A\$f" -ErrorAction SilentlyContinue).Hash
  $h2 = (Get-FileHash "$B\$f" -ErrorAction SilentlyContinue).Hash
  "$f 相同=$($h1 -eq $h2)"
}
```

⚠️ **不要靠「体积相同」判定同一目录** —— 真副本体积也会相同。用**哈希 + Junction 属性**。
⚠️ **不要靠 `Get-ChildItem` 的条目数比对** —— 别名会让同一内容出现两次，容易误判为「两套」。

> Junction 判定的完整方法论见 `mcp-diagnostics` skill 的「多入口排除」章节。

## 🔴 第 3.5 原则：删除「被多个服务共享的目录」必须先解耦，不是先检查

第 3 原则解决的是「这目录是否能删」，本原则解决的是**「能删，但删之前要先做几件事」**。

**踩坑实录**：一个被判为「打包失败遗留、无用」的源码树目录（3.2 GB），
反向搜索发现它被 **3 个独立消费者**同时占用 —— 直接删会同时打断三项服务：

| # | 消费者 | 依赖形式 | 症状（若直接删） |
|---|---|---|---|
| 1 | **LiteLLM 网关** | `litellm.exe` + `prisma` 装在此 venv；`start.ps1` 硬编码其 `certifi\cacert.pem` 作 `SSL_CERT_FILE` | 网关起不来 + TLS 证书校验失败 |
| 2 | **启动文件夹的 `*_Gateway.vbs`** | 硬编码 `...\venv\Scripts\pythonw.exe -m hermes_cli.main ...` | 开机自启静默失败 |
| 3 | **运行中的 MCP 子进程** | 命令行指向该 venv 的 `python.exe` | 进程持有文件句柄，`Remove-Item` **报 Access denied** |

### 解耦四步（顺序不可颠倒）

```
① 为消费者 A 建独立环境      → 迁走（如 LiteLLM 建自己的 .venv）
② 改写消费者的硬编码引用      → 改为动态解析（如 vbs 读 current.json）
③ 停掉占用进程并切配置        → 让消费者改用新路径（含子进程！）
④ 确认零占用后再删目录
```

**每一步都要独立验证**，不要一口气做完再验：

```powershell
# ① 新环境可用性
& "<新venv>\Scripts\<exe>" --version           # 确认可执行体存在且版本正确
# ② 引用已改（且旧路径不复现，注释除外）
Get-Content "<脚本>" -Encoding UTF8 | Select-String '<旧路径片段>'
# ③ 零占用（注意：要按 ExecutablePath 查，不能只看 CommandLine）
Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -like "*<待删目录>*" }
# ④ 删除成功
```

### 🔴 最大陷阱：长驻桌面应用的配置是「启动时快照」，改配置不会热更

**这是本次最隐蔽的坑。** 改完 `config.yaml` 后，Hermes **仍用旧路径拉起 MCP 子进程**：

```
config.yaml 修改时间 : 19:45
Hermes 启动时间      : 19:05   ← 早于修改！
→ 内存中仍是旧配置，新起的子进程依然指向已删除的路径
```

**判据（一条命令定性）**：

```powershell
$cfgMtime = (Get-Item "<config.yaml>").LastWriteTime
$appStart = [DateTimeOffset]::FromUnixTimeMilliseconds(
    (Get-Content "<app>\desktop-owner.json" -Raw | ConvertFrom-Json).startedAtMs).LocalDateTime
"配置晚于启动: $($cfgMtime -gt $appStart)"     # True = 应用内存中是旧配置
```

**结论与处置**：
- 删目录**之前**必须先让应用重载配置，否则删完应用仍按旧路径拉起子进程 → 子进程秒死
- 多数长驻应用**不会热加载 MCP 配置**，`/reload-mcp` 类命令也未必生效
- **可靠做法是重启应用**；若不能重启（会中断当前会话），就在交付里**明确告知用户「需重启一次」**
- ⚠️ 不要为了「让配置生效」而反复杀子进程 —— 应用会用旧配置再拉起一次，属无效循环

### 删除被占用目录的失败信号与判读

```
Remove-Item : Access to the path '...\venv\Scripts\python.exe' is denied.
```

| 现象 | 判读 |
|---|---|
| `denied` 且残留 `venv\Scripts\python.exe` | 有进程正以该文件为可执行体 → 见上文「零占用」核查 |
| **部分删除**（目录还在但只剩小体积） | `Remove-Item` 是尽力而为，**已删的部分不会回滚** → 残留部分可二次删除 |
| 复查时进程名含关键词但 `ExecutablePath` 在别处 | **不是占用**。如 `hermes-agent-cn-desktop.exe` 名字里有 "hermes-agent"，实际跑在 `AppData\Local\Hermes Agent CN Desktop\` → **只按 `ExecutablePath` 判占用，`Name`/`CommandLine` 会误报** |

> 上述第 3 条是本次实际踩到的误报：进程名与待删目录同名，靠 `CommandLine` 匹配会得出「仍被占用」的错误结论，
> 而按 `ExecutablePath` 一比就发现毫无关系。**占用判定的唯一权威是 `ExecutablePath`。**

## 🔴 第 4 原则：清理后必须重建 CLI 入口（否则 `hermes` 命令直接废掉）

删掉 `.hermes-web-ui` 之类被 wrapper 引用的目录前，**先把 wrapper 改为动态解析**。
现代 CN 桌面端已不需要「扫描目录猜最新版」，直接读 `current.json` 即可 —— **升级后自动跟随**。

模板见 `templates/hermes-cli-wrapper/`（`hermes.cmd` + `hermes.sh`，可直接复制）。核心逻辑：

```bat
set "RR=%APPDATA%\cn.org.hermesagent.desktop\runtime"
set "CUR=%RR%\current.json"
for /f "usebackq delims=" %%L in (`powershell -NoProfile -Command ^
    "$j=Get-Content -Raw -Encoding UTF8 '%CUR%' | ConvertFrom-Json; Write-Output $j.executablePath"`) do set "EXE=%%L"
"%EXE%" %*
```

**改造后必须实测**：`cmd /c "<path>\hermes.cmd --version"`，确认输出的是**真身版本**（如 `0.19.0`）而非旧版。

### 写 `.cmd` 的两个致命语法坑（本次均踩中）

| 错误写法 | 症状 | 正确写法 |
|---|---|---|
| `@echo off` 后紧接 `setlocal enabledelayedexpansion` 同行 | `'elayedexpansion' is not recognized` —— 首字母被吞 | 分两行；或干脆不用延迟展开 |
| for 循环体内直接用 `%APPDATA%` | 循环变量展开时机错误，取到空值 | 循环**外**先算好 `set "RR=%APPDATA%\..."`，循环内只引用 `%RR%` |

**验证方式**：`cmd /c "脚本 --version"` 看真实退出结果，不要只肉眼审代码。

## 🔴 第 7 原则：启动器与快捷方式审计 —— 「名字对」不等于「指针对」

用户问「启动器版本对吗 / 开始菜单快捷方式命令对吗」时，**逐个解析目标路径并 `Test-Path`**，
绝不能凭快捷方式的名字、存在与否或图标下结论。完整启动面有六个（自启动 skill 的五个面之一 + 快捷方式面）：

| 入口 | 位置 | 判据 |
|---|---|---|
| 开始菜单快捷方式 | `%APPDATA%\Microsoft\Windows\Start Menu\Programs\*.lnk` | 解析 TargetPath + Test-Path |
| 任务栏固定 | `%APPDATA%\Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar` | 同上 |
| 快速启动目录 | `…\Quick Launch\` | 同上 |
| 桌面快捷方式 | `%USERPROFILE%\Desktop\*.lnk` | 同上 |
| CLI wrapper | `%LOCALAPPDATA%\hermes\bin`（**干净 PATH 下命中项**）+ `runtime\desktop-bin`（同源镜像）；`~\bin` 已于 2026-10-13 清空 | 是否动态读 `current.json`。⚠️ **别用「目录是否为空」判故障** —— 2026-10-13 复验该目录有 wrapper |
| 开机自启 | 启动文件夹 vbs / 注册表 Run / 计划任务 / 服务 | 见 `windows-autostart-and-services` |

### `.lnk` 是二进制，必须用 COM 解析（`cat` 读不出来）

```powershell
$sh = New-Object -ComObject WScript.Shell
Get-ChildItem "$env:APPDATA\Microsoft\Windows\Start Menu\Programs" -Filter *.lnk | ForEach-Object {
  $l = $sh.CreateShortcut($_.FullName)
  "[$($_.Name)]  Target=$($l.TargetPath)  Args=$($l.Arguments)  Exists=$(Test-Path $l.TargetPath)"   # ← Exists 是关键判据
}
```

### 本机实测结论（2026-10，可作对照样例）

| 入口 | 目标 | 判定 |
|---|---|---|
| `Start Menu\Programs\Hermes.lnk` | `…\Local\hermes\hermes-agent\apps\desktop\release\win-unpacked\Hermes.exe` | ❌ **死链**（旧版非 CN 桌面残留，目标已不存在） |
| `Start Menu\Programs\Hermes Agent CN Desktop.lnk` | `…\Local\Hermes Agent CN Desktop\hermes-agent-cn-desktop.exe` | ✅ **正确** —— 这才是 CN 桌面版真正的入口 |
| `runtime\desktop-bin\hermes.cmd` / `.bat` | 动态读 `current.json`（旧静态版已改名 `*.bak-20261008-112158` 留存） | ✅ **2026-10-08 已修好**，2026-10-13 复验仍有效 |
| `%LOCALAPPDATA%\hermes\bin`（在 PATH 上） | 动态 wrapper（`hermes.cmd` / `hermes.bat`，各 722 B） | ✅ **已不再是空目录**；`hermes` 可直接裸调 |
| `%USERPROFILE%\bin\hermes.cmd` | —（**2026-10-13 已删**，为收敛 CLI 入口一并清掉 `hermes.sh` + `_deprecated-bak-*`） | ⛔ **已移除**：`hermes` 现只解析到 `%LOCALAPPDATA%\hermes\bin` |
| 启动文件夹 `Hermes_Gateway.vbs` | 动态读 `current.json.executablePath` | ✅ 正确（升级自动跟随，是应学的正面样板） |

> **2026-10-13 复验与收敛结论**：三处 wrapper 曾**均为动态解析版且均可用**（`~\bin`、`%LOCALAPPDATA%\hermes\bin`、`runtime\desktop-bin`）
> → 随后按「单一入口」原则**收敛**：保留桌面端自装的 `%LOCALAPPDATA%\hermes\bin`（干净 PATH 下命中项），
> 删除 `~\bin` 手写拷贝（含 `.sh` 与 `_deprecated-bak-*`）与 `desktop-bin` 的死链 `.bak-20261008-112158`；`runtime\desktop-bin` 的同源镜像**保留**。
> 教育不变：**每次都要现场实测，别引用本表的历史判定下结论**。
>
> **用户常问「存在两处 hermes.cmd 正常吗」** → 正常：桌面端自装一份、用户手写一份，内容不同但功能等价（都动态读 `current.json`）。
> 是否收敛看用户偏好；**判据永远是逐个实跑**（`pwsh -NoProfile -Command '& "<path>" --version'`），不是数文件个数。

**判定纪律**：
- 快捷方式**名字不指示正确性** —— `Hermes` 与 `Hermes Agent CN Desktop` 都叫 Hermes，一死一活。**只认 `TargetPath` + `Test-Path`。**
- 「CLI 命令找不到」先查 PATH 上那个 `bin` 目录**是否为空**（入口文件缺失），别默认是 PATH 配置错。
- 修启动器一律改成**动态读 `current.json`**（第 4 原则的 wrapper 模板）；静态硬编码每次升级都会再次漂移。

## 🔴 第 5 原则：PATH 遮蔽是「工具行为异常」的常见根因

**症状**：用户问「能否让 X 用 Y 目录下的版本」，`where.exe X` 却先命中另一个旧副本。

**诊断（一条命令定生死）**：

```powershell
where.exe uv                          # 列出 PATH 中全部命中，按序
$env:PATH -split ';' | Where-Object { $_ -match '<工具名>|Scoop|hermes' } | ForEach-Object { $i++; "[$i] $_" }
```

**判据**：`where.exe` 的输出**顺序即优先级**。第一个命中的就是实际执行的。

**实测案例**：`uv` 有 4 份，PATH 顺序决定命中旧版：

```
[3] AppData\Local\hermes\bin          → uv 0.11.28  ← 旧
[4] hermes-agent\venv\Scripts         → uv 0.11.25  ← 旧
[5] .hermes\hermes-agent\venv\Scripts → uv 0.11.25  ← 同一文件（Junction 别名）
[6] C:\Scoop\shims                    → uv 0.12.17  ← 想要的，却被遮蔽
```

**正解是「删遮蔽副本」而非「改配置指向」** —— 删掉靠前的旧副本后，PATH 自然解析到目标版本，
且**该工具的包管理器升级会自动生效**，无需任何配置改动。

**删除前必查 `uvicorn.exe` 类同名陷阱**：`uv*` 通配会误伤 `uvicorn.exe`（Web 框架，与 `uv` 无关）。
**必须显式排除**，或逐个文件名精确删除。

## 标准流程

### 步骤 1：定位真身 → 版本权威记录 → 渠道

```powershell
# 1) 真身：顶层 hermes 进程的可执行路径
Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'hermes' } |
  Select-Object ProcessId, ParentProcessId, Name, ExecutablePath

# 2) 版本权威记录
Get-Content "…\cn.org.hermesagent.desktop\runtime\current.json" -Encoding UTF8

# 3) 渠道情报（下载 URL / sha256 / channel）
Get-Content "…\runtime\versions\<ver>\manifest.json" -Encoding UTF8
```

### 步骤 2：全量枚举（对每一层父目录，不只查指针）

覆盖这几个面：

| 面 | 路径 | 说明 |
|---|---|---|
| 运行时版本池 | `…\runtime\versions\` | **每个都是几百 MB**，废弃版本是回收大头 |
| 安装包缓存 | `…\runtime\downloads\*.zip` | 历史整包，已解压则可删 |
| 更新前快照 | `hermes-home\backups\pre-update-*.zip` | 每次升级自动生成，**会持续累积** |
| 兼容层 | `…\runtime\hermes-home` | Junction，勿删 |
| 旧 Web UI | `…\.hermes-web-ui\` | 可能整套已废弃但仍被 `bin\hermes.cmd` 引用 |
| 源码树 | `hermes-home\hermes-agent\` | 含 venv（大头）/.git/node_modules |
| 状态快照 | `hermes-home\state-snapshots\`、`state-backup-*.db` | 历史快照（本机 `state-snapshots\` 已空） |
| **MCP 横幅日志** | `hermes-home\logs\mcp-stderr.log` | **不受轮转控制、无上限增长**。本机 6 月至今累计 **59 MB**（61,455,085 B），内容仅是每次启动的 `===== starting MCP server 'X' =====` 横幅。**是仅次于 state.db 的大块可回收日志**。⚠️ **但它常被运行中的 MCP `node.exe` 持有 → 直接删报 `being used by another process`；改用就地截断（见下）** |
| **FTS 修复产物** | `hermes-home\state.db.malformed-backup-*`、`hermes-home\backups\state-db-pre-fts-repair-*.db`、`backups\recovered-state-*.db` | 见**第 10 原则**；每轮修复留下合计数百 MB，确认修复成功且不需回滚后可回收 |

### 步骤 3：进程存活核查（决定「能不能删」，不可跳过）

**体积大 ≠ 可删。必须先查谁在用。**

```powershell
# ① pid 文件记录的进程是否还在（遗留 pid 是常见垃圾）
$p = Get-Process -Id (Get-Content "<app>.pid" -Encoding UTF8) -ErrorAction SilentlyContinue
if ($p) { "存活: $($p.ProcessName)" } else { "已退出 → pid 文件可清" }

# ② 哪些进程引用了目标 venv / 运行时（决定能否删该目录）
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match '<目标目录片段>' } |
  Select-Object ProcessId, Name, CommandLine
```

**实测关键结论**：某个源码树的 venv **正被 MCP 子进程占用**，且它同时是 `hermes-home` 的 Junction 目标
→ 该目录**绝不可删**（删了会同时破坏 Hermes 主目录与运行中的 MCP）。

### 步骤 4：三级分类输出

**不要直接给「可删清单」，要给三级分类**，让用户决策：

| 级别 | 判据 | 例子 |
|---|---|---|
| 🟢 **可安全删除** | 非当前版本 + 无进程占用 + 已有替代 | 废弃版本目录、已解压的历史 zip、轮转旧日志、损坏文件 |
| 🟡 **需决策** | 无进程占用但**仍被配置/脚本引用** | 旧 Web UI 目录（`bin\hermes.cmd` 仍指向它） |
| 🔴 **切勿删除** | 当前激活 / 被进程占用 / 是 Junction 目标 | 当前运行时、`hermes-home` 本体、含运行中 venv 的源码树 |

⚠️ **删除前必须检查引用面**：`bin\` 下的 wrapper 脚本、启动文件夹的 vbs、计划任务 —— 都可能硬编码指向待删目录。
**否则会删掉后 `hermes` 命令直接失效。**

### 步骤 5：清理顺序（与升级的时序耦合）

**升级前不删旧版，升级后验证通过才删。** 旧版与最新 backup 是回滚依据。

```
阶段1（升级前，零风险）  清 backups 旧快照 + downloads 旧包 + 巨型日志
阶段2（升级成功后）      删废弃版本目录
阶段3（最后）            处理仍被引用的旧 Web UI（先修 wrapper 指向）
```

### 步骤 6：交付说明必须点明

- **升级会中断当前会话**，且属不可逆的环境替换
- **渠道是第三方仓库**（如 `Eynzof/Hermes-CN-Core`，非官方）→ 需用户确认是否接受
- 升级后的**回滚路径**（旧版本目录 + backup zip）
- 被删目录的**下游影响**（哪个命令会失效、哪个客户端会连不上）

## 🔴 第 6 原则：判定「当前用哪个模型/走哪条路由」必须实读生效 config.yaml，不许凭记忆或别名推断

**踩坑实录（2026-09-20）**：用户问「当前底层模型是什么」。会话元数据显示 `Model: ark-code-latest, Provider: custom`，
旧记忆库记着「Hermes provider custom:127-0-0-1-4000 指向 LiteLLM 网关」。我第一轮回复直接复述了记忆，结论错了一半 ——
**实读生效 config.yaml 后发现是火山方舟直连，根本不走 LiteLLM**。

### 判定步骤（缺一不可，按序）

```powershell
# 1) 实读生效配置（hermes-home 是 Junction，从入口路径读）
Get-Content "…\runtime\hermes-home\config.yaml" -Encoding UTF8 | Select-Object -First 10
#    关注 model.provider / model.default / model.base_url 三行

# 2) 会话元数据的 Model/Provider 只是显示名，不是路由真相
#    Provider: custom 可能是任意 custom provider 被规范化后的显示名

# 3) 若怀疑别名，到 provider 对应的上游配置查映射
#    （如 ~/.litellm/config.yaml 里查该 model_name 的 litellm_params.model / api_base）
```

### 三个易错点

| 易错点 | 真相 |
|---|---|
| 凭旧记忆回答路由 | 记忆记录的是**过去某时段**的架构状态；配置在网关/直连间切换过就必须实读。**「provider 指向哪里」永远以当前 config.yaml 为准** |
| 凭 `config - litellm.yaml` 等备份推断 | 同目录常有**多套备份**（`config - litellm.yaml` / `config - 直连.yaml` / `config-bak.yaml`），备份≠生效。**生效文件只有一个：无后缀的 config.yaml** |
| 凭别名推断底层模型 | `ark-code-latest` 这类 `latest` 别名是**自动路由**（始终指向套餐当前最新版），不是固定型号。要拿确切版本只能发真实请求看响应的 `model` 字段 |

### 处置纪律

- 发现记忆与实读配置矛盾时：**当场向用户说明矛盾 + 实读证据，并主动提议更新记忆**，不要默默二选一。
- 用户确认后，fact_store 与持久 memory 两处都要改（本会话实测两处可能只存了一份，需分别确认）。
- **记忆对账（2026-09-20 实操）**：架构变更（如 LiteLLM 停用、客户端从 4 个减到 2 个）后，清理记忆要跨两套系统做：
  1. `fact_store` 里**纯重复**于持久 memory 常驻区的条目（如 Windows 编码铁律、Hermes home Junction）→ 删，单一信源放 memory；
  2. **过时**条目（如旧的 wrapper 硬编码路径、四客户端 MCP 同步）→ 先用 `Test-Path`/`Get-Command`/读文件**核实确实失效**再删，不盲信任何一边；
  3. 更正条目要**写入确认日期与「用户确认为准」标注**并提升 trust_score，同时保留已废弃架构的简史（避免下次又凭旧印象推断）。
- ⚠️ 本机 LiteLLM (:4000) 已**彻底停用**、仅 `~/.litellm/` 备份保留（2026-09-20 用户确认）；在用客户端只剩 Hermes 与 VSCode Claude 插件，均直连火山方舟。任何引用「LiteLLM 网关/四客户端」的旧配置、启动项、文档都属历史遗留，判断现状一律以生效 config.yaml 实读为准。

## 🔴 第 8 原则：核实「我是不是最新版」是一条只读核查链，四条证据源缺一不可

**关键认知：CN 桌面版有两条独立的版本线，必须分别比对。**

| 线 | 版本号形态 | 权威记录 | 上游清单 |
|---|---|---|---|
| **桌面壳**（Electron 主程序） | `0.9.0` | `runtime\update-config.json`、`runtime\software-update.json` 的 `state.currentVersion` | `https://desktop.hermesagent.org.cn/latest.json`（**免鉴权，HTTP 200**） |
| **运行时**（真正的 agent） | `0.21.0-cn.18` | `runtime\current.json` 的 `runtimeVersion` | GitHub `Eynzof/Hermes-CN-Core` 的 release tag，或该 release 的 `stable-win32-x64.json` asset |

只比一条线（常见错误：只看 `current.json`）会得出「已是最新」的错误结论。

### 只读核查命令（本机实测全部有效，零副作用）

```bash
R="C:/Users/Administrator/AppData/Roaming/cn.org.hermesagent.desktop/runtime"
cat "$R/current.json"            # ① 运行时权威版本 + sourceRepo + previousRuntimeVersion
cat "$R/software-update.json"    # ② 壳更新状态机：state.phase / currentVersion / checkedAt / targets[]
cat "$R/update-config.json"      # ③ 更新渠道与端点
cat "$R/desktop-owner.json"      # ④ runtimeVersion / desktopPid / dashboardPid / startedAtMs
# ⑤ 上游：运行时最新 tag（按更新时间倒序）
curl -s "https://api.github.com/repos/Eynzof/Hermes-CN-Core/releases?per_page=5" | grep -E '"tag_name"|"published_at"'
# ⑥ 上游：壳最新稳定版（免鉴权）
curl -s "https://desktop.hermesagent.org.cn/latest.json"
# ⑦ 本地真身自报版本（最硬的一条，直接跑 current.json 里的 exe）
"$R/versions/<ver>/hermes-agent-cn-runtime-win32-x64.exe" --version
```

### 各证据源读什么

| 证据源 | 关键字段 | 判读 |
|---|---|---|
| `current.json` | `runtimeVersion` / `kernelVersion` / `source` / `sourceRepo` / `installedAt` / `previousRuntimeVersion` | 运行时真身版本；`previousRuntimeVersion` 即回滚目标 |
| `software-update.json` | `state.phase`（`idle` = 无进行中更新）/ `state.currentVersion`（**壳**版本）/ `state.checkedAt`（epoch ms）/ `state.targets[]`（空数组 = 无待更新目标） | 桌面端最后一次自检的结论，是「已最新」的**直接证据**，比推理可靠 |
| `update-config.json` | `channel` / `shellUpdaterEndpoint` / `releaseManifestUrl` / `runtimeBaseUrl` / `verifySha256` / `verifySignature` | 升级渠道 + 校验策略（`verifySha256/Signature: true` = 整包会校验，可向用户保证） |
| `desktop-owner.json` | `runtimeVersion` / `desktopPid` / `dashboardPid` / `apiBaseUrl` / `startedAtMs` | **比 `tasklist` 过滤更可靠的「桌面端在跑、跑的是哪一版」权威记录**；`startedAtMs` 同时是第 3.5 原则的「配置快照时间」判据。注意 `update-activity\activity.json` 里还有 `pid`，但那是当前会话进程，不是桌面壳 |
| GitHub releases | `tag_name`（`runtime-v<ver>`）/ `published_at` | 运行时上游最新；同时间内可能只有 `ubuntu/darwin/win32` 三种资产 |
| `latest.json` | `version` / `semver` / `assets.windows.url` + `sha256` | 壳上游最新**稳定版**；同日可能出现 `v0.9.1-prototype.nightly.*`，**不算稳定渠道**，别拿它当「有新版」 |

### 三个判读要点（都踩过）

1. **`hermes update` 的「不支持」不是故障**，是分支级拦截（见第 0 原则的 ⚠️ 小节）。原文提示直接转述即可。
2. **壳更新端点裸敲返回 `{"error":"unauthorized"}` 是正常现象** ——
   `https://hot-update.hermesagent.org.cn/v1/check/<channel>/<target>/<arch>/<ver>` 需要 `deviceId` 等鉴权头，只能在桌面端内部调用。
   **这不代表版本查询失败**，也不代表端点坏了：壳的版本比对只有两条可用路径 —— 桌面端 UI 自检，或免鉴权的 `latest.json`。
3. **`logs\update.log` 里的 `✗ ZIP update failed: HTTP Error 500` 是历史遗留**，来自旧 PyPI 自更新路径，
   与桌面版整包替换机制无关。**别拿它当「升级失败」的证据。**

### 交付话术

给结论时**同时给证据表**（每项：核查项 / 实测值 / 上游值 / 是否一致），
并顺带列出可回收物（`versions\<旧版>\` + `downloads\*.zip`），但**默认建议保留旧版作回滚依据**，
待用户明确说清再清（第 5 原则的阶段划分不变）。

## 🔴 第 9 原则：评估他人的 Hermes 审计报告 —— 「只读文件清单」得出的结论几乎必错

**场景**：用户拿另一份 AI（或人）写的 Hermes 配置审计报告来问「准确吗 / 评估一下」，
或直接要求「对 Hermes 做一次全面健康体检 / 给配置优化建议」。

**这类报告的典型失败模式是：只读日志与文件清单，不查进程、不查端口、不查时效。**
本机 2026-10-12 实测一份 6 条的报告：**2 条结论错误、1 条因果判反、3 条方向对但量级或位置有偏差**。

**交付形态：逐条「判定 + 实测证据」对照表，不复述对方结论**（复述 = 把错误又确认了一遍）。
每条判定都要能指到一条命令的新输出。

### 六类高频误判（每条都有本机实证）

| # | 报告常见说法 | 真相 | 取证命令 |
|---|---|---|---|
| 1 | 「Gateway 不在运行」 | **桌面端自己托管的网关在跑** —— `desktop-owner.json` 的 `dashboardPid` 正监听 `apiBaseUrl`。独立 `gateway run` 进程不存在 ≠ 网关停了。本机那次是 `.gateway-planned-stop.json` 记录的**主动正常停止**（planned stop ≠ 崩溃） | `Get-NetTCPConnection -LocalPort <port> -State Listen` + 读 `desktop-owner.json` |
| 2 | 「陈旧状态文件指向死进程 → 可能导致重复启动异常」 | pid/lock 指向已退出进程**是常态**；只在**当前确定无网关在跑**时才是死残留。且要分清「独立网关遗留」与「桌面托管网关」。**先判有无网关在跑，再判锁是否有害** | `Get-Process -Id <pid>`；pid 内容里的 `argv` 能区分独立网关 / 桌面拉起 |
| 3 | 「日志报错 X」 | **grep 命中 ≠ 现状，必须比对日志 mtime。** 本机报告把 `gateway-stderr.log`（**mtime 2026/6/24**，3.5 个月前）里的 ilinkai DNS 失败 / `reasoning_effort 'auto'` 降级 / `codebase-memory-mcp` CancelledError 当现状 —— 而当前 `.env` 无 `WEIXIN_*`、config 里是 `high`、`mcp_servers` 无该 MCP，**当前配置下根本不可能复现** | `Get-Item <log> \| Select LastWriteTime`，再与当前 config/.env 对照 |
| 4 | 「`auth.json.corrupt` 说明凭据损坏，需重登」 | **用哈希判。** 本机两者 **747B 逐字节相同**（该删的是这份重复文件，不是重登）。且 `providers: {}` 为空**属正常** —— CN 版凭据存 `credential_pool`，`providers` 只给 OAuth 用 | `Get-FileHash` 两者比对；读 `credential_pool` 键 |
| 5 | 「备份文件堆积会让程序误读当前生效配置」 | **后果被夸大，位置也常搞错。** Hermes **只读无后缀的 `config.yaml`**，同目录 `config - litellm.yaml` / `config-bak.yaml` / `*.bak-*` 它根本不看 —— 是**给人看的**干扰。以其**声称的路径**逐个 `Test-Path`，别默认 | `Test-Path` 逐个核；`Get-Content config.yaml` |
| 6 | 「明文密钥 N 个 → 收紧目录 ACL」 | **数量常被高估**（`redact_secrets: true` 会把已读过的密钥回写成 `«redacted:…»`，别按「api_key 行数」报数）；**ACL 建议必须先看绑定地址** —— dashboard 只监听 `127.0.0.1` 时外部不可达，风险仅限本机多用户场景 | `Select-String 'api_key:\s*\S+'` 排除占位符；`Get-NetTCPConnection` 看 `LocalAddress` |

### 必须补做的：`hermes doctor` 是权威健康源，报告作者（和你）都容易漏

**评估「健康类」报告时，`hermes doctor` 是必须跑的交叉验证源** —— 它一次覆盖手工扒不出的面：

```powershell
$exe = (Get-Content "$env:APPDATA\cn.org.hermesagent.desktop\runtime\current.json" -Raw -Encoding UTF8 | ConvertFrom-Json).executablePath
& $exe doctor
```

本机 2026-10-12 实测：报告 6 条全没提，而 doctor 直接报出的真问题 ——

| 面 | doctor 报出 | 严重度 |
|---|---|---|
| **state.db FTS 索引损坏** | `fails a write-health probe (FTS index may be corrupt)` —— `malformed inverted index for FTS5 table main.messages_fts_trigram` | 🔴 会话搜索 / 历史读取会异常 |
| **嵌入式 SQLite 3.50.4 WAL-reset 损坏 bug** | 逐个列出 **7 个库全部暴露**（state.db 167MB / executions / projects / response_store / memory_store / verification_evidence / kanban），修复版 3.51.3+ | 🔴 数据完整性 |
| **配置版本落后** | `Config version outdated (v30 → v39)` | 🟡 |
| **废弃配置键** | `delegation.max_async_children`（应换 `max_concurrent_children`） | 🟡 |
| **Defender 排除建议** | 把 `runtime\hermes-home` 加入排除可降 I/O 开销 | 🟢 |
| **密钥托管内置通道** | config.yaml 已有 `secrets.bitwarden`（`enabled: false`），可开 | 🟢 |

### 交付纪律

- 给「对他人报告的评估」，**也给「你自己新发现的清单」**，并按
  **P0 数据完整性 → P1 清理 → P2 安全 → P3 配置整洁 → P4 磁盘回收** 分级，**不要只评价别人的报告就收尾**。
- 每级标注**代价与是否需授权**（如 FTS 修复 / SQLite 升级可能需重启桌面端 = 中断当前会话；config 版本迁移属配置改动需用户明确授权）。
- 收尾**把要用户拍板的点收敛成 2-3 个问题**，并说明「你说做哪几步，我就按 P0→P4 顺序执行，每步独立验证后再进下一步」。
- ⚠️ **别照报告的建议动手**：它建议的「手动 `hermes gateway run` 验证」实测会与桌面端抢 gateway 单例锁，且会被再次 planned-stop。

## 🔴 第 10 原则：state.db 的 FTS 损坏与自动重建是**复发型**事件，不是一次性故障

**本机实测（2026-10-12、2026-10-13 连续两天各一次）**：Hermes 启动时会对 `state.db` 做写健康探针，
发现 FTS 索引 malformed 就**隔离旧库 → 重建 FTS → 事务性提升**，全程自动、无需用户介入。
**看到 hermes-home 里突然多出一堆大 db 文件不要慌**，先读日志区分「已修复」与「修复失败」。

| 产物 / 日志 | 含义 |
|---|---|
| `state.db.malformed-backup-<YYYYMMDD_HHMMSS>`（本机 ≈ 170 MB） | 损坏库的隔离副本，**落在 hermes-home 根目录**，不与 `backups\` 混放 |
| `backups\state-db-pre-fts-repair-<ts>.db`（本机 ≈ 176 MB） | 重建前的完整快照 |
| `backups\recovered-state-<date>.db` + `.db.recovery.json` + `.quarantine.lock` + `.fts_rebuild.lock` | 行级恢复产物与账目（`recovery.json` 逐表记 `source_rows` / `copied_rows` / `status`） |
| `state.db.repair.lock`（0 B） | 修复流程的锁，**完成后不一定被清掉**，别当残留故障 |
| `WARNING hermes_state: state.db FTS indexes rebuilt in place (schema preserved)` → `state.db repaired via 'rebuild_fts' and promoted transactionally` | **修复成功**的成对标志 |
| `ERROR hermes_state: state.db repair skipped: a live writer still holds state.db` | **修复被活跃写入者挡住**（桌面端/网关在跑）→ 它会在**下次无写入者的启动时自动重试**。本机 10-12 19:46 被挡，次日 08:26 确已成功 |

### 判据与取证（只读）

```bash
H="C:/Users/Administrator/AppData/Local/hermes"
grep -a -iE "malformed|rebuild_fts|promoted transactionally|repair skipped|repaired via" "$H/logs/errors.log" | tail -20
ls -la "$H"/state.db*        # ⚠️ 别用 du -sm 判大小：活跃 db 在增长，du 会报偏小（本机 du 报 172 MB，ls 实为 179,933,184 B）
```

### 三条关键判读

1. **看有没有 `promoted transactionally`** —— 有 = 修复成功、会话搜索可用；只见 `repair skipped` = **未修复**，下次启动还会再来一轮。
2. **「运行时已是最新」≠「SQLite 已修」**：`hermes doctor` 的 `SQLite 3.50.4 (WAL-reset bug)` 与逐库 `is in WAL mode … exposed to the WAL-reset bug` 是同一根因，修复版 3.51.3+。
   本机 `0.21.0-cn.18` **已是上游最新（2026-09-21）却仍带 3.50.4** —— 所以「已是最新版」与「仍暴露于该 bug」两句同时成立。
   **别把前者当成后者已解决的证据**；要确认只能看这轮的 `hermes doctor` 输出。
3. **兜底方案的成本要讲清**：把 state.db 系列从 WAL 降级为 DELETE 可消除暴露，代价是并发读性能损失，**属需用户明确授权的改动**。

### 回收纪律

隔离副本 + 修复前快照在「修复已成功且无需回滚」时可删（本机两份合计 ≈ 350 MB），
但**升级/修复前不删**（第 5 原则：旧版本与最近快照是回滚依据）。

### 🔴 删完主库必须清孤儿 sidecar

删掉一个曾开着连接的 SQLite 主库后，`-shm` / `-wal` 两个 sidecar **不会自动消失**（本机删掉
`state.db.malformed-backup-…` 后留下一对 32 KB `-shm` + 0 B `-wal`）。它们是无主残留，
`state.db.repair.lock`（0 B）同理会在修复后遗留。**每轮清理后按 `<主库名>*` 通配复查一遍并清掉**，否则会在目录里攒成一堆看起来像损坏的碎片。

```bash
for f in "$H"/state.db* ; do [ -e "$f" ] && echo "$(basename $f)"; done   # 只应剩活跃 state.db / -shm / -wal
```

### 上游修复进度（截至 2026-10-13）

CN-Core 仓库已有 **issue #181**（`[Bug] 内嵌 SQLite 3.50.4 存在 WAL-Reset 数据损坏漏洞，建议升级至 3.50.7+`，2026-09-15 提交、**仍 open、0 回复**）；
issue 内实测指出 `0.19.0-cn.7` 与 `0.20.0-cn.9` 的 `sqlite3.dll` **字节完全相同**，即历次升级都未带入修复。
上游最新 release 仍是 `0.21.0-cn.18`（2026-09-21）。**所以 P0 目前无解，只能等上游 —— 不要向用户承诺「升级就能修好」。**

> **2026-10-21 复测**：GitHub releases（per_page=3）最新仍为 `runtime-v0.21.0-cn.18`，本机 doctor 依旧 7 库 WAL 警告（state.db 已 201 MB）、FTS 表正常 —— 本节结论继续成立。

## 🔴 第 11 原则：`doctor --fix` 会**重置用户自定义值**，不只是迁移配置

**踩坑实录（2026-10-13）**：用户授权跑 `hermes doctor --fix` 修「Config version outdated (v30 → v39)」。
它确实迁到了 v39、也清掉了废弃键 —— **但同时把 `delegation` 段两个用户有意调过的值重置为默认**：

| 键 | 用户原值 | `--fix` 后 | 性质 |
|---|---|---|---|
| `_config_version` | 30 | 39 | ✅ 迁移（预期） |
| `delegation.max_async_children` | 3 | 已删除 | ✅ 废弃键清理（预期） |
| `delegation.max_iterations` | **50** | **250** | ⚠️ **重置为默认，非迁移** |
| `delegation.max_concurrent_children` | **3** | **10** | ⚠️ **用户有意设的并发上限被冲掉** |

**纪律（`--fix` 前必做）**：

```bash
H="C:/Users/Administrator/AppData/Local/hermes"
cp "$H/config.yaml" "$H/config.yaml.bak-pre-doctorfix-$(date +%Y%m%d-%H%M)"   # ① 先备份
exe="$(cat "$env:APPDATA/.../current.json" | ...)" ; "$exe" doctor --fix        # ② 再跑
diff "$H"/config.yaml.bak-pre-doctorfix-* "$H/config.yaml"                     # ③ 逐行 diff
grep -n "max_concurrent_children\|max_iterations" "$H/config.yaml"               # ④ 核对是否被重置
```

**交付时必须把这几个被重置的键单独列出来问用户是否复原** —— 别只说「迁移成功、All checks passed」。
本机 `--fix` 还在 config 末尾追加了一段注释掉的 `fallback_model` 模板（未启用，无行为影响，但要提一句）。

> ⚠️ 同理适用于任何「一键修复 / 迁移 / upgrade」型命令：**跑前后都要 diff 配置，把被顺带改动的用户值交回用户确认**。

## 🔴 第 12 原则：skills 目录是「多客户端共享软链接网络」，盘点先画链接图再下结论

背景：自定义 skill 往往不止 Hermes 一个客户端在用（VS Code Claude 插件等），**实体只有一份、靠软链接分发**。
本机 2026-10-21 实测拓扑：

```
C:\Users\<user>\.cc-switch\skills\        ← 真相源（12 个自定义 skill 实体，唯一可写源）
     ▲ SymbolicLink ×12                    ▲ SymbolicLink ×12
  hermes-home\skills\<name>             ~\.claude\skills\<name>
 （与内置分类实体目录混放，共 31 项）      （两侧软链 12+12 全部存活，悬空链已清零）
 历史旁路（2026-10-21 已整体删除）：~\.agents\skills\ 曾是 gitee 备份仓 + 网文 MCP 运行时；
      96 条提交永久留在远端 sandorn/skills（gitee 主 + github 备）。网文 MCP 运行时已迁入真相源
      （novel-pipeline/.venv 在 cc-switch 内重建，config.yaml 与 cc-switch.db 改指新路径）
      —— 任何仍引用 .agents 的笔记/脚本/配置均已过时，读到即证伪。
      迁移当日后续：临时安全备份（72.7MB）应要求已删，回滚改靠 gitee 重新 clone；
      cc-switch/skills 自身 git 化并双推远端（#97 cf4c990，见要点 6）；同日按用户疑点复核
      又扫出 VS Code/Copilot 侧断链与实体副本、MCP 注册解释器漏洞，一并修复为 #98（见要点 8）。
```

**要点**：

1. **链接有两类**：skill 级 SymbolicLink 与 home 级 Junction；`Get-Item <入口> | Select LinkType,Target` 只在**入口**那一级显示（第 3 原则同源）。全库扫链：

```powershell
Get-ChildItem "$H\skills" -Recurse -Directory -Force | Where-Object { $_.LinkType } |
  ForEach-Object { "{0}  [{1}] -> {2}" -f $_.FullName, $_.LinkType, ($_.Target -join ';') }
```

2. **悬空检测**：对每条链 `Test-Path ($_.Target -join '')`。本轮实测 2 条悬空：`hermes-home\skills\devops\ai-infra-manual` 与 `~\.claude\skills\novel-pipeline-cc`（目标在备份仓中被删/从未提交）。清理悬空链**只删链接本身**，绝不 `Remove-Item -Recurse` 链接路径。
3. **`-Recurse -File` 不跟随链接目录**：纯软链目录指纹 files=0（`~\.claude\skills` 实测 0）——恰好可作「其下全为软链」的判据；反过来**别用 `-Recurse` 对含 junction 的树统计体积**（跟随行为不确定，会重复计入或漏计，本轮 runtime 枚举中 hermes-home 与 versions 对同一物理内容交叉重复）。
4. **双副本漂移检测**：对真相源与备份仓的同名 skill 逐文件比「相对路径|长度」（git 仓剔除 `\.git`；`.venv`/`__pycache__` 会制造上千假差异——备份仓里 novel-pipeline 带 .venv 共 2252 文件，真差异只有 2 个）。实测漂移例：`officialdocuments` 备份仓停在 2026-08-05，`gb_gongwen.py` 22.2KB vs 真相源 28.7KB —— **从备份仓恢复会回退公文脚本**。
5. **skill_manage 认不到软链 skill**（报「未在 default profile 中找到」）；skill_view/skills_list 能读。**编辑实体一律 write_file/patch 直改 `~\.cc-switch\skills\<name>\`**，依赖随目录内便于迁移。
6. **（迁移后）远端 = 唯一历史载体**：旧 gitee 仓 96 条提交仍在（gitee 主 + github 备），本地另有 bundle。「接续历史更新远端」标准做法 = **完整 clone → 镜像真相源进来（robocopy /MIR /XD .git .venv，先 `git checkout -- LICENSE .gitignore` 找回被 /MIR 清掉的根文件）→ 单个 fast-forward 提交推送，绝不 force push**；push 前密钥审计三件套见迁移实录。本次已于当日获用户批准完成 push（#97 `cf4c990`：clone→镜像→单提交 fast-forward，Gitee+GitHub 均验证一致、0/0 同步）；后续修正走正常提交流程（#98 `465132e`，见要点 8）。
7. **（迁移完成态）网文 MCP 运行时已并入真相源**：`config.yaml` 的 `mcp_servers.novel-*` 与 cc-switch.db `mcp_servers` 表的 command/args 均指向 `~\.cc-switch\skills\novel-pipeline\.venv`（uv 重建 py3.13，requirements.txt 锁 35 包）与 `mcp\*\*_server.py`；两 MCP 仍 `enabled:false`。**venv 不能拷贝只能重建**（activate/shebang/pyvenv.cfg 硬编码绝对路径）；**迁移成败的最硬验证 = MCP stdio 握手探针**（scripts/mcp_stdio_probe.py：发 initialize、解析 serverInfo），删旧目录后再测通过才算迁完。`hermes config set mcp_servers.<name> '<JSON>'` 按 server 合并（实测其余 server 无损；路径用正斜杠避转义）。
8. **（迁移后全面复核，2026-10-21 同日）真相源收敛 ≠ 全机干净：审计面必须覆盖所有客户端 skill 目录**。push 完成后按用户疑点逐条复核，实测四件事：
   - **其它客户端目录的旧链不会自愈**：`%APPDATA%/Roaming/Code/User/skills/` 实测 9 条 SymbolicLink、`~/.copilot/skills/` 实测 2 条 Junction 仍指向已删的 `.agents/skills`。迁移时只清了 hermes-home 与 .claude 两侧 → **全机扫链要把 VS Code / Copilot 的 skills 目录一并纳入扫描面**。
   - **实体副本会藏在软链机制之外**：`~/.copilot/skills/officecli/` 是真实目录（LinkType 为空），仅 1 个 SKILL.md，SHA256 与真相源逐字节相同——暂未漂移但不受保护。判据 = LinkType 为空 + 与真相源逐文件哈希比对；处置属客户端接入决策，先问用户再动（2026-10-21 用户已选「重链到真相源」，12 条全部重建并复核，见要点 9）。
   - **静态 config 指对 venv ≠ 代码层锁死**：`novel-pipeline/scripts/mcp_utils.py` 的 `register_mcp` 与手动引导原用 `sys.executable`，系统 Python 触发自动注册会注册出错解释器（该函数被 polish_chapter.py / generate_draft_range.py 实际调用）。已修（#98）：新增 `pipeline_python()` 强制解析自带 `.venv` 解释器（nt→Scripts/python.exe、posix→bin/python），缺失即报错中止、不回退。**迁移运行时后要 grep skill 脚本里的 `sys.executable` 与硬编码路径，不能只查 config**。
   - **文档漂移与 db 孤儿一并清**：全库 grep `.agents|Python313|.hermes 路径` 只修活动文档（CHANGELOG 类历史记录不改写），命中 5 个已修（deployment-guide 重写、hermes-skill-standards、officialdocuments×2、style-transfer）；cc-switch.db 里 codex 的 `.agents` 孤儿项目段清除手法 = 只读 dry-run 定位 TOML 段行界 → 确认 cc-switch 进程未运行 → 备份 → 事务 UPDATE → 重开库 PRAGMA integrity_check + 兄弟段/行数断言 → 回滚副本留 `cc-switch/backups/` → 全活动表复查引用清零。
9. **（重链执行 SOP，2026-10-21 实测）死链重指与实体副本转软链**：①先跑 `scripts/audit-skill-links.ps1` 全客户端摸底（good/dead/mispointed/entity 一次汇总），重链后复跑核验；②实体副本转软链过双门槛——文件清单数一致 + 逐文件 SHA256 相同，否则先报告用户、diff 漂移；③删链只删链接本体（PowerShell `Get-Item <链> -Force` 再 `.Delete()`——只摘 reparse 条目、不溯源目标；⚠️ **从 git-bash 调 `cmd //c rmdir` 实测只回显 cmd banner、命令根本不执行**，且删完 `[ -e $link ]` 因跟随链接会假报「已消失」，判存在要用 `[ -L ]` 或 `Get-Item -Force`），建链 SymbolicLink 优先、权限不足回退 Junction（`mklink /J`）；④逐条回验两件事：`SKILL.md` 经链可达 + 链 Target 指向真相源；⑤复核脚本要**逐子项枚举**（`Get-ChildItem $dir -Force` 后逐个打印），别靠管道聚合输出——本轮聚合输出曾假象漏掉整个 Copilot 目录、并对同一 Target 误报「repeats」；⑥**删 skill 的收尾必须清运行台账**：`<hermes>/skills/.usage.json` 是按 skill name 存键的台账（`created_at/state/use_count/pinned`），删实体、删链之后该键**不会自动消失**，会留下 `state: "active"` 指向不存在目录的死条目（实测删完仍残一条，靠它才被抓出）。正解：`json.load` → `d.pop('<name>')` → 同目录临时件 `os.replace` 回写 → 隔几秒复读确认没被活着的写入方还原；验收命令是**扫整个 hermes 家** `grep -rI '<name>' "$LOCALAPPDATA/hermes"`，只剩 `logs/` 才算干净——只 `ls` skills 各端目录会漏掉台账这一层。完整手册（含四客户端拓扑基线表与真相源 git 双推维护）见 `references/symlink-fanout-relink.md`；cc-switch.db 类工具配置库的外科手术见 `references/config-db-surgery.md`。

完整原始证据（全部链接条目、漂移文件清单、cc-switch 结构与 live-state、同轮版本线/doctor 取证）见 `references/skills-symlink-topology-2026-10.md`。

## 🔴 第 13 原则：官方（Nous）桌面版与 CN 桌面版并存 —— 配置共享天然成立；取包走微软分发直链；别碰 winget msstore（2026-11-03 实测）

**触发**：用户要装「官方版」Hermes Desktop，或要求官方版与 CN 版共用一套配置。

### ① 配置共享：零配置即成立（先验证再宣布）
- 用户级 `HERMES_HOME=%LOCALAPPDATA%\hermes`；`~/.hermes` 与 CN `runtime\hermes-home` 均 Junction 到该目录，三处 config.yaml 哈希一致（验证法 = 第 3 原则的双保险法）。
- 官方文档（llms-full.txt → desktop.md）：官方桌面首次启动把 runtime 装进 `HERMES_HOME`，Windows 默认即 `%LOCALAPPDATA%\hermes`，与 CLI 同布局、可互换 → **官方版装完即共用 config/会话/skills/memory，无需任何设置**。
- 固有代价：官方内核（v0.22.x）比 CN（0.21.x）新，官方版首次启动可能把 config.yaml `_config_version` 向前迁移。动手前备份 config.yaml / .env / SOUL.md / auth.json + CN 的 bin wrapper。

### ② 渠道辨伪（三条候选只有一条是真的）

| 渠道 | 判定 |
|---|---|
| winget 源 `fathah.HermesDesktop` | ❌ 第三方 fork（github.com/fathah），供应链风险 |
| 官网 `Hermes-Setup.exe` | ⚠️ 引导器 = 克隆源码本地构建（重、慢），非预构建包 |
| msstore `9PMXK8CZC7KR`（Publisher: **Nous Research Inc.**） | ✅ 官方。但 **GitHub release 不放包**（v0.22.x 0 assets），官网只给 Setup.exe |

### ③ LTSC（无 Store）取包四步
1. 先确认基础设施：`Get-AppxPackage Microsoft.DesktopAppInstaller` → NOT FOUND 即 LTSC 裁剪态。**此态下 winget msstore 源 `show` 能查、`install` 必挂（无 Store 许可服务）——别用 winget msstore 装大包**。
2. store.rg-adguard.net API 取微软官方分发直链：POST `https://store.rg-adguard.net/api/GetFiles`，body `type=ProductId&url=<ProductId>&ring=Retail&lang=en-US`，**必须带浏览器 UA/Referer/Origin 头（裸调 403）**；返回 HTML 锚点里 `锚文本=包名` 与 GUID CDN URL 配对（URL 带时效签名，取到即下）。
3. 下载 ~4.18 GB（含全架构切片）。**curl.exe 用 `D:/` 风格路径**，MSYS `/d/` 路径报 write error 23。
4. 校验三件套：SHA1 == 清单锚点里的值；`Get-AuthenticodeSignature` Valid；签发者 = Microsoft Marketplace CA。⚠️ **商店包由微软重签，SignerCertificate 的 CN 是随机 GUID——这不是假货特征**；判真靠「清单 SHA1 一致 + Marketplace CA + 商店 Publisher」组合。
5. （补充）依赖运行库 VCLibs.140 / UI.Xaml.2.8 / WindowsAppRuntime 先查齐；`Add-AppxPackage -ForceUpdateFromAnyVersion` 本身不依赖 App Installer 应用，LTSC 可装。

### 🔴 AppXSVC 卡死陷阱（本次核心教训：重启才能解）
- winget msstore 安装「超时」≠ 失败：它可能仍以 SYSTEM（S-1-5-18）在后台继续 Stage（部署事件日志可见）；**强杀调用方会留下孤立的在途部署操作**。
- 卡死症状（本机 3 次安装全部复现）：每次 `Add-AppxPackage` 只在日志留一条 `[603] 开始部署 Add`（+391 bundle 流读取器）后无限等待；AppXSVC/StateRepository 零 CPU；连**只读** `Get-AppxLog`/`Get-AppxPackage -AllUsers` 都被拖到超时。
- 排除法全查过、均无关：MOTW（Zone.Identifier）、杀软（SecurityCenter2 + 进程）、网络连接、磁盘空间、CBS RebootPending。
- 解锁分级：①提权重启服务 → StateRepository 宿主 svchost 可 taskkill（自动重启 + 事务回滚，探活恢复）；②**AppXSVC 宿主是受保护进程，提权 taskkill 也 Access denied，在途操作清不掉** → 唯一可靠解 = **重启系统**，重启后用预备脚本收尾。
- 纪律：**无 Store 的 LTSC 装 Store 包，全程走 rg-adguard 直链 + Add-AppxPackage，不碰 winget msstore；部署一旦开始绝不强杀**。判「慢」vs「卡死」：部署事件持续新增 + 服务 CPU 增长 = 慢（大包正常）；只有一条开始事件 + 零 CPU + 只读查询也挂 = 卡死队列。
- 共存纪律：两壳别同时开（每 host 一个 gateway 锁，官方版会附着已有网关但内核版本差有风险）；官方 MSIX 在 WindowsApps 可干净卸载，与 CN 壳互不覆盖、升级渠道各自独立。装完核对 `Get-Command hermes -All`（MSIX 执行别名会与 `%LOCALAPPDATA%\hermes\bin` 的 CN wrapper 竞争）。

> ⚠️ 本条第 ③④ 段的「重启后一条命令装完」路径已备好脚本但**尚未实测通过**（会话因待重启中断）；references 记录了全部已验证步骤与未验证部分，下次续做先读它。

## Pitfalls（常见陷阱）

- **把「独立网关进程不存在」当成「网关停了」**：CN 桌面版**自己拉起的网关（api_server）注册在 `desktop-owner.json` 的 `dashboardPid`**，
  不出现独立的 `gateway run` 进程属正常。**判「网关在不在」一律查 `apiBaseUrl` 端口有无 Listen**，不是看进程名。
- **照「Gateway 没跑，手动起一个吧」的建议执行**：会与桌面端抢 gateway 单例锁，且桌面端会再次按 `.gateway-planned-stop.json` 把它 planned-stop 掉。
  **`planned stop` 是主动正常停止，不是崩溃**，别当故障修。
- **用日志 grep 命中下现状结论（最易被信以为真的一类）**：本机一份报告从 **3.5 个月前**的 `gateway-stderr.log` 里捞出三条「故障」当现状。
  **读任何日志结论前先 `Get-Item <log> | Select LastWriteTime`**，并与当前 config/.env 对照是否还能复现。**按 mtime 排序列日志清单**是最快的一招。
- **把「`providers: {}` 为空」当成凭据丢失**：CN 版凭据存 `credential_pool`，`providers` 仅 OAuth 用。**别据此建议用户重登。**
- **把「同名 `.corrupt` 文件」当成损坏证据**：先 `Get-FileHash` 比对 —— 本机两者逐字节相同，该删的是重复文件而非重建凭据。
- **按「出现 `api_key` 的行数」数明文密钥**：`security.redact_secrets: true` 会把已读过的密钥回写成 `«redacted:…»` 占位符，
  **只数非占位符的**。密钥的真正大头常在 `.env` 与 **旧 `.env.bak-*` / 顺手留下的 `-01.env`** 里（本机后者含 9 行密钥，没人记得）。
- **见到明文密钥就建议「收紧目录 ACL」**：先看**绑定地址** —— dashboard 只监听 `127.0.0.1` 时外部不可达，风险等级要下调。
  同时提示 config.yaml **已内置** `secrets.bitwarden` 通道，别建议从零搭方案。
- **把「备份文件会让程序读错配置」当风险**：Hermes **只读无后缀的 `config.yaml`**，其余备份纯属**给人看**的干扰。可以建议归档，但别渲染成程序风险。
- **只比一条版本线就宣布「已是最新」**：CN 桌面版**壳（`0.9.0`）与运行时（`0.21.0-cn.18`）是两条独立版本线**，
  各有自己的上游清单。只看 `current.json` 会漏掉壳的更新。**两条都要比，见第 8 原则。**
- **把 `hermes update` 的「不支持」当成环境损坏**：那是 CN 便携桌面版的分支级拦截，不是报错。
  **不要因此去修 PATH、重装、改 config** —— 正确入口只有桌面端 → 设置 → 检查更新。
- **把 `logs\update.log` 里的 `ZIP update failed: HTTP Error 500` 当成桌面版升级失败**：那是旧 PyPI 自更新路径的历史遗留，
  与整包替换机制无关。**读日志先确认它属于哪条升级路径。**
- **拿 nightly / prototype tag 当「有新版」**：`latest.json` 只给稳定版；GitHub 上同日可能并存
  `v0.9.1-prototype.nightly.*`。**按 `channel: stable` 口径比对，别把预发布算进版本差。**
- **累加历史结论而不现场复核**：本 skill 里的体积/版本数字都是**某次实测快照**（如 `versions\` 从 4 个收敛到 2 个）。
  **每次都要现场枚举，禁止引用本 skill 的历史数字下结论。**
- **直接照 `hermes --version` 的升级提示执行（必踩）**：该提示可能指向**另一套废弃安装**且是**英文原版 PyPI 包**，会覆盖 CN 分支定制。**先定位真身再动手。**
- **只读指针目录就宣布「只有 N 个版本」（本次踩坑）**：`current.json` 指向当前版本，不代表 `versions\` 下没有别的。**父目录必须全量枚举。**
- **把 Junction 别名当成两套实体（本次踩坑）**：同名路径出现两次 ≠ 两份。用 **Junction 属性（查入口）+ 关键文件哈希**双重验证。
- **用「体积相同」判定同一目录**：真副本体积也会相同。**必须用哈希**。
- **只查目标端的 LinkType**：目标端 `LinkType` 为空，看起来就是普通目录 → 必然误判。**Junction 属性只体现在入口那一级。**
- **凭体积下删除结论**：大目录可能正被进程占用或是 Junction 目标。**先跑进程存活核查。**
- **忽略 pid 文件遗留**：服务已退出但 `.pid` 还在，下次排查会被误导。指向已退出进程的 pid 文件应清理。
- **删除前不查引用面**：`bin\` wrapper、启动文件夹 vbs、计划任务都可能硬编码指向待删目录。**删了 `hermes` 命令就废了。**
- **升级前就删旧版本**：失去回滚能力。**验证新版可启动后再删。**
- **忘了清理自己的探针脚本**：审计过程中落到 `C:\Users\...` 的 `_audit*.ps1` / `_probe*.ps1` **用完要删**，别留成新的"废弃飞溅"。
- **「没有自动更新器」≠「不能远程更新」**：搜不到 `app-update.yml`/Squirrel 不代表无更新能力 —— `manifest.json` 里的 `artifactUrl`+`sha256` 就是完整更新元数据。**下结论前先读 manifest。**
- **🆕 清理脚本里用 `-Filter "*.log"` 会把 `*.log.1` 之类也带走**：实测 `errors.log.1` 被 `-Filter "errors.log.*"` 之外的通配误删，
  而其中可能有用户想保留的内容。**清理前先枚举打印清单，再逐个删**，不要靠通配符一把梭。
- **🆕 删文件前先「改名再删」可规避 `-ErrorAction SilentlyContinue` 静默失败**：直接 `Remove-Item -EA SilentlyContinue` 遇到文件锁会
  **不报错也不删**，事后无法判断。改用：
  ```powershell
  try { Rename-Item $p "$p.deltmp" -Force -EA Stop; Remove-Item "$p.deltmp" -Force -EA Stop; "✓ 已删" }
  catch { "✗ 失败: $($_.Exception.Message)"; if (Test-Path "$p.deltmp") { Rename-Item "$p.deltmp" $p -Force -EA SilentlyContinue } }
  ```
  **改名成功 = 无进程占用**，这是比 `Remove-Item` 更可靠的占用判据；失败则自动回滚原名。
- **🆕 审计探针脚本的清理也要「枚举确认」**：本次因 `_*.ps1` 通配同时匹配了 `_cleanup-*.log`，
  差点把两份清理日志一起删掉。**清理自己的临时文件时用精确路径列表，不用通配。**
- **🆕 给用户的「核实」请求要真的重新跑命令**：用户说「核实吧」时，**不要复述上一轮的结论**，
  而是逐条重新执行命令取新证据。本次正是这样才发现「4 套实体」实为「3 套」、「只有 1 个版本目录」实为 4 个。
  **复述未经复跑的结论 = 把错误又确认了一遍。**
- **🆕 把「venv 里装了什么」当成「谁在用它」**：一个判为废弃的 venv 里若出现 `litellm.exe`、`prisma` 等
  **服务端可执行体/依赖**，说明**有服务在用它**。必须**反向搜索引用**（进程 + 所有配置文件 + 启动项），
  不能只看「它没有我当前任务需要的依赖」。**本次差点因此打断 LiteLLM 网关。**
- **🆕 用进程 `Name`/`CommandLine` 判断目录占用（会误报）**：进程名可能与待删目录**同名却毫无关系**
  （如 `hermes-agent-cn-desktop.exe` 实际跑在别的目录）。**唯一权威判据是 `ExecutablePath`。**
- **🆕 改完配置就以为生效（长驻应用陷阱）**：桌面应用在**启动时快照**配置，之后改 `config.yaml` **不会热更**。
  表现为应用仍用旧路径拉起子进程。改配置前先比对 `config.yaml` 修改时间 vs 应用启动时间；
  删目录前必须让应用重载（重启），**否则删完应用仍会按旧路径拉子进程然后秒死**。
- **🆕 靠「杀掉子进程让应用重载配置」是无效策略**：实测杀掉 MCP 子进程后应用**不会**自动重启它
  （多数 MCP 是按需启动）。反复杀只会空转。**正解是重启应用 + 在交付里告知用户。**
- **🆕 `Remove-Item -Recurse` 报错后不一定「全都没删」**：它是尽力而为，**已删部分不回滚**，
  目录可能只剩小体积残留。报错后要**复查残留并二次删除**，不要以为「报错了 = 没动过」。
- **🆕 前台跑会 fork 后台子进程的服务脚本，命令会「超时」**：如 `start.ps1` 启动后台守护后会因
  子进程持有 stdout 管道而卡住（`exit 124`）。**这是正常现象**，验收依据应是**日志中的「服务就绪」+ 健康检查端点**，
  不是命令退出码 —— 否则会把成功误判为失败。
- **🆕 交付时忘了点明「环境改动尚未生效」**：若因不能中断会话而未能重启应用，
  **必须在交付里显式写明「需重启一次，否则下次启动 X 会失败」** —— 否则用户会在下次遇到莫名的失败。
- **🆕 `runtime\desktop-bin\hermes.cmd` 可能是失效残留（静态硬编码指向已删除的版本）**：实测它写死 `runtime\versions\0.17.0-cn.5\...exe`，
  而该版本早已删除 → 运行即报「系统找不到指定的路径」。**不要用它调 CLI**。改从 `runtime\current.json` 的 `executablePath` 取当前真身 exe
  （`...\versions\<ver>\hermes-agent-cn-runtime-win32-x64.exe`）直接调用；`hermes` 通常也不在 PATH。升级后这类静态 wrapper 还会再次漂移——
  **判定「哪个 launcher 可用」永远以 `current.json` 为准**，与第 4 原则的「动态解析 wrapper」是同一根因的两面。
  > **2026-10-13 更正**：本机 `desktop-bin` 下的静态残留**已于 2026-10-08 被替换为动态版**（旧文件改名 `*.bak-20261008-112158` 留存），三处 wrapper 现均可用。
  > 本条保留的是**通用陷阱**（静态 wrapper 会随升级漂移），不要再把它当成本机现状。
- **🆕 别把 CLI 的「not a recognized config key」当真**：`hermes config set agent.<key>` 对某些真实存在的键会误报未识别（键名注册表不全）。
  该警告不代表 Key 无效 —— 需回到桌面端 JS / provider profile 源码确认键是否被读写，再决定是否相信。
- **🆕 靠快捷方式的名字判断它指向哪套（会误判）**：开始菜单里可能并存 `Hermes.lnk`（死链，指向已删的旧 `Hermes.exe`）
  与 `Hermes Agent CN Desktop.lnk`（活链）。**必须用 `WScript.Shell` 解析 `TargetPath` 再 `Test-Path`**，名字毫无信息量。见第 7 原则。
- **🆕 把「PATH 上有某目录」当成「命令可用」**：`%LOCALAPPDATA%\hermes\bin` 在 PATH 上但**目录为空** → `hermes` 仍 command not found。
  **入口文件缺失与 PATH 配置错是两回事**，查之前先 `Get-ChildItem <dir>` 看空不空。
  > **2026-10-13 更正**：本机该目录**已不是空的**（含动态 `hermes.cmd` / `hermes.bat`），`hermes` 现在可直接裸调。通用教训仍成立，但本机现状已变。
- **🆕 用 `tasklist /FI` 判断 Hermes 是否在运行（会误报「没跑」）**：本机实测 `tasklist //FI "IMAGENAME eq hermes-agent-cn-desktop.exe"`
  返回空，而桌面端确实在跑。**判断「桌面端在跑、跑的哪一版」一律读 `runtime\desktop-owner.json`**
  （`desktopPid` / `dashboardPid` / `runtimeVersion` / `apiBaseUrl`，是应用自己写的权威记录），
  需要确认端口存活再配一次 `apiBaseUrl` 的健康检查。
- **🆕 别用 `cmd /c` 从 git-bash 调 `desktop-bin\hermes.cmd` 取版本**：实测只回显 cmd 的 banner（`Microsoft Windows [版本…]`），
  脚本体没被执行，看起来像「wrapper 坏了」——其实是 MSYS 下 `//c` 转义与路径转换的坑。
  **要版本号就直接调 `current.json` 的 `executablePath`**（`"$EXE" --version` → `Hermes Agent v0.21.0 (2026.8.31)`，实测有效）；
  或在真正的 cmd.exe 会话里跑 wrapper。
  > **2026-10-13 更正**：从 **git-bash 直接执行**（不走 `cmd /c`，即 `./bin/hermes.cmd --version`）**实测成功并回真实版本号**，
  > 所以「bash 调 .cmd 一定坏」不成立 —— 真正会踩的是 MSYS 把 `/c` 改写成路径那一层。**首选仍是直调 `current.json` 的 `executablePath`**（最稳、不依赖 wrapper）。
- **🆕 用 PowerShell 的 `$pid` 写进程查询会静默失效**：在 bash 里执行 `Get-CimInstance Win32_Process -Filter "ParentProcessId=$pid"`
  时 `$pid` 被 **bash** 先展开成空 → 查询条件残缺。**PS 片段里的 `$` 变量一定要包在单引号里**，避免被外层 shell 插值。
- **🆕 pwsh 脚本的中文输出经 git-bash 管道会乱码**：直接 `pwsh -File <脚本>.ps1` 时脚本里的中文 `Write-Output` 到终端全是乱码（本 skill 自带的 `audit-hermes-topology.ps1` 即如此）。**对策：脚本内不靠 stdout —— 用 `Add-Content -Encoding UTF8` 把结果落盘成文件，再 read_file 读**；关键 JSON（current.json 等）直接 cat 原文件，别依赖脚本转述。**同族坑（2026-10-21 实证）：BOM-less 的 .ps1 正文里写中文注释/字符串，pwsh 直接 ParseError**（无 BOM 按 ANSI/GBK 读源码，中文被判非法 token，一行都不跑；write_file 写的 .ps1 默认无 BOM）。**探针脚本正文一律纯 ASCII（英文标签），中文只允许出现在 `Get-Content -Encoding UTF8` 读取的“数据”里**；确需中文标签就落盘 .txt 后 read_file。
- **🆕 doctor 的「All checks passed 🎉」与一堆 ⚠ 并存是常态**：0.21.0-cn.18 实测 7 条 SQLite WAL 警告 + 多条未登录 / 可选包未装警告，仍报 All checks passed。**⚠ 是容许项 —— 汇报时要把 ⚠ 列出来，而不是只转述 All checks passed**；更别拿这句当「SQLite bug 已消除」的证据。FTS 健康时 doctor 在 Directory Structure 节列出 `FTS tables: ...`，不再单独报损坏。
- **🆕 修自定义 skill 的内容别走 skill_manage**：软链 skill skill_manage 认不到（报「未在 default profile 中找到」）—— 见第 12 原则，直改 `~\.cc-switch\skills\<name>\` 实体。
- **🆕 Compress-Archive 会静默跳过隐藏目录（.git）**：用它备份 git 仓得到的是**缺历史的 zip**（实测 2428 项里 .git=0、无任何报错）。整目录备份用 `robocopy /E /XJ`（/XJ 防跟链接）或先 `git bundle create x.bundle --all` 固化历史；**备份后必须抽查关键隐藏物**（.git\HEAD、.venv\Scripts\python.exe）存在才算数。
- **🆕 venv 不能整目录搬/拷，只能重建**：activate 系列、脚本 shebang、pyvenv.cfg 均硬编码创建时绝对路径，拷走即坏。标准做法：requirements.txt → 新位置 `uv venv --python 3.13` + `uv pip install -r requirements.txt` → import 冒烟 + `py_compile` 关键脚本 + 包数对比；迁完再做真实服务级验证（如 MCP 握手）。
- **🆕 顶层空壳目录被句柄锁死（无进程可见）→ 先清内层再删壳**：顶层 `Rename-Item`/`Remove-Item` 报 denied、psutil 查不到任何 CWD/ExecutablePath/CommandLine 指向它、内层却可正常改名 —— 把内层改名后删除，锁随内容释放，顶层立即可删（实测 ~/.agents 以此删净）。硬刚顶层只会空转。详见 windows-file-management skill 同名小节。
- **🆕 patch/write_file 的内容参数里，反斜杠+小写字母会按转义解释**：实测 new_string 里的 Windows 路径（runtime 的 r 前有反斜杠）被解释成真回车，目标行断成两截。**给文档/代码写含 Windows 路径的内容一律用正斜杠**（`~/AppData/.../runtime` 这种形式），写完 read_file 复核关键行；old_string 同理——想匹配已被转义弄坏的行，要在 old_string 里复现那个真回车。
- **🆕 pwsh：`if (...) {...} | Out-File` 直接 ParserError（empty pipe element）**：语句/foreach 语句体不能直接接管道。本次一个会话踩了 3 次。**正解：收集进 `$L = @()` 数组再统一 `$L | Out-File`**；写探针脚本前就按这个形状写，别修完再跑。
- **🆕 pwsh 的 `$env:TEMP` 可能被重定向到别的盘**（本机 = `D:\TMP` 而非 `%LOCALAPPDATA%\Temp`）：落盘探针的输出文件不在预期位置别当「没写成」。先 `pwsh -NoProfile -Command 'Write-Output $env:TEMP'` 定位真实 TEMP 再去那里 cat。
- **🆕 原生 curl.exe 不认 MSYS `/d/` 路径**：`-o /d/Downloads/x` 报 `curl: (23) write error` + GBK 乱码「系统找不到指定的文件」。给原生工具传 `D:/Downloads/x` 风格路径（与 memory 里「原生 Windows 程序路径」纪律同源，curl 是高频踩点）。
- **🆕 商店 MSIX 包的 Authenticode 签名「SignerCertificate CN=随机 GUID」不是假货特征**：Store 包由 Microsoft Marketplace CA 重签，签名者证书本来就长这样。判真伪用「rg-adguard 清单 SHA1 逐字节一致 + Marketplace CA 签发 + 商店 Publisher 名」三件套，别看到非厂商名的签名者就判假。
- **🆕 判断 AppX 部署是「慢」还是「卡死」看三件**：部署事件是否持续新增（`Get-AppxLog`/AppXDeploymentServer 操作日志）、AppXSVC/StateRepository 进程 CPU 是否增长、只读 `Get-AppxPackage` 是否秒回。事件停在一条 + CPU 恒零 + 只读查询也挂 = 部署队列卡死，继续等待和重试都无效。


## 清理执行阶段（audit → 实际动手）

审计与执行是**两个阶段**，用户确认清单后才进入执行。执行阶段的铁律：

### 执行前：前置断言

```powershell
# 断言当前激活版本符合预期，不符合就中止（防止在错误时刻动刀）
# ⚠️ 待比对版本要从「本次审计开头的实读结果」取，别抄本 skill 的历史数字
$exp = '<本次审计实测的 runtimeVersion，如 0.21.0-cn.18>'
$act = (Get-Content "$R\current.json" -Raw -Encoding UTF8 | ConvertFrom-Json).runtimeVersion
if ($act -ne $exp) { throw "激活版本非预期（$act ≠ $exp），中止" }
# 断言目标目录无进程占用
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match '<目标片段>' }
```

### 执行中：分阶段 + 逐步打印

```powershell
function W($m) { Write-Output $m; Add-Content -Path $LOG -Value $m -Encoding UTF8 }   # 屏幕 + 日志双写
W "  ✓ 删除 $v  释放 $s MB"    # 每项都报「删了什么 / 释放多少」
$total += $s                   # 累计，最后给总额
```

### 🔴 上面这个模板有两个实证的坑（2026-10-13 双双踩中）

**坑 1：函数里既 `Write-Output` 又 `return $值` → 返回值变成数组，累加器炸。**
若把「删一项并返回释放的 MB」包成函数，函数体的 `W`（内部是 `Write-Output`）会把日志行也灌进管道，
于是 `Kill-Item` 返回 `[System.Object[]]`，`$total += (Kill-Item $p)` 直接报：

```
Method invocation failed because [System.Object[]] does not contain a method named 'op_Addition'.
```

**注意：这个异常是「累加」失败，不一定是「删除」失败** —— 本机次次都真的删了（复查全部 `已清除`），只是总额算不出来。
修法三选一：① 日志改用 `Write-Host`（不进管道）；② `return ,$mb` 或 `[double]$mb` 显式定型；③ 干脆别把删除包成函数，`$total` 用 `Get-Item` 前后差值算。

**坑 2：`Remove-Item` 被进程句柄挡住时，「就地截断」是可行的替代法。**
对日志类文件（内容可丢弃、句柄被长驻进程持有），截断保留文件本体、清空内容即可释放空间，且**不打断持有它的进程**：

```powershell
try { $fs = [System.IO.File]::Open($p, 'Open', 'Write', 'ReadWrite'); $fs.SetLength(0); $fs.Close(); "✓ 已就地清空" }
catch { "✗ $($_.Exception.Message)" }
```

⚠️ 决策纪律：**改名→删除仍是首选**（能确证无占用）；只有在`Rename-Item` 也报 `being used by another process` 时才退到截断法，
并在交付里写明「文件保留、内容已清空」。截断法只适用于**无需回滚的日志**，绝不用于数据库或配置。

**分阶段的意义**：本次分「零风险批」与「需处理引用批」两段执行，
第一段释放 2.1 GB 且完全不碰引用面，第二段才动被 wrapper 引用的目录 —— **一段出错不影响另一段**。

### 执行后：交叉验证

| 验证项 | 手段 |
|---|---|
| 目标已消失 | `Test-Path` 返回 False |
| 关键实体仍在 | 真身进程、`config.yaml`、MCP 进程 |
| 命令仍可用 | `cmd /c "<wrapper> --version"` |
| PATH 解析正确 | `where.exe <工具>` |
| 总账对得上 | 逐目录 `Get-DirSize` 前后对比 |

⚠️ **清完立刻删掉自己的探针脚本**，并**确认没有误伤**用户文件（本次逐个核对了 `uvicorn.exe` 是否被误删）。

## 相关

- `references/multi-install-topology-2026-09.md` — 本次实测完整记录：CN 桌面版三套实体拓扑、错误结论的更正过程、三级清理清单与体积实据
- `scripts/audit-hermes-topology.ps1` — **只读体检脚本**，一次跑完输出真身/版本池/体积/进程占用/PATH 遮蔽。任何时候要盘点拓扑，先跑它，别手敲
- `templates/hermes-cli-wrapper/hermes.cmd`、`hermes.sh` — 动态解析运行时的 CLI wrapper 模板，**可直接复制修改**。删除被 wrapper 引用的目录前必须先部署它
- `templates/dynamic-runtime-launcher.vbs` — **启动文件夹专用**的动态启动器模板（VBScript 零依赖解析 `current.json`，升级后自动跟随）。删除被启动项引用的目录前必须先改造它
- `references/shared-venv-decoupling-2026-09.md` — 本次实测：单个 3.2 GB 目录被 LiteLLM/Gateway vbs/MCP 三方共享的解耦全过程、`Access denied` 诊断、应用配置快照陷阱
- `references/upgrade-version-verification-2026-10.md` — 2026-10「`hermes update` 说不支持」事件的完整原始证据（各 JSON 原文、上游端点返回、双版本线比对表），第 8 原则的实证底稿
- `references/hermes-config-health-audit-2026-10.md` — 2026-10-12 实测：一份 6 条第三方审计报告的逐条复核证据表、`hermes doctor` 报出的真问题、陈旧锁 / 日志时效性 / 密钥分布的原始数据。第 9 原则的实证底稿
- `scripts/hermes-health-probe.ps1` — **只读健康探针**：Junction 归属 / 真身进程与端口 / `desktop-owner.json` / pid 文件存活 / **日志时效性对照** / 密钥分布（打码）/ doctor 摘要。评估健康类报告或做体检先跑它，别手敲
- `references/state-db-fts-repair-2026-10.md` — 2026-10-12/13 连续两轮 `state.db` FTS 损坏→自动重建的原始证据（日志原文、产物清单与字节数、`repair skipped` 被活跃写入者挡住后次日自愈的时间线）。**第 10 原则的实证底稿**
- `references/doctor-fix-and-cleanup-2026-10-13.md` — 2026-10-13 执行实录：`doctor --fix` 的完整 config diff（v30→v39 + 两个被重置的 delegation 值）、719.5 MB 清理清单与逐项释放量、`mcp-stderr.log` 截断法全过程、孤儿 sidecar 清理、上游 issue #181 原文要点。**第 11 原则 + 执行阶段的实证底稿**
- `references/skills-symlink-topology-2026-10.md` — 2026-10-21 实测：skills 多客户端软链接网络全图（cc-switch 真相源 / hermes-home 与 .claude 双侧软链 / .agents gitee 备份仓）、2 条悬空链证据、双副本漂移文件清单（officialdocuments / novel-pipeline）、cc-switch 结构与 live-state、同轮版本线与 doctor 取证。**第 12 原则的实证底稿**（记录的是迁移前状态，历史档案）
- `references/symlink-fanout-relink.md` — 软链扇出拓扑的审计与重链手册：四客户端拓扑基线表、删旧根前必扫全部客户端的铁律、重链五步流程、实体副本转软链的哈希门槛、真相源 git 仓日常维护与「保留历史本地覆盖」双推法
- `references/config-db-surgery.md` — 工具配置 SQLite（cc-switch.db 类）外科手术模式：宿主停跑→backups 备份→只读 dry-run 定段→事务 UPDATE→integrity_check 重验，含 TOML 段行界定位与兄弟段断言
- `scripts/audit-skill-links.ps1` — 全客户端 skills 目录软链审计（hermes/.claude/vscode/copilot 四根，可 -ExtraRoots 扩展）：一次输出 good/dead/mispointed/entity 汇总与逐条明细
- `references/skills-truth-source-migration-2026-10.md` — 2026-10-21 执行实录：~/.agents 删除与真相源收敛六阶段（备份三件套、venv 重建、config/db 改指、悬空链清理、MCP 握手终验）、git 历史保留方案（clone→镜像→fast-forward；当日获准 push 完成，#97 cf4c990）、密钥审计三件套。**第 12 原则迁移部分的实证底稿**（记录至 push 前状态；push 结果与迁移后全面复核见第 12 原则要点 6/8）
- `scripts/mcp_stdio_probe.py` — MCP stdio 握手探针：对 server 脚本发 initialize，打印 serverInfo/capabilities；迁移/启用 MCP 前后的最硬验证（纯标准库）
- `references/official-desktop-coinstall-2026-11.md` — 2026-11-03 实测：官方（Nous）桌面版与 CN 版并存安装全过程——HERMES_HOME 共享验证、渠道辨伪（fathah fork vs Store 官方包）、rg-adguard 直链获取与三件套校验、winget msstore 半途强杀导致 AppXSVC 在途部署锁死的三次复现与解锁尝试分级、重启后收尾脚本。**第 13 原则的实证底稿**
- Junction 判定与「改配置前先证明东西存在」见 `mcp-diagnostics` skill
- Windows 文件删除铁律与卸载流程见 `windows-file-management` skill
- 自启动审计与手动启动入口见 `windows-autostart-and-services` skill
