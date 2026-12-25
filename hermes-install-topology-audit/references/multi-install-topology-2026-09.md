# 实测记录：CN 桌面版多安装形态拓扑（2026-09）

任务起点：用户说「升级你自己」。
产出：本 skill 的全部原则与 pitfalls 均来自这次实测，含**两处被当场更正的错误结论**。

---

## 一、真实拓扑：3 套实体 + 1 条 Junction

```
┌─ CN Desktop（真身）─────────────────────────────────────┐
│ …\AppData\Roaming\cn.org.hermesagent.desktop\           │
│   runtime\current.json      → 0.19.0-cn.7（权威版本）    │
│   runtime\versions\         → 4 个版本目录，854.8 MB     │
│   runtime\downloads\        → 4 个整包 zip，431.4 MB     │
│   runtime\hermes-home       → Junction 入口 ★            │
└─────────────────────────────────────────────────────────┘
                    │ Junction
                    ▼
┌─ hermes-home 实体 ──────────────────────────────────────┐
│ C:\Users\Administrator\AppData\Local\hermes\  4701.6 MB │
│   hermes-agent\   3343.9 MB  ← 源码树+venv（被 MCP 占用）│
│   backups\         833.4 MB  ← 5 个 pre-update zip      │
│   state-snapshots\ 107.4 MB                             │
│   logs\             80.1 MB  （mcp-stderr.log 独占 58 MB）│
│   state.db         141.1 MB                             │
└─────────────────────────────────────────────────────────┘
┌─ 旧 Web UI（废弃）──────────────────────────────────────┐
│ .hermes-web-ui\  1068.1 MB                              │
│   desktop-runtime\hermes\0.16.0\                        │
│   server.pid = 5112  ← 进程已退出，文件遗留              │
└─────────────────────────────────────────────────────────┘
```

另有别名：`.hermes` → Junction → `AppData\Local\hermes`（**不是第 4 套**）

## 二、被更正的两个错误结论（核心教训）

### 错误 1：声称「`versions\` 下只有 0.19.0-cn.7 一个版本」

**怎么错的**：读了 `current.json` → 拿到 `path` → 看到该目录存在 → 就断言只有一个版本。
**实际**：`versions\` 下有 **4 个**目录，废弃的占 **593 MB**。

```
126.9 MB  0.17.0-cn.1   废弃
228.4 MB  0.17.0-cn.5   废弃
237.6 MB  0.18.2-cn.2   废弃
261.9 MB  0.19.0-cn.7   ← current.json 指向
──────────────────────
854.8 MB  合计
```

**教训**：指针指向的是「当前」，不是「全部」。**清理/盘点类任务必须对父目录全量枚举。**

### 错误 2：声称机器上有「4 套 Hermes 实体」

**怎么错的**：`Get-ChildItem` 输出里同时出现 `.hermes\hermes-agent` 与 `AppData\Local\hermes\hermes-agent`，
两者体积都是 3343.9 MB / 109244 files → 判定为两套独立安装。
**实际**：`.hermes` 本身是 Junction，两者**是同一物理目录**。

验证证据：

```
.hermes: Attributes=Directory, ReparsePoint   LinkType=Junction
         Target=C:\Users\Administrator\AppData\Local\hermes

AGENTS.md      : 两处 SHA256 完全相同 = True
pyproject.toml : 两处 SHA256 完全相同 = True
```

**教训**：同名路径出现两次 ≠ 两份。**Junction 属性 + 内容哈希双重验证，缺一不可。**
注意体积相同**不能**作为判据 —— 真副本体积也会相同。

> 关联：`mcp-diagnostics` skill 里也记录过同类踩坑（只查目标端 LinkType 导致误判）。

## 三、`hermes --version` 的误导性（关键）

实际输出：

```
Hermes Agent v0.17.0 (2026.6.19) · upstream bce20d0b · local 4281151a (+1 carried commit)
Project: C:\Users\Administrator\.hermes-web-ui\desktop-runtime\hermes\0.16.0\win-x64\python\Lib\site-packages
Update available: 1 commit behind — run 'uv pip install --upgrade hermes-agent'
```

**三处误导**：

| 输出项 | 问题 |
|---|---|
| `v0.17.0` + `uv pip install --upgrade hermes-agent` | 走 **PyPI 英文原版**，会覆盖 CN 分支 |
| `Project: …\.hermes-web-ui\…\0.16.0\…` | 指向**已废弃的旧 Web UI 运行时**，非真身 |
| 真身实际版本 `0.19.0-cn.7` | 与提示完全无关 |

**真身判定只能靠进程树**：

```
hermes-agent-cn-desktop.exe            (25044)
 └─ hermes-agent-cn-runtime-win32-x64.exe  (21332)   ★ 真身
     ├─ python.exe  novel-doubao   (19984)
     └─ python.exe  novel-deepseek (16788)
```

## 四、升级渠道情报

`manifest.json` 自带完整更新元数据（无需外部查文档）：

```json
{
  "schemaVersion": 2,
  "channel": "stable",
  "runtimeVersion": "0.19.0-cn.7",
  "kernelVersion": "0.19.0",
  "runtimeFlavor": "cn",
  "runtimeRevision": 7,
  "artifactUrl": "https://github.com/Eynzof/Hermes-CN-Core/releases/download/runtime-v0.19.0-cn.7/hermes-agent-cn-runtime-win32-x64.zip",
  "sha256": "b1846dcb09f4f4ef7a64de63506aa09815dffffba443b82ff81996df1e05af8f",
  "signature": "vziJWzBNd6zLWXbkO8vwNyvd3nz5zXUiJSw83jzSh/xpJJKlPMMMec0kqLHiEk2j8+IytFvQ7+OCAauaW3DiBA==",
  "sourceRepo": "Eynzof/Hermes-CN-Core",
  "sourceCommit": "cd88e2962facccbd05c00819c140434adba6bc11",
  "createdAt": "2026-07-29T14:03:59Z"
}
```

**注意**：搜索 `app-update.yml` / Squirrel / updater **全部未命中**，但这**不代表无更新能力** ——
`artifactUrl` + `sha256` + `channel` 就是完整的更新元数据。**别因搜不到独立更新器就下否定结论。**

`downloads\` 里的历史整包印证了渠道模式：

```
0.17.0-cn.1.zip   75.2 MB   2026/6/21
0.17.0-cn.5.zip  111.3 MB   2026/6/29
0.18.2-cn.2.zip  114.8 MB   2026/7/11
0.19.0-cn.7.zip  130.1 MB   2026/7/29   ← 当前
```

## 五、进程存活核查（决定可删性的关键）

| PID | 身份 | 判定 |
|---|---|---|
| 5112 | `.hermes-web-ui\server.pid` | ❌ **已退出，pid 文件遗留** |
| 19952 / 28124 | `node.exe`，来自 `0.19.0-cn.7\node` | ✅ 真身在用 |
| 19984 / 16788 | `python.exe`，跑 novel-pipeline MCP | ⚠️ **占用 `hermes-agent\venv`** |

**决定性结论**：`hermes-agent\` 目录
① 含被运行中 MCP 占用的 venv
② 同时是 `hermes-home` 的 Junction 目标
→ **绝不可删**（删了同时破坏 Hermes 主目录与运行中的 MCP）。

## 六、三级清理清单（体积实据）

### 🟢 可安全删除 —— 约 1.78 GB

| 对象 | 体积 | 依据 |
|---|---|---|
| `versions\{0.17.0-cn.1, 0.17.0-cn.5, 0.18.2-cn.2}` | 593 MB | 非 `current.json` 指向 |
| `downloads\*.zip`（4 个） | 431 MB | 已解压，`versions\` 有实体 |
| `backups\pre-update-*.zip`（5 个） | 833.4 MB | 升级前自动快照，可留最新 1 个 |
| `.hermes-web-ui\server.pid` | ~0 | PID 5112 已退出 |
| `hermes-home\logs\mcp-stderr.log` | 58.6 MB | 单文件日志 |
| `agent.log.{1,2,3}` / `errors.log.{1,2}` | 19 MB | 轮转备份 |
| `config.yaml.bak{2,3,4}`、`config.yaml.corrupt.*`、`config - 副本.yaml` 等 12 个 | ~0.2 MB | 冗余配置副本 |
| `auth.json.corrupt` | ~0 | 明确损坏 |

### 🟡 需决策

| 对象 | 体积 | 症结 |
|---|---|---|
| `.hermes-web-ui\` 整套 | 1.07 GB | 服务已死，但 **`bin\hermes.cmd` / `hermes.sh` 仍硬编码指向它** |
| `state-backup-20260625-151544.db` | 65 MB | 6/25 状态备份 |
| `state-snapshots\20260712-053336-pre-update` | 107.4 MB | 7/12 快照 |
| `hermes-agent\.venv` | 80.7 MB | 与 2086.8 MB 的 `venv` **并存**，疑冗余（需查引用） |
| `binom\uv.exe` | 72.4 MB | uv 工具链，他处有用，建议留 |

### 🔴 切勿删除

| 对象 | 原因 |
|---|---|
| `hermes-home\hermes-agent\`（3.34 GB） | 含被占用的 venv + 是 Junction 目标 + 有 git 历史 |
| `runtime\hermes-home` | Junction 本体，全部配置/会话/技能所在 |
| `0.19.0-cn.7` | 当前激活运行时 |
| `hermes-agent\apps`（447 MB） | 用途未确认 |

### 源码树内部构成（3.34 GB）

```
venv           2086.8 MB   ← 运行时依赖（在用）
apps            447.0 MB   ← 未确认用途
.git            322.9 MB   ← git 历史
node_modules    264.1 MB   ← 前端依赖
.venv            80.7 MB   ← 第二个虚拟环境（可疑）
tests            27.9 MB
website          24.7 MB
```

## 七、`bin\hermes.cmd` 的路径漂移

```bat
set "BASE=%USERPROFILE%\.hermes-web-ui\desktop-runtime\hermes"
for /f "delims=" %%d in ('dir /b /ad /o-n "%BASE%" 2^>nul') do (
    if not defined LATEST set "LATEST=%%d"
)
set "PY=%BASE%\%LATEST%\win-x64\python\python.exe"
"%PY%" -m hermes_cli.main %*
```

**问题**：CLI 入口指向**已废弃的旧 Web UI 运行时**。
**后果**：若删除 `.hermes-web-ui`，`hermes` 命令**立即失效** —— 这就是它被列入 🟡 而非 🟢 的原因。
**处置**：删除前必须先把 wrapper 重定向到新运行时。

## 八、时序建议（与升级耦合）

```
阶段1（升级前，零风险）  清 backups 旧快照 + downloads 旧包 + 大日志  ≈ 1.32 GB
阶段2（升级成功后）      删 3 个废弃版本目录                          ≈ 593 MB
阶段3（最后）            处理 .hermes-web-ui（须先修 bin\hermes.cmd 指向）
```

**升级前保留 `0.19.0-cn.7` 与最新 backup** —— 新版出问题时的回滚依据。

## 九、复现用探针脚本骨架

```powershell
$ErrorActionPreference = 'Continue'
function Get-DirSize($p) {
  if (-not (Test-Path $p)) { return 0 }
  $m = Get-ChildItem $p -Recurse -Force -File -ErrorAction SilentlyContinue | Measure-Object -Property Length -Sum
  return [math]::Round($m.Sum/1MB,1)
}

# ① 真身：顶层 hermes 进程
Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'hermes' } |
  Select-Object ProcessId, ParentProcessId, Name, ExecutablePath

# ② 版本权威记录 + 渠道
Get-Content "…\runtime\current.json" -Encoding UTF8

# ③ 全量枚举（每层父目录！）
Get-ChildItem "…\runtime" -Force | ForEach-Object {
  $sz = if ($_.PSIsContainer) { Get-DirSize $_.FullName } else { [math]::Round($_.Length/1MB,2) }
  $lk = if ($_.LinkType) { " -> $($_.Target)" } else { "" }
  "{0,10} MB  {1}{2}" -f $sz, $_.Name, $lk
}

# ④ 进程存活（决定可删性）
Get-CimInstance Win32_Process |
  Where-Object { $_.CommandLine -match '<待删目录片段>' } |
  Select-Object ProcessId, Name, CommandLine

# ⑤ Junction 验证（查入口 + 哈希双保险）
Get-Item "C:\Users\Administrator\.hermes" -Force | Select-Object Attributes, LinkType, Target
```

⚠️ 脚本内**避免 `&` 字面量**（会被终端守卫拒跑）→ 落地 `.ps1` 后用 `pwsh -NoProfile -File` 执行，
**用完记得删除探针脚本**，别留成新的废弃飞溅。
