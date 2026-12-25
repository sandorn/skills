# 主模型回退的端到端验证（隔离环境）

## 为什么要这么做
官方文档只声明“会回退”；主模型的**真实失败报文形状**（尤其国内套餐的 429）必须实测确认。
做法是**完全不碰正式配置**：另起一个临时 `HERMES_HOME`，把主模型指向一个总是返回真实报文形状的本地端点，跑一轮 chat，看它是否切到备用模型。

本机 2026-10-15 按此配方跑通（Windows git-bash）。

## 分步配方

```bash
H="$LOCALAPPDATA/hermes/bin/hermes.cmd"
T="$LOCALAPPDATA/Temp/fb_test/home"

# 1) 造隔离 home。⚠️ 必须复制正式 config.yaml，否则全新 home 会进 onboarding 向导卡住
mkdir -p "$T"
cp "$LOCALAPPDATA/hermes/config.yaml" "$T/config.yaml"
cp "$LOCALAPPDATA/hermes/.env"        "$T/.env"

# 2) 起 429 模拟端点（脚本在本 skill 的 scripts/ 下），后台运行
python "<skill_dir>/scripts/mock_quota_429_server.py" 8899

# 3) 把临时 home 的主模型指向它（CLI 尊重 HERMES_HOME，已实测）
HERMES_HOME="$T" "$H" config set model.provider custom            --force
HERMES_HOME="$T" "$H" config set model.base_url http://127.0.0.1:8899/v1 --force
HERMES_HOME="$T" "$H" config set model.default  test-fake-model   --force
HERMES_HOME="$T" "$H" config set model.api_key  sk-dummy          --force

# 4) 确认模拟端点活着（应回 HTTP=429 + AccountQuotaExceeded）
curl -s -w " HTTP=%{http_code}\n" -X POST http://127.0.0.1:8899/v1/chat/completions -d '{}'

# 5) 跑一轮
HERMES_HOME="$T" "$H" chat -q "Reply with exactly: FALLBACK-OK"
```

## 成功标志（原文照抄）

```
⚠️ Model fallback: test-fake-model via custom unavailable (rate limit); using deepseek-v4-flash via deepseek.
 FALLBACK-OK
```

即「回退提示出现」＋「备用模型正常出结果」。整轮约 12–19s（3 次重试退避 ≈3.6s ＋ 备用调用）。

失败的样子是：只打印 `API call failed after 3 retries ... HTTP 429 ...`，没有 fallback 提示，回合以 error 收场。

## 预期内的“假失败”（不要误判）

- `⚠ Auxiliary title generation failed: HTTP 400: This response_format type is unavailable now`
  —— 回退链上的 DeepSeek 对 `response_format: json_object` 有硬限制（要求 prompt 里出现 "json"）。属辅助任务问题，**不代表回退失败**。
- 若换成别的备用 provider，先单独 `curl` 直连它、用**同一个 model 名**拿一次 200，再跑本配方；否则分不清是回退没触发还是备用本身不可用。

## 清理

```bash
# 杀掉模拟端点进程（kill 对应 pid），然后：
rm -rf "$LOCALAPPDATA/Temp/fb_test"
```

## 这套隔离环境还能用来验证什么
- **删 `providers.<name>` 段是否安全**：回退条目写的是 `provider: deepseek`，靠该段解析 base_url/key/models。把“删掉该段”的配置放进临时 home 跑一轮，能确认模型名是否仍可解析，再决定要不要动正式配置。
- **换备用模型名**（如 `deepseek-v4-pro`）是否可用。
- **`agent.api_max_retries` 调小后回退是否更快**（回退窗口期每轮都要先白跑重试）。
