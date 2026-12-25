---
name: multi-agent-context-files
version: 1.0.0
author: sandorn
license: MIT
description: "Use when choosing AGENTS.md vs CLAUDE.md for agent setups."
tags: [agents, claude-code, hermes, project-context, agentic-setup]
---

# 多 Agent 项目上下文文件（AGENTS.md / CLAUDE.md）

为多个 AI agent（Hermes、VS Code Claude Code、Codex 等）配置项目级上下文时按本规则选文件。核心结论于 2026-10-22 在 Claude Code 2.1.308（Windows）实测验证，证据存 `references/loading-rules-evidence.md`。

## 核心规则

1. **一份 AGENTS.md 双端通吃**：Claude Code 2.x 原生自动加载项目 `AGENTS.md`（含子目录向上查找，实测）；Hermes 同样自动加载。
2. **严禁在已有 AGENTS.md 的项目里再建 CLAUDE.md**——两端都是 first-match-wins，不是叠加：
   - Claude Code：CLAUDE.md 与 AGENTS.md 并存时**只读 CLAUDE.md，AGENTS.md 被跳过**（实测）。
   - Hermes：`.hermes.md`/`HERMES.md` > `AGENTS.md` > `CLAUDE.md` > `.cursorrules`，命中即停。
   - 并存的真实效果 = 共享内容丢失、规则分叉。
3. **状态/日志类文件（如 PROJECT_STATE.md）两端都不会自动加载**：靠 AGENTS.md 顶部一行「进入先读 PROJECT_STATE.md」的指令驱动，该指针必须保留。
4. `claude --bare` 跳过全部项目上下文（连同 hooks/MCP/CLAUDE.md 发现）——验证上下文行为时禁用。

## 两端机制速查

| | Hermes | Claude Code 2.1.x |
|---|---|---|
| 优先级 | .hermes.md（向上到 git 根）> AGENTS.md（仅 cwd）> CLAUDE.md（仅 cwd）> .cursorrules | CLAUDE.md 体系优先；与 AGENTS.md 并存时 AGENTS.md 被跳过（实测） |
| 子目录启动 | 仅 .hermes.md 向上走；AGENTS.md 只认 cwd | AGENTS.md 实测可向上查到 |
| 全局层 | SOUL.md（$HERMES_HOME，身份） | ~/.claude/CLAUDE.md |
| 截断 | 单文件 20,000 字符 head+tail | 未见硬限 |
| 安全 | 内容过注入模式扫描，命中替换 [BLOCKED] | 无（注意内容来源） |

Claude Code 侧 CLAUDE.md 体系（文档依据）：全局 ~/.claude/CLAUDE.md → 项目 ./CLAUDE.md → .claude/CLAUDE.local.md；规则可拆 `.claude/rules/*.md`。

## 推荐项目结构（多 agent 共用一个目录）

- 根目录一个 `AGENTS.md`：稳定事实 + 硬规则（多为受保护文件，改动需用户逐次批准）。
- 动态状态拆到 `PROJECT_STATE.md`，AGENTS.md 只留指针，由 agent 每轮维护。
- 需要 Hermes 独有且跨子目录继承的规则 → 单独 `.hermes.md`，不塞 AGENTS.md。
- **不要**为「让 Claude 读到」而复制一份 CLAUDE.md——那是反效果。

## 验证方法：标记注入法

想知道某 CLI agent 实际注入了哪些上下文文件，做最小可观测实验，不要猜（本 skill 的规则全部由此法得出）：

1. 建临时目录，在候选文件（AGENTS.md / CLAUDE.md）里各写一个随机标记：`SECRET_MARKER_<NAME>=<随机值>`，并附「被问到时原样报出标记值」。
2. 探针：`claude -p '你被注入的项目上下文里有哪些 SECRET_MARKER？逐行列出；没有就答 NONE。不要用工具读文件。' --max-turns 1`。
3. 按报出的标记值判定加载了哪个文件；把工作目录换到子目录即可测向上查找。
4. 测完清理。`rm -rf` 报 Device or resource busy = 该目录仍是某进程的 cwd，先 cd 出去，删不掉就先删文件留空目录，句柄释放后自然可清（残留无害）。

## 双 agent 分工框架（Hermes 桌面 + VS Code Claude，本机工作方式）

- 代码开发/重构/修 bug/跑测试/审 diff → VS Code 里的 Claude（上下文就在编辑器）。
- 公文制度、文档排版、数据分析、定时任务、跨项目事务、离开电脑的自治任务 → Hermes（skills + cron + 记忆 + 网关投递）。
- 大代码任务可在 Hermes 派发：`claude -p '<任务>' --output-format stream-json --verbose --include-partial-messages --max-turns 10`，后台 + notify_on_complete，留存 session_id 供 `--resume` 续轮。
- 防冲突红线：同一文件同一时刻只一个 agent 写；并行改码让 Claude 进 `--worktree`；交接面放在 AGENTS.md/PROJECT_STATE/git 里，不靠口传；互不碰对方运行时（Claude 不碰 Hermes runtime/config，Hermes 不碰 VS Code 插件本体）。
