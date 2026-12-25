# 火山方舟 Agent Plan · AFP 抵扣规则与逐模型系数（官方文档核实）

## 公式
```
单次请求 AFP 消耗 =（输入 token × 输入抵扣系数 + 输出 token × 输出抵扣系数）/ 10,000
```
注意：公式**不区分 cache-hit**——缓存命中的输入也按全量系数计，第三方托管省下的缓存算力不会返还。（对比：DeepSeek 官方缓存命中输入约为未命中的 1/50。）

## 文本生成模型抵扣系数（输入系数 / 输出系数）
| 档位 | 模型 | 系数 |
|---|---|---|
| 极速 | doubao-seed-2.0-mini | 0.25 |
| 标准 | doubao-seed-2.0-lite / deepseek-v4-flash / glm-5.3-flash | 0.5 |
| 标准 | doubao-seed-2.1-lite | 0.5 |
| 进阶 | doubao-seed-2.1-turbo / doubao-seed-evolving / minimax-m3 | 2.5 |
| 进阶 | doubao-seed-2.1-pro | 2.5 |
| 进阶 | kimi-k2.7-code | 4.5 |
| 进阶 | **deepseek-v4.1-flash** | **2.5（限时 5 折 → 1.25，活动 2026-09-15~10-30）** |
| 进阶 | glm-5.3 | 4.5 |
| 进阶 | deepseek-v4-pro | 5.5 |
| 进阶 | kimi-k2.8-preview | 8（限时 6 折 → 4.8） |
| 进阶 | kimi-k3 | 10 |
| 向量化 | doubao-embedding-vision | 0.5 |

（系数差异达 20 倍：0.5 vs 10 —— 同样额度，模型选择决定用量天差地别。）

## 其它 Harness 系数
- 豆包搜索 5/次；专业数据集 12/次（科研学术 24/次）；Supabase 类按 CU/小时计元。
- 语音：doubao-seed-tts-2.0 = 1350/万字符；asr-2.0 = 450/小时。
- 图片：doubao-seedream-5.0-pro 输出 150 AFP/张（≤261 万像素）。

## deepseek-v4-1-flash（`deepseek-v4-1-flash-260910`）实测事实
- = DeepSeek 官方 **V4.1-Flash 快照(2026-09-10)**；规格 1024k 上下文 / 384k 最大输出 / 原生多模态视觉。
- 在 **Small/Medium/Large/Max 四档全支持**。
- 能力实测通过：工具调用(function calling)、JSON 输出、提示缓存、推理模式。
- **默认思考开**；`reasoning_effort:"none"` 可关（见 SKILL.md 第一节）。`max_tokens` 要给足（思考+正文共享额度，给少会 `finish_reason:length` 且正文为空）。
- `ark-code-latest`(Auto) 实测返回的 model 字段就是 `deepseek-v4-1-flash-260910` —— 即 Auto 此刻已在走该模型。
- 官方侧对照：DeepSeek 官方 API 并发 2500、缓存命中/未命中/输出分段计价、低谷半价（本次会话无官方 key，未做双侧 A/B）。
