# state.db FTS 损坏 → 自动重建：2026-10 连续两轮实证

第 10 原则的原始证据底稿。全部为 2026-10-13 现场实读输出（`grep` 于 `hermes-home\logs\`）。

## 一、时间线（两轮）

| 时间 | 事件 |
|---|---|
| 2026-10-12 19:45:39 | `WARNING hermes_state: state.db: linked SQLite 3.50.4 is vulnerable to the WAL-reset corruption bug … is already in WAL mode` |
| 2026-10-12 19:45:55 | 产出 `backups\state-db-pre-fts-repair-20261012-194555.db`（**176,320,512 B**） |
| 2026-10-12 19:46:09 | ❌ `ERROR hermes_state: state.db repair skipped: a live writer still holds state.db; skipped schema surgery to avoid tearing b-tree pages under a concurrent writer. Stop the gateway (hermes gateway stop) and retry.` |
| 2026-10-12 19:46:40 | 降级告警：`using journal_mode=DELETE instead of enabling WAL` |
| 2026-10-12 19:48:17 | 又回到 `is already in WAL mode — leaving WAL in place` |
| 2026-10-12 19:46 | 产出 `backups\recovered-state-20261012.db`（**86,401,024 B**）+ `.recovery.json`（11,615 B）+ `.fts_rebuild.lock` + `.quarantine.lock` |
| **2026-10-13 08:26:51** | ✅ `WARNING hermes_state: state.db FTS indexes rebuilt in place (schema preserved): …\state.db.repair-scratch` |
| **2026-10-13 08:26:52** | ✅ `WARNING hermes_state: state.db repaired via 'rebuild_fts' and promoted transactionally: …\state.db` |
| 2026-10-13 08:26:36 | 隔离副本落地：`state.db.malformed-backup-20261013_082636`（**177,389,568 B**） |
| 2026-10-13 08:26:52 起 | 新 `state.db` 开始写入（修复后 179,933,184 B → 继续增长） |

**要点**：被活跃写入者挡住 ≠ 修复失败 —— 次日启动（无并发写入者时）自动重试并成功。**不需要用户手动 `hermes gateway stop`。**

## 二、硬盘上的产物（`AppData\Local\hermes\`）

```
state.db                                    179,933,184 B   ← 活跃库
state.db.malformed-backup-20261013_082636   177,389,568 B   ← 隔离副本（根目录，≈170 MB）
state.db.repair.lock                                  0 B   ← 修复锁，完成后未清
state.db-wal                                  4,478,472 B
state.db-shm                                     32,768 B
backups\state-db-pre-fts-repair-20261012-194555.db  176,320,512 B
backups\recovered-state-20261012.db                  86,401,024 B
backups\recovered-state-20261012.db.recovery.json        11,615 B
backups\recovered-state-20261012.db.fts_rebuild.lock          0 B
backups\recovered-state-20261012.db.quarantine.lock           0 B
```

可回收合计 ≈ **350 MB**（两份大 db）；`state.db.repair.lock` 可随手清。

## 三、同源问题：7 个库全部暴露于 SQLite 3.50.4 WAL-reset bug

`hermes doctor` 逐库列出（2026-10-13 实跑，每条一次/进程）：

```
⚠ SQLite 3.50.4 (WAL-reset bug) (run `hermes update`; fixed versions: 3.51.3+ / 3.50.7 / 3.44.6)
  → SQLite source id: 2025-07-30 19:33:53 4d8adfb30e03f9cf27f800a2c1ba…
⚠ state.db is in WAL mode (171.6 MB) (exposed to the WAL-reset bug until SQLite is upgraded)
⚠ cron/executions.db / projects.db / response_store.db / memory_store.db / verification_evidence.db / kanban.db 同
```

**关键**：本机运行时 `0.21.0-cn.18` **已是上游最新**（`Eynzof/Hermes-CN-Core` release `runtime-v0.21.0-cn.18`，published 2026-09-21），
**却仍带 SQLite 3.50.4** → 「已最新」与「仍暴露」并存，升级运行时并不能解决该 bug（当前无带 3.51.3+ 的 CN 运行时包）。

## 四、体检时顺带被 `du` 误导的一例

`du -sm` 对**正在增长的活跃 SQLite 文件**会报偏小值（本机 `du` 报 172 MB，`ls -la` 实为 179,933,184 B ≈ 171.6 MiB；
且两次 `ls` 之间文件还在涨）。**报体积以 `ls -la` 的字节数为准，或注明取样时刻。**

## 五、其他本轮实读到的体积项

| 对象 | 体积 | 判定 |
|---|---|---|
| `logs\mcp-stderr.log` | 61,455,085 B（59 MB） | 6 月至今的 MCP 启动横幅累积，**无轮转**，可直接删 |
| `runtime\downloads\0.21.0-cn.18.zip` | 252,851,017 B（241 MB） | 已解压的安装包缓存 |
| `runtime\versions\` | 仅 `0.21.0-cn.18`（547 MB） | 上一版 `0.19.0-cn.7` 已回收，`previousRuntimeVersion` 指向的目录不存在 |
| `auth.json` 与 `auth.json.corrupt` | 747 B / 747 B，MD5 **相同**（`b90c5307…`） | 重复文件，非凭据损坏 |
