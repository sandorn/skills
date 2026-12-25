# 火山方舟 vs 阿里百炼 · 个人套餐对照（2026-10 官方口径核实）

## 火山方舟 · Agent Plan（个人版，AFP 计费）
| 档 | 价 | 月额度 AFP | 5h | 周 | 日 |
|---|---|---|---|---|---|
| Small | ¥40/月 | 20,000 | 2,000 | 7,000 | 10,000 |
| Medium | ¥200/月 | 100,000 | 10,000 | 35,000 | 50,000 |
| Large | ¥500/月 | 250,000 | 25,000 | 87,500 | 125,000 |
| Max | ¥1000/月 | 500,000 | 50,000 | 175,000 | 250,000 |

- 另有 **Coding Plan**（按**次数**：Lite ¥40≈1,200 次/5h；Pro ¥200≈6,000 次/5h），与 Agent Plan 是两条线，凭据/端点不可混用。
- **「49.9」= Medium / Coding Pro 的「首月」促销价**，不是 Small 的价；Small 目录价 **¥40**。Small 不支持视频生成。
- 端点：`https://ark.cn-beijing.volces.com/api/plan/v3`（OpenAI 兼容）；Agent Plan 与 Coding Plan 端点/Key 不可混用。
- 额度耗尽：**停在该周期，不自动扣钱**（硬顶）。支持客户端含 **Hermes Agent**。
- Auto 模式抵扣系数活动期 **0.5**（文档措辞倾向「固定 0.5」，非「底层系数×0.5」，未写死 → 需实测对账）。

## 阿里云百炼 · Token Plan 个人版（Credits 计费）
| 档 | 价 | 月 Credits | 5h | 7天 | Agent 并发 |
|---|---|---|---|---|---|
| Lite | ¥39/月 | 11,500 | 700 | 2,500 | 1–2 |
| Standard | ¥139/月 | 45,000 | 3,000 | 10,000 | 3–4 |
| Pro | ¥499/月 | 180,000 | 12,000 | 40,000 | 6–8 |

- 超额：**自动按 88 折继续计费**（软顶，会记账扣钱）。夜间 22:00 起 Qwen 旗舰 4 折。
- 旧「Coding Plan」(按次数, Pro ¥200, Lite 已停售) 与「Token Plan」是**两条不同产品**，别混。
- 模型：Qwen3.8-Max/Flash、DeepSeek-V4-Pro、GLM-5.2、Kimi-K3 等 18+，含图/视/语音 + 12 项 Harness。
- Hermes 接入（官方文档）：`model.provider custom`；Token Plan 个人版 base_url=`https://token-plan.cn-beijing.maas.aliyuncs.com/apps/anthropic`(Anthropic) 或 `.../compatible-mode/v1`(OpenAI)；Key 前缀 `sk-sp-`；**通用百炼 Key 不抵扣套餐额度**。

## 计费锚点（折算参考）
- Credits 锚点(qwen3.6-plus 官方示例)：输入 8,349 tok = 1.67 Credits → **≈200 Credits/百万输入**；输出 573 tok = 0.69 → **≈1,200/百万输出**。
- 一「重任务」(≈30 轮×30k 输入) ≈ 194 Credits ⇒ Lite ~59 个/月。
- 火山 Small 按 Auto 0.5：≈50 AFP/百万 tok ⇒ ~438 个重任务/月；固定 v4.1-flash(1.25 折扣): ≈125 ⇒ ~175 个/月。
- 火山 Small 走 Kimi-K3(系数 10×0.5) 时仅 ~44 个/月 ⇒ **Auto 路由导致用量波动极大**（44~440）。

## 一句话结论（给用户的建议骨架）
编程/长文档为主 → 火山 Agent Plan Small；公文/写作/多模态为主 → 阿里 Token Plan Lite；两者合计 ¥79 分工作用最省。数据涉密时两家都要先核隐私政策。
