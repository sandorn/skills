# Claude 档位辨析、真身核查与 CLI 二进制取证法

> 2026-10-16 本机实测整理。回答「Claude 有哪些区分 / Hermes 能调哪个 Claude / 本机跑的 Claude Code 到底是什么」这类问题时用。

## 0. 一句话框架

「Claude」在 Hermes 语境下有三个正交维度，混在一起讲必然答错：

1. **模型档位**（Opus / Sonnet / Haiku / Fable·Mythos）—— 质量与价格分层
2. **接入与计费形态**（订阅 OAuth / 按量 API key / usage credits）—— 决定你能不能连
3. **产品形态**（claude.ai 网页桌面 / Claude Code CLI / VS Code 扩展 / Anthropic API）—— 决定谁来发起请求

「Hermes 能调哪个」要对**两条互不相干的路**分别回答（见 §3）。

## 1. Claude 档位（从本机 CLI 二进制挖出，非记忆）

`claude.exe` 内置模型目录的展示名与定位。注意 `Opus 4.7 / 4.8` 已归入 `overflow` 段、描述里带 `Legacy`。

| 层级 | 展示名 | 内部 id | 备注 |
|---|---|---|---|
| Mythos 级（**高于 Opus**） | Fable 5 / Fable 5.1 | `claude-fable-5` / `claude-fable-5-1` | Claude 5 家族；付费墙 `Fable 5 requires usage credits` |
| Mythos 级 | Claude Mythos 5.1 | `claude-mythos-5` / `claude-mythos-preview` | 内部判定 `isNonCustomMythosModel` |
| Opus（旗舰·Legacy） | Opus 4.8 / Opus 4.7 | `claude-opus-4-8` / `claude-opus-4-7` | `description: "Opus 4.8 · Legacy"` |
| Sonnet（主力均衡） | Sonnet 4.6 / Sonnet 4.5 | `claude-sonnet-4-6` / `claude-sonnet-4-5-20250929` | |
| Haiku（轻量快） | Haiku 4.5 | `claude-haiku-4-5-20251001` | 也是 Hermes `anthropic` profile 的 `default_aux_model` |

二进制里的权威原文（可直接引述，比外部文档可靠、也不需要联网）：

> This iteration of Claude is Claude Fable 5, the first model in Anthropic's new **Claude 5 family** and part of a new **Mythos-class model tier that sits above Claude Opus** in capability.

> This iteration of Claude is Claude Fable 5.1, the newest model in Anthropic's Claude 5 family and part of the Mythos-class model tier that sits above Claude Opus in capability.

旁证：`~/.claude.json` 顶层有 `unpinOpus47LaunchEffort` / `unpinOpus48LaunchEffort` / `unpinFable5LaunchEffort`、`sonnet1m45MigrationComplete`，与上表吻合。

### 闭源原生 CLI 二进制取证法（通用，值得复用）

CLI 会把内置模型目录的字符串编进可执行文件，`grep -a` 直接挖，不必联网也不依赖任何文档站（本次 `web_search` / `web_extract` / firecrawl 全部不可用时正是靠这招拿到的权威口径）：

```bash
E="<claude.exe 绝对路径>"
# 模型 id
 grep -aoE 'claude-(opus|sonnet|haiku)-[0-9][0-9a-z.\[\]-]*' "$E" | sort -u
grep -aoE '(fable|mythos)[a-z0-9.-]*'              "$E" | sort -u
# 展示名（人看的 label）
grep -aoE 'Opus 4\.[0-9]|Sonnet 4\.[0-9]|Haiku 4\.[0-9]|Fable 5[0-9.]*' "$E" | sort -u
# 描述文案（判档位归属，最关键）
grep -aoE '.{0,60}(Fable 5|Mythos).{0,140}' "$E" | sort -u
# 第三方模型名的正规映射机制
grep -aoE 'behavesAs|modelPicker|modelOverrides' "$E" | sort -u
```

要点：
- **`grep -a` 必加**（二进制），模式用单引号，`sort -u` 去重。
- 先用「id 模式」定位，再用「展示名模式」拿 label，最后用「`.{0,N}<关键词>.{0,M}`」抽上下文——**上下文那一步才是判档位归属的钥匙**（只挖到 `claude-fable-5` 是不知道它高于 Opus 的）。
- 260MB 二进制上跑 grep 是秒级，不用担心性能。
- `modelOverrides` / `behavesAs` 就是 CLI 自己提示的「把未知第三方模型名映射到已知模型」的正规做法；遇到 `isn't described by this version's model catalog` 时按它走。

## 2. 本机 Claude Code CLI 的实际落点（Windows）

- **不在 PATH**（`which claude` 为空、`cmd //c "where claude"` 为空）。
- CLI 由 **VS Code 扩展自带**（原生二进制，非 npm 全局包）：
  ```
  ~/.vscode/extensions/anthropic.claude-code-2.1.296-win32-x64/resources/native-binary/claude.exe
  ```
  → 通用 glob：`~/.vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude.exe`（本机 v2.1.296，约 260 MB）。
- 佐证：`~/.claude.json` 的 `installMethod: "global"`、`numStartups: 35`；`$LOCALAPPDATA/claude-cli-nodejs/Cache/` 下有历史 MCP 日志；VS Code 侧 `globalStorage/anthropic.claude-code/`。
- Hermes 的 `claude-code` skill（**内置，只读**）前提写的是 `npm install -g @anthropic-ai/claude-code` + `claude` 在 PATH —— **在本机不成立**。用绝对路径调用即可，别因此判定「没装」。

## 3. Hermes 侧的两条 Claude 通路

### 路 A：Hermes 模型层（内置 `anthropic` provider）

定义：`_internal/plugins/model-providers/anthropic/__init__.py`（**内置行，非 custom profile**）。

| 字段 | 值 |
|---|---|
| `aliases` | `("claude", "claude-oauth", "claude-code")` |
| `api_mode` | `anthropic_messages` |
| `base_url` | `https://api.anthropic.com` |
| `auth_type` | `api_key`（用 `x-api-key` 头 + `anthropic-version`）|
| `env_vars` | `ANTHROPIC_API_KEY`、`ANTHROPIC_TOKEN`、`CLAUDE_CODE_OAUTH_TOKEN` |
| `default_aux_model` | `claude-haiku-4-5-20251001` |

**最有价值的一点**：它认 `CLAUDE_CODE_OAUTH_TOKEN` → 用户有 Claude 订阅（Pro / Max / Team / Enterprise）时，可把 Claude Code 的 OAuth token 直接喂给 Hermes 模型层，**不必另买 API key**。

本机状态：`providers:` 无 anthropic 段、`.env` 无 `ANTHROPIC_*`、`cmdkey /list` 无 Claude/Anthropic 条目 → **未启用**；`desktop.models.provider_order` 里的 `anthropic`（第 33 位）只是无凭据的内置行，看得见、连不上。

**只读枚举「Hermes 认为可选」的模型**：`config.yaml` 的 `model_catalog.url`：

```bash
curl -s --max-time 25 "https://desktop.hermesagent.org.cn/api/model-catalog.json" -o mc.json
# 顶层：{version, updated_at, metadata, providers}
```

- **无需任何 key**。本机实测只含 `openrouter` / `nous` 两个 provider，`updated_at` 2026-06-04（偏旧，**没有 Claude 5 系**），其中 Claude 条目为 `anthropic/claude-opus-4.8`、`claude-opus-4.8-fast`、`claude-sonnet-4.6`、`claude-haiku-4.5`。
- 它是「目录」不是「你已配好」——别把它当成可调用清单。

### 路 B：Claude Code CLI（外部 agent 外壳）

Hermes 经 terminal 拉起 `claude.exe`（内置 skill `claude-code` 的做法：`-p` 打印模式 + `--output-format stream-json`）。**重点：这条路调的「Claude」后端未必是 Anthropic。**

本机 `~/.claude/settings*.json` 的 `env` 块用 `ANTHROPIC_BASE_URL` + `ANTHROPIC_AUTH_TOKEN` 覆盖，把「Claude」指向第三方 Anthropic 兼容端点：

| 配置文件 | `ANTHROPIC_BASE_URL` | 模型 |
|---|---|---|
| `settings.json` / `settings - ark.json` | `https://ark.cn-beijing.volces.com/api/plan` | `ark-code-latest` |
| `settings - deepseek.json` | `https://api.deepseek.com/anthropic` | `deepseek-flash` |

各档位别名（`ANTHROPIC_DEFAULT_{OPUS,SONNET,HAIKU,FABLE}_MODEL` 及 `*_MODEL_NAME`）也被统一改写成同一个模型。

**查真身三步**：
1. `claude auth status`（JSON：`loggedIn` / `authMethod` / `apiProvider` / `configDirectory`）
2. 读 settings 的 `env` 块 → 看 `ANTHROPIC_BASE_URL` / `ANTHROPIC_MODEL`
3. 查官方账号凭据是否存在：`~/.claude/.credentials.json`、`~/.claude.json` 里的 `oauthAccount` / `subscriptionType`、`cmdkey /list | grep -i claude`

本机三者结论一致：**没有 Anthropic 官方账号凭据**，实际请求走 settings 里的第三方 token。`auth status` 自报 `loggedIn: true / authMethod: oauth_token / apiProvider: firstParty` 是默认口径，**不能据此认定「登录了官方」**——以缺凭据文件的实据为准。

## 4. 换后端 / 探活配方（只读，别动用户配置）

```bash
E="$HOME/.vscode/extensions/anthropic.claude-code-2.1.296-win32-x64/resources/native-binary/claude.exe"
timeout 90 "$E" --settings "$HOME/.claude/settings - deepseek.json" -p "只回答四个字：连通正常" --max-turns 1
```

- `--settings <file>` **逐次切换后端**，不动全局配置 —— 天然满足「未经明确指令不改配置」的红线。
- `-p` 打印模式跳过 workspace trust / 权限弹窗，最适合自动化；`--max-turns 1` 防跑飞。
- **务必套 `timeout`**：后端不通时是**挂住不返回**（不是快速报错），不套 timeout 会白等满 200s。

### 读输出时的两个坑

1. **`[claude-code:unrecognized_model] {"model":"<第三方名>","query_source":"sdk"}` 不是失败信号。**
   2026-10-16 实测：DeepSeek 那条**带着这条警告照样 3.4 秒返回正文、退出码 0**。真正的失败形态是**报完这条之后挂住、无任何返回**（本机火山那条 `timeout 60` 与 `timeout 90` 两次均无响应）。
   → 判定标准是**有没有正文返回**，不是有没有这条警告。也不要把单次不通上升成「某家端点不能用」的结论，那是端点/路径协议层面的待排查项。
   同批还会打印：`"<名字>" isn't described by this version's model catalog; ... map it with behavesAs on a modelPicker row (or modelOverrides ...)` —— 这是提示怎么把未知模型名映射进 CLI 的目录，不影响可用性。

2. **`Permission allow rule (…): Write(**) is not matched by file permission checks — only Edit(path) rules are. Use Edit(**) instead`**
   无害规则写法噪音（`Write(**)` 本来就不参与文件权限检查），别当成配置损坏。

## 5. 回答这类问题的建议结构

用户问「Claude 有哪些区分 / Hermes 能调哪个」时，按 §0 的三维度 + §3 的两条路给**表格化**答案（本用户偏好对比表），并明确点出：

- Hermes 模型层是否已启用 → 没启用就说清「能力上支持、当前未配置」以及配什么（`ANTHROPIC_API_KEY` 或 `CLAUDE_CODE_OAUTH_TOKEN`）
- Claude Code CLI 这条路通不通 → 给**实测证据**（耗时 + 退出码 + 返回内容），不要只给推断
- **「跑着 Claude Code」≠「用着 Claude 模型」** 这句必须点明，否则用户会误判自己已经在用官方 Claude
