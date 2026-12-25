# 工具配置 SQLite 外科手术模式

适用：宿主工具把配置存 SQLite（cc-switch.db、state.db 等），需要精修某个嵌套 JSON/TOML 值而工具无 CLI 时的安全改法。每步都有验证点，任一步失败即停。

## 流程
1. **宿主未运行**：`Get-Process <宿主>` 计数为 0 才继续——运行中改库会被内存态覆盖。
2. **备份进工具自带 backups/ 目录**（不要放 Temp，防清理误删）：命名带时间戳与用途，如 `db_pre-codexclean-20261021_163412.db`，留作回滚。
3. **只读 dry-run**：先完整打印目标行/段及相邻段（TOML 段 = 从 `[header]` 到下一个 `[`），人工确认边界后再动手。
4. **事务更新**：定位 → 重建内容（断言兄弟段仍在、目标子串已消失）→ `UPDATE ... WHERE key=?` → `commit`。
5. **重开校验**：新连接跑 `PRAGMA integrity_check`（须返回 ok）、行数对比、内容断言（目标子串计数=0、关键兄弟段存在）。
6. **回滚副本保留**到确认宿主下次启动正常后再删。

## 坑
- 路径段匹配用小写化比较（`.Agents`/`.agents` 两种写法都可能出现）；TOML 键里的反斜杠是双写的。
- 删 TOML 段时保留前段结尾的空行，避免两个 `[section]` 粘连。
- 实例（2026-10-21）：cc-switch.db settings 表 `common_config_codex` 中删除指向已删 `~/.agents/skills` 的 `[projects.'…']` 段，3 行精准移除、4 个兄弟段与 `[windows]` 完整保留、integrity ok。
