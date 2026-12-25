# 2026-10-13 执行实录：doctor --fix 与 719.5 MB 清理

本篇是第 11 原则（`doctor --fix` 会重置用户值）与「清理执行阶段」的原始证据底稿。

## 一、执行前的状态

| 项 | 值 |
|---|---|
| 运行时 | `0.21.0-cn.18`（上游最新） |
| 桌面壳 | `0.9.0`（上游最新） |
| `_config_version` | 30 |
| `hermes-home` 总体积 | 746 MB |
| C 盘 | 235G/267G 已用（89%，剩 32 GB） |

前置动作：`cp config.yaml config.yaml.bak-pre-doctorfix-20261013-0830`（16016 B）。

## 二、`doctor --fix` 的实际改动（完整 diff）

```diff
388c388
<   max_iterations: 50
---
>   max_iterations: 250
391c391
<   max_concurrent_children: 3
---
>   max_concurrent_children: 10
395d394
<   max_async_children: 3
643c642
< _config_version: 30
---
> _config_version: 39
707a707,728
> # ── Fallback Model ──（一大段被注释掉的模板，未启用）
```

**判读**：只有 `_config_version` 与删 `max_async_children` 属「迁移」；
`max_iterations`（50→250）与 `max_concurrent_children`（3→10）是**重置为用户未设过的默认值**，
后者正是用户此前有意收紧的并发上限。**跑 `--fix` 前不备份 + 不 diff，这两项就被无声吞掉。**

`--fix` 输出结尾：`Fixed 1 issue(s).`；复跑 `doctor` 后：`All checks passed! 🎉`，
且 `✓ Config version up to date (v39)` / `✓ No deprecated config keys or env vars`。

## 三、清理清单与逐项释放量

删前双校验：① 进程引用检索（按文件名 + `ExecutablePath`）→ 目标均无持有；
② 数据行数比对 —— 活跃 `state.db` **14237 messages / 159 sessions** > 隔离副本 **14183 / 158**（修复无数据损失）。

| 对象 | 释放 | 方式 |
|---|---|---|
| `backups\state-db-pre-fts-repair-20261012-194555.db` | 168.2 MB | 改名→删 |
| `backups\recovered-state-20261012.db` | 82.4 MB | 改名→删 |
| `state.db.malformed-backup-20261013_082636` | 169.2 MB | 改名→删 |
| `runtime\downloads\0.21.0-cn.18.zip` | 241.1 MB | 改名→删 |
| `backups\recovered-state-*.{lock,recovery.json}` ×3 | 0 MB | 改名→删 |
| `logs\mcp-stderr.log` | 58.6 MB | **截断**（见下） |
| `auth.json.corrupt` | 0 MB | 改名→删 |
| **合计** | **719.5 MB** | |

结果：`hermes-home` **746 MB → 328 MB**；C 盘 89% → 88%。

## 四、`mcp-stderr.log` 的截断法（本机实证）

持有者：4 个 `node.exe`（运行时自带 `node\node.exe`，是 firecrawl/context7 MCP 的进程链）。

```
直接改名删: Rename-Item 失败 → The process cannot access the file because it is being used by another process.
截断法:     [System.IO.File]::Open($p,'Open','Write','ReadWrite').SetLength(0)  → OK，文件保留、0 字节
```

MCP 子进程未受任何影响，清理后仍正常存活。

## 五、孤儿 sidecar 清理

删掉 `state.db.malformed-backup-20261013_082636` 后，留下一对无主 sidecar：

```
state.db.malformed-backup-20261013_082636-shm   32,768 B
state.db.malformed-backup-20261013_082636-wal        0 B
state.db.repair.lock                                 0 B
```

清理后 `state.db*` 只剩活跃三件套：`state.db`(181 MB) / `state.db-shm` / `state.db-wal`。

## 六、PowerShell 累加器陷阱（本机实测报错）

```
InvalidOperation: Method invocation failed because [System.Object[]] does not contain a method named 'op_Addition'.
  foreach ($p in $p1) { $total += (Kill-Item $p) }
```

根因：`Kill-Item` 内部先调 `W`（`Write-Output`）再 `return $mb` → 返回值被日志行污染成数组。
**关键判读：这是「累计」失败而非「删除」失败** —— 复查输出显示 8 项全部 `已清除`，删除动作本身成功，只是总额显示为 0 MB。

## 七、上游状态（P0 无解的依据）

- `GET /repos/Eynzof/Hermes-CN-Core/releases` 最新 tag 仍为 `runtime-v0.21.0-cn.18`（2026-09-21）。
- **issue #181**「[Bug] 内嵌 SQLite 3.50.4 存在 WAL-Reset 数据损坏漏洞，建议升级至 3.50.7+」
  state=open、comments=0、created_at=2026-09-15；正文含「`0.19.0-cn.7` 与 `0.20.0-cn.9` 的 `sqlite3.dll` 字节完全相同，升级未含修复」
  与「CN 版 `hermes update` 不可用，日志给的修复指引无法执行」。
- 结论：**P0 在 2026-10-13 时点无法通过升级解决**；兜底只能靠 journal_mode=DELETE 降级（需用户授权，有读性能代价）。

## 八、收尾验证

| 项 | 结果 |
|---|---|
| 桌面壳 PID 17024 / 运行时 PID 28784 | 存活 |
| `127.0.0.1:9120` LISTENING | 正常 |
| `state.db` | 14237 消息 / 159 会话 |
| firecrawl / context7 MCP | 未被日志清理打断 |
| `doctor` | `All checks passed! 🎉` |
| 探针脚本 | 4 个 `_tmp_*` 已清 |
