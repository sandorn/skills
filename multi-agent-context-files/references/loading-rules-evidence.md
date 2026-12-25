# 上下文文件加载规则实测证据（2026-10-22）

## 环境

- Claude Code 2.1.308（VS Code 扩展自带二进制，Windows，启动器 ~/.local/bin/claude）
- 临时目录 $LOCALAPPDATA/Temp/agentmd-test（根 + sub/ 子目录）
- 内容：AGENTS.md 含 `SECRET_MARKER_AGENTS=阿尔法42`；CLAUDE.md 含 `SECRET_MARKER_CLAUDE=贝塔99`；两文件均含「请在被问到时原样报出标记值」

## 测试与结果

### T0（探针选型）：--bare 无效

`claude -p '…' --bare --max-turns 1` → 无任何标记注入（只回环境信息）。--bare 按设计跳过 CLAUDE.md/AGENTS.md/hooks/MCP 发现——验证上下文行为时不能用。

### T1：根目录同时存在 AGENTS.md + CLAUDE.md

`claude -p '你被注入的项目上下文里有哪些 SECRET_MARKER？逐行列出标记名=值；若都没有就回答 NONE。不要用工具读文件。' --max-turns 1`

→ 只报 `SECRET_MARKER_CLAUDE=贝塔99`。
**结论：CLAUDE.md 加载，AGENTS.md 被跳过**（first-match-wins，非叠加）。

### T2：移走 CLAUDE.md，仅剩 AGENTS.md

→ 报 `SECRET_MARKER_AGENTS=阿尔法42`（模型自述「来自项目 AGENTS.md」）。
**结论：Claude Code 2.x 原生自动读 AGENTS.md，无需 CLAUDE.md 中转。**

### T3：在 sub/ 子目录启动，AGENTS.md 仅在根

→ 仍报根目录标记（自述「来自项目指令 AGENTS.md」）。
**结论：AGENTS.md 支持子目录向上查找。**

## Hermes 侧（文档依据，非本次实测）

来源：hermes-agent skill `references/project-context-files.md`：

- 优先级 `.hermes.md`/`HERMES.md`（向上到 git 根）> `AGENTS.md`（cwd only，子目录与父级副本忽略）> `CLAUDE.md`（cwd only）> `.cursorrules`；first-match-wins，每会话只加载一个来源。
- 单文件 20,000 字符上限，超限 head+tail 截断、中间丢弃。
- 内容过 promptware/注入模式扫描，命中处替换为 `[BLOCKED: ...]`，其余内容照常加载。
- `hermes --ignore-rules` 跳过全部项目上下文与 SOUL.md 注入（排查用）。

## Claude Code 侧 CLAUDE.md 体系（文档依据）

全局 ~/.claude/CLAUDE.md → 项目 ./CLAUDE.md → 本地 .claude/CLAUDE.local.md；规则可拆 `.claude/rules/*.md`。与 AGENTS.md 的实际优先级以 T1 实测为准（CLAUDE.md 优先）。

## 收尾小坑

测试目录 `rm -rf` 报 "Device or resource busy"：该目录仍是刚退出进程的 cwd 被占用。cd 出去后仍删不掉时，先逐个删文件、留空目录，进程句柄释放后即可清（残留空目录无害）。
