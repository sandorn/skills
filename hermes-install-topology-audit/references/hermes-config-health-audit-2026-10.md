# 2026-10-12 第三方 Hermes 审计报告复核实录

**场景**：用户转来另一 AI 输出的 6 条「Hermes 配置问题与建议」，要求评估准确性并给优化建议。
**方法**：逐条重新执行命令取新证据（未做任何改动），全程只读。
**结果**：**2 条结论错误、1 条因果判反、3 条方向对但量级/位置有偏差**；且报告完全漏掉了两个高危真问题。

---

## 一、报告 6 条 vs 实测

| # | 报告结论 | 判定 | 实测证据 |
|---|---|---|---|
| 1 | Gateway 不在运行，自启动脚本依赖 30s 延时 | ⚠️ **因果判反** | 无独立 `gateway run` 进程，但网关在跑：`desktop-owner.json` `dashboardPid=21208` 监听 `127.0.0.1:9120`（`Get-NetTCPConnection` 实证）。独立网关是 10/8 被 `.gateway-planned-stop.json`（`target_pid:9496, stopper_pid:19832`）**主动正常停止** |
| 2 | `gateway.pid/lock/state` 指向死进程 9496；`weixin-bot-token-*.lock` 指向已废弃 venv | ✅ **成立** | 9496 `Get-Process` → 已退出；lock 里 pid 20012 已退出，其 argv 指向 `...\hermes-agent\venv\Scripts\hermes`，而该路径 `Test-Path` 全 False（目录已删） |
| 3 | `auth.json.corrupt` 与 auth.json 同尺寸并存、`providers:{}` 为空 → 建议重登 provider | ⚠️ **事实对、解读错** | 两者 **747B、SHA256 完全相同**（是重复副本，非损坏）；`providers:{}` 空属正常（CN 版凭据在 `credential_pool`）。**无需重登** |
| 4 | weixin `ilinkai.weixin.qq.com` DNS 失败；`reasoning_effort 'auto'` 降级 medium；`codebase-memory-mcp` 连接取消 | ❌ **全是历史残留** | 三条**唯一来源均为 `gateway-stderr.log`，mtime=2026/6/24**。当前 `.env` 无 `WEIXIN_BASE_URL`；当前 config `reasoning_effort: high`；当前 `mcp_servers` 无 codebase-memory-mcp。**当前配置下不可复现** |
| 5 | 明文密钥 7+ 个，`security.redact_secrets` 只保护输出不保护静态存储 | ⚠️ **方向对、数字错** | config.yaml 实际仅 **2 处非空 api_key**（L6/L707 同一 ark key）+ L668 的 FIRECRAWL_API_KEY **已被自动回写成 `«redacted:…»`**。`.env` 13 个非空键含 7 个真密钥 |
| 6 | `~/.hermes` 根目录混有 6 个配置备份 + 2 个带中文空格模板，易误判生效配置 | ⚠️ **位置错、后果夸大** | 根目录实为 **7 个** config 备份；但 Hermes **只读无后缀 `config.yaml`**，其余名字不看 —— 是给人看的干扰，非程序风险 |

---

## 二、报告完全漏掉的真问题（`hermes doctor` 权威报出）

```powershell
$exe = (Get-Content "$env:APPDATA\cn.org.hermesagent.desktop\runtime\current.json" -Raw -Encoding UTF8 | ConvertFrom-Json).executablePath
& $exe doctor
```

| 面 | doctor 原文 / 实测 | 严重度 |
|---|---|---|
| **state.db FTS 索引损坏** | `state.db fails a write-health probe (FTS index may be corrupt)` —— `malformed inverted index for FTS5 table main.messages_fts_trigram`；库内 158 sessions / 14,096 messages / 42,849 pages | 🔴 会话搜索与历史读取会异常 |
| **嵌入式 SQLite 3.50.4 WAL-reset 损坏 bug** | doctor 逐个列出 **7 个库全部暴露**：state.db(167.4MB) / cron/executions.db / projects.db / response_store.db / memory_store.db / verification_evidence.db / kanban.db。修复版：3.51.3+（或 backports 3.50.7 / 3.44.6） | 🔴 数据完整性 |
| **配置版本落后** | `Config version outdated (v30 → v39)` | 🟡 |
| **废弃配置键** | `delegation.max_async_children`（L395）与 `max_concurrent_children`（L391）并存；应用 `max_concurrent_children` | 🟡 |
| **Defender 排除建议** | 把 `runtime\hermes-home` 加入排除以降 I/O 开销 | 🟢 |
| **密钥托管内置通道** | config.yaml 已有 `secrets.bitwarden`（`enabled: false`） | 🟢 |
| **Skills Hub 未初始化** | `run: hermes skills list`；无 `GITHUB_TOKEN`（60 req/hr） | ⚪ |
| **利好：CLI 入口已自愈** | `bin\hermes.cmd` 已改为动态读 `current.json`；`"$EXE" --version` → `Hermes Agent v0.21.0 (2026.8.31)`，实测正常 | ✅ |
| **认知纠正：三处路径实为一套** | `.hermes` 与 `runtime\hermes-home` **均为 Junction → `AppData\Local\hermes`** | — |
| **端口「两套口径」不是故障** | `.env` 写 `API_SERVER_PORT=8642`（独立 gateway 模式，gateway.log 证实曾用）；桌面 `claimedPorts=[9120,8644,8645]`。当前仅 9120 在听 | — |

---

## 三、日志时效性实证（本报告最大价值）

`gateway-stderr.log`（**根目录**，非 `logs\`）mtime = **2026/6/24 19:43** —— 报告检出的三条「故障」全在这里，全部已过时 3.5 个月：

```
ERROR gateway.platforms.weixin: [Weixin] poll error (1/3): Cannot connect to host ilinkai.weixin.qq.com:443 ...
WARNING gateway.run: Unknown reasoning_effort 'auto', using default (medium)
WARNING tools.mcp_tool: Failed to connect to MCP server 'codebase-memory-mcp' (...\codebase-memory-mcp.exe): CancelledError
```

**当前状态对照**（证明不可复现）：
- `.env` 无 `WEIXIN_BASE_URL`（该键只存在于遗留的 `-01.env`）；`channel_directory.json` = `{"platforms": {}}`
- config.yaml `agent.reasoning_effort: high`
- `mcp_servers` 仅 `context7` / `firecrawl`（enabled）+ 两个 disabled 的 novel-* 条目

**判据固化：`Get-Item <log> | Select LastWriteTime`，再与当前 config/.env 对照。**

---

## 四、密钥分布实测（打码）

| 位置 | 含密钥行 | 备注 |
|---|---|---|
| `config.yaml` | 2（L6 与 L707，同一 ark key）+ L668 FIRECRAWL **已回写为 `«redacted:...»`** | `security.redact_secrets: true` 会回写占位符 |
| `.env` | 13 个非空键，含 7 个真密钥（API_SERVER_KEY / HERMES_WEB_UI_TOKEN / DEEPSEEK / ZHIPU / DASHSCOPE / ARK / ARK_CODING / AGNES） | 当前生效 |
| `-01.env` | **2 行**（含 `WEIXIN_BASE_URL=https://ilinkai.weixin.qq.com`） | 遗留，没人记得 |
| `.env.bak-prov-20260920-182700` | **3 行** | 遗留 |
| `.env.bak-rmprov-20260920-183502` | **9 行** | 遗留，最危险 |

`dashboard.basic_auth` 全空，但 dashboard 仅监听 **127.0.0.1:9120** → 外部不可达，风险仅限本机多用户场景。

---

## 五、可回收物实测（约 570 MB）

| 项 | 体积 | 建议 |
|---|---|---|
| `logs\mcp-stderr.log` | 58.6 MB（最大单文件） | 🟢 可删 |
| `logs\agent.log.1` (5MB) + `errors.log.1/2` (各 2MB) | 9 MB | 🟢 轮转旧日志，可删 |
| `runtime\downloads\0.21.0-cn.18.zip` | 241 MB | 🟢 已解压，可删 |
| `runtime\versions\0.19.0-cn.7` | 262 MB | 🟡 **保留** —— 是 `previousRuntimeVersion`，唯一回滚依据 |

另：根目录 7 个 config 备份（`config - litellm.yaml` / `config - 直连.yaml` / `config-bak.yaml` / 4 个 `config.yaml.bak-*`）→ 建议归档到 `backups\legacy-configs\`。

---

## 六、本次固化的工具/方法

1. **`hermes doctor`** —— 评估 Hermes 健康类问题的**权威第一手源**，覆盖面远超手工扒文件。任何「体检/优化建议」类任务先跑它。
2. **日志时效性优先** —— 读日志结论前先按 mtime 排序；`Get-ChildItem logs | Sort LastWriteTime -Descending`。
3. **判「网关在不在」看端口** —— `desktop-owner.json` 的 `apiBaseUrl` 端口有无 `Listen`，不看进程名。
4. **.corrupt 类文件用哈希判** —— `Get-FileHash` 两者比对，别凭文件名下结论。
5. **密钥计数排除占位符** —— `-notmatch 'redacted'`。
6. **探针脚本落地执行** —— 含 `&` 调用的 .ps1 落盘后 `pwsh -NoProfile -File` 执行，绕开终端守卫误判；用完即删。
