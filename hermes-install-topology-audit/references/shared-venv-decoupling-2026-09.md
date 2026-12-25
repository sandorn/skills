# 共享 venv 解耦实测记录（2026-09）

> 场景：用户判定某源码树目录（3.2 GB / 104,019 files）是「打包失败的无用遗留」，要求清理。
> 实测发现它被 3 个独立服务共享，直接删会同时打断三项服务。

## 一、目标与初始误判

| 项 | 值 |
|---|---|
| 目标路径 | `…\AppData\Local\hermes\hermes-agent` |
| 体积 | 3,196.7 MB / 104,019 files |
| 构成 | `venv` 2015.8 MB（大头）、`.git` 327.4 MB、`node_modules` 264.1 MB、`apps` 447 MB |
| 用户判断 | 「之前下载的 hermes 完整版，生成 exe 桌面文件时失败，所以改用社区桌面版」 |
| **实测真相** | 判为「废弃」属实，但**它已被其他服务接管使用**，不是纯垃圾 |

## 二、反向搜索发现的 3 个消费者

### 消费者 1：LiteLLM 网关（最隐蔽）

```powershell
# .litellm\start.ps1 第 68 行
$env:SSL_CERT_FILE = "$env:USERPROFILE\AppData\Local\hermes\hermes-agent\venv\Lib\site-packages\certifi\cacert.pem"
$env:REQUESTS_CA_BUNDLE = $env:SSL_CERT_FILE
```

且该 venv 内实际装着：

```
litellm-1.90.0          ← 网关本体
prisma-0.15.0           ← LiteLLM 必需依赖
…\venv\Scripts\litellm.exe
```

**这是怎么形成的**：当初建 LiteLLM 时手头只有这个 venv，就直接借用了。**venv 里装了什么 ≠ 谁在用它** ——
必须反向搜索才能发现。

**验证证据**（改前实测确有证书错误，改后消失）：

```
# 迁移前跑新 venv 的 litellm --version，出现：
SSL: CERTIFICATE_VERIFY_FAILED certificate verify failed: unable to get local issuer certificate
# 迁移后网关日志尾部：无 CERTIFICATE_VERIFY_FAILED
```

### 消费者 2：启动文件夹的 Gateway vbs

```vbscript
' …\Startup\Hermes_Gateway.vbs
ws.Environment("Process")("VIRTUAL_ENV") = "…\hermes-agent\venv"
ws.Run "…\hermes-agent\venv\Scripts\pythonw.exe -m hermes_cli.main gateway run", 0, False
```

### 消费者 3：运行中的 MCP 子进程

```
PID 18272  python.exe  ← ExecutablePath 指向该 venv
PID 26988  python.exe
> 持有文件句柄 → Remove-Item 报 Access denied
```

## 三、解耦执行过程

### 步骤 1：为 LiteLLM 建独立 venv

```powershell
cd C:\Users\Administrator\.litellm
uv venv --python 3.13 .venv
uv pip install --python .venv\Scripts\python.exe "litellm[proxy]==1.90.0" prisma
# → 427.2 MB / 15,840 files（原 venv 2,015.8 MB）
```

**版本要与原环境对齐**（原为 `litellm-1.90.0` + `prisma-0.15.0`），避免行为漂移。

### 步骤 2：改写 start.ps1（4 处）

| 位置 | 原 | 现 |
|---|---|---|
| 证书路径 | 硬编码 `hermes-agent\venv\...cacert.pem` | `Join-Path $LiteLLMVenv "Lib\site-packages\certifi\cacert.pem"` |
| 新增解析块 | — | 解析 `$LiteLLMExe`，缺失时回退 PATH 并 `Write-Warning` |
| 检查 | `if (-not (Get-Command litellm ...))` | 改为打印已解析路径（解析块已做了检查） |
| 调用 ×2 | `litellm @args` / `(Get-Command litellm).Source` | `& $LiteLLMExe @args` / `-FilePath $LiteLLMExe` |

**要点**：把「检查 + 解析」合并为一个前置块，后续统一引用 `$LiteLLMExe`。
回退到 PATH 分支要**保留**，否则 venv 装坏时脚本直接死。

**语法验证**（改完必做）：

```powershell
$errs = $null
[System.Management.Automation.Language.Parser]::ParseFile("<脚本>", [ref]$null, [ref]$errs)
if ($errs.Count) { $errs | ForEach-Object { "L$($_.Extent.StartLineNumber): $($_.Message)" } } else { "语法无误" }
```

**端到端验证**：直接跑 `start.ps1`，确认 `服务就绪` + `/health/readiness` 返回 200 + `/v1/models` 列出全部模型（本次 13 个）。
⚠️ 前台跑 `start.ps1` 会因后台子进程持有管道而**超时（exit 124）**，这是正常现象 —— 以「服务就绪」日志 + 健康检查为验收依据，不要以命令退出码为准。

### 步骤 3：改造启动文件夹 vbs

用 `templates/dynamic-runtime-launcher.vbs` 替换硬编码版本，改为读 `current.json`。
**用 `cscript` 脱离宿主验证解析结果**，与 PowerShell 独立解析对照一致后才替换。

### 步骤 4：停进程 → 删除

```powershell
# 停掉占用（含子进程）
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match '<旧venv片段>' }
# → 逐个子进程先杀，再杀父
```

**删除结果**：

```
删除前: 3,196.7 MB / 104,019 files
✓ 完全删除，0.5 秒
```

## 四、踩到的坑

### 坑 1：`Access denied` 与「部分删除」

```
Remove-Item : Access to the path '…\venv\Scripts\python.exe' is denied.
```

`Remove-Item -Recurse` 是**尽力而为**：报错时已删的部分不回滚，目录可能只剩小体积残留。
本次第一次尝试后残留 **36.9 MB / 1,336 files**，处理完占用后二次删除 0.5 秒完成。

### 坑 2：进程名误报（重要）

```
PID 25044  hermes-agent-cn-desktop.exe   ← 名字含 "hermes-agent"
           ExecutablePath = C:\...\AppData\Local\Hermes Agent CN Desktop\hermes-agent-cn-desktop.exe
```

按 `Name -match 'hermes-agent'` 或 `CommandLine -match` 判断占用，会**误报「仍被占用」**。
**唯一权威判据是 `ExecutablePath`**：

```powershell
Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -like "*<待删目录>*" }
```

### 坑 3：长驻应用的配置是启动时快照（最隐蔽）

```
config.yaml 修改时间 : 19:45
Hermes 启动时间      : 19:05   ← 早于修改
```

改完 `config.yaml` 的 `mcp_servers.command` 指向新 venv 后，Hermes **仍用旧路径拉起 MCP**：

```
PID 18272  CommandLine: …\hermes-agent\venv\Scripts\python.exe …\doubao_server.py   ← 旧路径
```

**实验验证**：手动杀掉这两个子进程，观察 20 秒 —— Hermes **没有自动重启**（MCP 是按需启动的）。
所以「杀掉让它重载」是**无效策略**。

**处置**：删目录前必须让应用重载配置；可靠做法是**重启应用**。
若重启会中断当前会话，就在交付里**明确告知用户「需重启一次，否则下次启动 MCP 会失败」**。

**判据命令**：

```powershell
$cfgMtime = (Get-Item "<config.yaml>").LastWriteTime
$appStart = [DateTimeOffset]::FromUnixTimeMilliseconds(
    (Get-Content "<app>\desktop-owner.json" -Raw | ConvertFrom-Json).startedAtMs).LocalDateTime
"配置晚于启动: $($cfgMtime -gt $appStart)"      # True = 内存里是旧配置
```

> `desktop-owner.json` 位于 `…\cn.org.hermesagent.desktop\runtime\`，含 `startedAtMs`（epoch ms）与 `desktopPid`。

### 坑 4：改造 vbs 后不要忘记「解析结果必须与基准一致」

VBScript 手写 JSON 取值容易错位。**必须做 `cscript` 脱离验证 + PowerShell 对照**，
本次两者输出完全一致（含 `\\` → `\` 反转义）才投入使用。

## 五、最终成果

| 项 | 值 |
|---|---|
| 删除 | `hermes-agent` 3,196.7 MB |
| LiteLLM 新 venv | 427.2 MB（替代原 2,015.8 MB 中的 litellm 部分） |
| 网关验证 | HTTP 200 / 13 模型 / 无证书错误 / 进程链全在新 venv |
| 遗留待办 | **需重启桌面端使 `config.yaml` 生效** |

## 六、可复用的检查清单

```
□ 反向搜索引用（进程 + 配置文件 + 启动项 + 计划任务）
□ 识别所有消费者，逐一建独立环境或改写引用
□ 每个消费者的改动独立验证（语法 + 端到端）
□ 停掉占用进程（含子进程）
□ 用 ExecutablePath（非 Name/CommandLine）确认零占用
□ 删除，并处理「部分删除」残留
□ 检查长驻应用是否需重启才能加载新配置 → 写进交付说明
□ 清理自己的探针脚本（用精确路径，不用通配）
```
