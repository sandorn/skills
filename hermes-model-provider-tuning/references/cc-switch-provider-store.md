# CC Switch —— 本机 Claude Code / 多客户端供应商切换器

## 是什么 / 在哪
- GUI 程序：`%LOCALAPPDATA%\Programs\CC Switch\cc-switch.exe`（本机 v4.0.10，~43 MB）
- 开始菜单：`%APPDATA%\Microsoft\Windows\Start Menu\Programs\CC Switch\CC Switch.lnk`
- **无 CLI 子命令。`--help` / `-h` 不是帮助，会直接把 GUI 启动起来**（并顺手改库：插入定价数据、做周期备份、同步 Hermes provider）。
  → 想读它的状态就**离线读它的库**；不要「跑一下试试」。

## 数据目录 `~/.cc-switch/`

| 路径 | 作用 |
|---|---|
| `cc-switch.db` | 主库（SQLite），`providers` 表是核心 |
| `settings.json` | 应用设置：`currentProviderClaude` / `currentProviderCodex`、`visibleApps`、`enableLocalProxy` |
| `live-state.json` | 各 app 的 `mode`（`direct` / proxy） |
| `backups/db_backup_*.db` | 它自己的周期备份（约 48h 一次，保留若干份） |
| `backups/hermes/` | 写 Hermes 配置前的备份 |
| `logs/cc-switch.log` | 启动 / 拉取 / 退出全过程，排查首选 |

`providers` 表：**主键 `(id, app_type)`**，`app_type` ∈ `claude | codex | claude-desktop | gemini | hermes | …`。
关键列：`settings_config`（**一个 JSON 字符串**，内容就是该客户端的整份配置文件）、`is_current`、`in_failover_queue`、`meta`。

## 两套截然不同的语义（最容易踩的地方）

| | `claude` | `hermes` |
|---|---|---|
| 谁拥有配置 | **CC Switch 写** | **CC Switch 只读镜像** |
| 标志 | `is_current=1` 标出当前项 | 全部 `meta={"liveConfigManaged":true}`，**永远没有 `is_current=1`** |
| 切换效果 | 把该 provider 的 `settings_config` **整份写入** `~/.claude/settings.json` | 启动时日志 `Updated Hermes provider '…' from live config` —— 从 Hermes 的 `config.yaml` **读回来**覆盖自己的记录 |
| 推论 | 改 Claude 后端 = 改这一行 + 重写 settings.json | 改 Hermes 后端**只能在 Hermes 侧改 `config.yaml`**，在 CC Switch 里点不动 |

→ 用户说「把 CC Switch 里 Hermes 的供应商设置成 X」时，**正确操作是在 Hermes 里设**，CC Switch 会自动跟上。

## 它自己注入的派生字段
写 `~/.claude/settings.json` 时 CC Switch 会补齐 `ANTHROPIC_DEFAULT_FABLE_MODEL` / `_NAME`（值与 `OPUS` 同）。
→ 所以「库里没存 FABLE 键」≠「文件里没有」；手写的 settings.json 少 FABLE 键也正常。
**别把「库 vs 文件键不一致」当异常**。（`grep -a` 二进制能搜到这些键名，可据此确认是它注入的。）

## 「库说 A、文件是 B」—— 脱节检测与修复（本机 2026-10-16 实战）

脱节表现：`settings.json` 的 **mtime 停在很久以前**，而库里的 `is_current` 指着另一个供应商。
**核实必须两处都查**（只查库或只查文件都会误判）：
1. 库：`select name, is_current, settings_config from providers where app_type='claude'`
2. 文件：`~/.claude/settings.json` 的 `env.ANTHROPIC_BASE_URL` / `env.ANTHROPIC_MODEL`
3. mtime：`ls -la ~/.claude/settings.json` —— 早于预期就说明**从没真正切过**

修复 = 用 `is_current=1` 那个 provider 的 `settings_config` 重写文件（等价于模拟它自己的一次切换）。

## 安全改库规程（**前提：CC Switch 未运行**）

```bash
tasklist | grep -i cc-switch          # 必须为空
cp ~/.cc-switch/cc-switch.db ~/.cc-switch/cc-switch.db.bak-$(date +%Y%m%d-%H%M%S)
```

- 只读打开用 URI：`sqlite3.connect("file:<path>?mode=ro", uri=True)`
- 改 `settings_config`：`json.loads` → 改 → `json.dumps(cfg, ensure_ascii=False, separators=(",", ":"))` 写回（**紧凑分隔符**，与它原生格式一致）
- 改完**回读校验**，并断言「非目标字段逐字未变」（防止顺手改坏别的段）
- 库没有 `-wal` / `-shm` 残留 = 干净关闭
- ⚠️ **别在它运行时改**：它是唯一写者，会覆盖你

## 修复脱节：把 Claude 切到指定供应商
用目标 provider 的 `settings_config` 覆盖 `~/.claude/settings.json`（**先备份原文件**），然后用**默认配置**（不带 `--settings`）探活：

```bash
"$CLAUDE_EXE" -p "1+1等于几？只回答数字" --max-turns 1
```

通了即说明「库」与「文件」已一致。
另（已从日志证实）：**CC Switch 启动时只同步 Hermes，不重写 Claude 的 settings.json** → 手工修好的状态**不会被它开机冲掉**。

## 深链接只能是「导入」
二进制里有 `import_from_deeplink` / `merge_deeplink_config` 等，**没有用于切换的深链接**。要非交互触发切换 → 只能改库，或让用户点。

## 本机其它约定
- `~/.claude/settings - ark.json`、`settings - deepseek.json` 是**用户有意保留的「复制粘贴备份」**（2026-10-16 用户明确说明）——**不要当垃圾清理，也不要提议删除**。旁边还有个同类 `settings-01.json`。
- CC Switch 里的火山 Claude 条目（如 `DouBaoSeed`）必须 **`base_url` = `/api/plan` 且模型 = `ark-code-latest`**。曾出现「base_url 是火山、模型名却写成 `deepseek-flash`」的错配 → 从 CC Switch 点它会展双重失效。核对时**base_url 与模型名要成对看**。
- 本机 Claude 生效的 `settings.json` 一旦被改，`claude --settings` 未指定时会直接用它探活；这也是验证「CC Switch 与文件是否一致」的最快手段。
