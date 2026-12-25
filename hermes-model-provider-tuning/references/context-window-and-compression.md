# 上下文窗口与压缩阈值 —— 火山 ark-code-latest 实况

> 2026-11-05 实测。用途：回答「窗口能不能调大」这类问题，避免把「模型硬顶」误当成「Hermes 保守设置」。

## 一、本机实况（实读）

| 项 | 值 | 来源 |
|---|---|---|
| `context_usage.max_context_tokens` | 256000 | 运行时接口 |
| `model.context_length` | **未设置**（`Config key not set`） | `hermes config get` |
| `compression.threshold` | 原 0.5 → 改 0.7 | `config.yaml` |
| `compression.target_ratio` | 0.2 | `config.yaml` |
| 有效可用窗口（改前） | 128,000 | 0.5 × 256000 |
| 有效可用窗口（改后） | 179,200 | 0.7 × 256000 |

## 二、火山 Coding Plan 逐模型窗口（官方文档口径）

`ark-code-latest`：
```json
"ark-code-latest": { "limit": { "context": 256000, "output": 32000 } }
```

1M 档（同套餐可选，切换后须 3–5 分钟生效）：

| Model Name | context | output |
|---|---|---|
| `doubao-seed-evolving` | 1024000 | 262144 |
| `doubao-seed-2.1-pro` | 1024000 | 262144 |
| `doubao-seed-2.1-lite` | 1024000 | 256000 |
| `doubao-seed-2.0-mini` | 256000 | 128000 |
| `ark-code-latest` | 256000 | 32000 |

出处（两份文档给同一个数，可交叉印证）：
- `https://ark.volcengine.com/docs/82379/2277825`（OpenCode 接入）
- `https://ark.volcengine.com/region:cn-beijing/docs/ark/coding-plan-personal-ai-zcode?lang=zh`（ZCode 接入）

## 三、取值路径的坑（按可靠性排序）

1. **`hermes config get model.context_length`** —— 最快判据：未设置 = 用的是模型硬顶。
2. **火山官方接入文档** —— 唯一权威的数值来源。
3. `$HERMES_HOME/cache/model_catalog.json` —— ❌ 只有 `{id, description}`，**无窗口字段**。
4. `_internal/agent/models_dev_snapshot.json` —— ❌ 无 volcengine/ark provider（只有 `moark`，且给的是 GLM/MiniMax 的 204800）。
5. `grep` 运行时 exe —— ❌ PyInstaller 压缩，`grep -c 256000` = 0，不能反证不存在。
6. 前端 JS（`_internal/hermes_cli/web_dist/assets/*.js`）—— ✅ 可确认**字段名**是 `context_window`（ModelsPage 只做展示 `Nk(context_window) + ' ctx'`），但值来自后端 API，不含常量。

## 四、压缩阈值的安全区间

- `0.5` = 默认，保守，一半窗口闲置。
- `0.7` = 本机现行值，推荐上限附近。
- `≥0.9` 不推荐：压缩触发太晚，当前轮的**工具输出（terminal 大段输出、读文件）**会把总量顶过硬顶 → `400`。
- 另有两个相关键可用于精调：`compression.threshold_tokens`（绝对值，null = 用比例）、`compression.protect_last_n`（默认 20，最近 N 条消息受保护）。

## 五、改完怎么验

```bash
cd "$LOCALAPPDATA/hermes"
./bin/hermes.cmd config get compression.threshold   # 期望 0.7
./bin/hermes.cmd config get compression             # 看整段
./bin/hermes.cmd config get model.default           # 期望 ark-code-latest（验 YAML 未损坏）
```
改后 `context_usage` 的 `threshold_tokens` 会在**新会话**里反映新值（旧会话沿用启动快照）。
