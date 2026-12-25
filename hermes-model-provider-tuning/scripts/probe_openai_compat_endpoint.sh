#!/usr/bin/env bash
# 通用 OpenAI 兼容端点探针：判「这把 key / 这个 model / 这个 base_url 能不能接进 Hermes」。
# 用法: bash probe_openai_compat_endpoint.sh <base_url> <api_key> [model]
#   base_url 写到协议根即可（脚本自己补 /models、/chat/completions）
# 输出 6 行判读；reasoning_effort=none 那一行若报 400，说明该端点只收 low/high/max
# （= 不能走 custom profile，必须用内置 profile，见 SKILL.md 四之四）。
set -u
BASE="${1:?用法: probe_openai_compat_endpoint.sh <base_url> <api_key> [model]}"
KEY="${2:?缺 api_key}"
MODEL="${3:-auto}"
BASE="${BASE%/}"
OUT="${TMPDIR:-/tmp}/hermes-endpoint-probe-$$"
mkdir -p "$OUT"
PY="${PY:-python}"

post() {  # $1=name  $2=json
  printf '%s' "$2" > "$OUT/$1.json"
  curl -s -o "$OUT/$1.out" -w '%{http_code}' --max-time 150 \
    "$BASE/chat/completions" \
    -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
    --data-binary @"$OUT/$1.json" > "$OUT/$1.code"
  verdict "$1.out" "$1"
}

verdict() {  # $1=resp file $2=label
  "$PY" - "$OUT/$1" "$OUT/${2}.code" "$2" <<'PY'
import json,sys
fr,cf,label=sys.argv[1],sys.argv[2],sys.argv[3]
code=open(cf).read().strip() if __import__('os').path.exists(cf) else '?'
raw=open(fr,encoding='utf-8',errors='replace').read()
try: d=json.loads(raw)
except Exception: print(f'{label:9s} HTTP={code} 非 JSON: {raw[:160]}'); raise SystemExit
if isinstance(d,dict) and d.get('error'):
    print(f'{label:9s} HTTP={code} ERROR {json.dumps(d["error"],ensure_ascii=False)[:220]}'); raise SystemExit
c=d['choices'][0]; m=c['message']; u=d.get('usage') or {}
rt=(u.get('completion_tokens_details') or {}).get('reasoning_tokens')
print(f'{label:9s} HTTP={code} model={d.get("model")} finish={c.get("finish_reason")} reasoning_tokens={rt} content={(m.get("content") or "")[:40]!r}')
if m.get('tool_calls'): print(f'          tool_calls={json.dumps(m["tool_calls"],ensure_ascii=False)[:220]}')
PY
}

printf '=== endpoint: %s  model: %s ===\n' "$BASE" "$MODEL"

# 1) 模型目录
curl -s --max-time 60 -o "$OUT/models.json" -w 'models    HTTP=%{http_code} ' \
  "$BASE/models" -H "Authorization: Bearer $KEY"
"$PY" - "$OUT/models.json" <<'PY'
import json,sys
raw=open(sys.argv[1],encoding='utf-8',errors='replace').read()
try: d=json.loads(raw)
except Exception: print('非 JSON:',raw[:160]); raise SystemExit
if isinstance(d,dict) and d.get('error'): print('ERROR',json.dumps(d['error'],ensure_ascii=False)[:200]); raise SystemExit
ids=[m.get('id') for m in d.get('data',[])]
print(f'n={len(ids)}')
print('          ',', '.join(x for x in ids if x)[:900])
PY

# 2) 基线（不传 reasoning_effort → 服务端默认）
post base "{\"model\":\"$MODEL\",\"messages\":[{\"role\":\"user\",\"content\":\"Answer with the single word: pong\"}],\"max_tokens\":120}"

# 3) reasoning_effort=none（很多国内套餐端点会 400）
post rnone "{\"model\":\"$MODEL\",\"reasoning_effort\":\"none\",\"messages\":[{\"role\":\"user\",\"content\":\"Answer with the single word: pong\"}],\"max_tokens\":120}"

# 4) reasoning_effort=low
post rlow "{\"model\":\"$MODEL\",\"reasoning_effort\":\"low\",\"messages\":[{\"role\":\"user\",\"content\":\"Answer with the single word: pong\"}],\"max_tokens\":120}"

# 5) 工具调用（Hermes 全功能依赖它）
post tools "{\"model\":\"$MODEL\",\"messages\":[{\"role\":\"user\",\"content\":\"Use the tool to get the weather in Beijing.\"}],\"max_tokens\":300,\"tools\":[{\"type\":\"function\",\"function\":{\"name\":\"get_weather\",\"description\":\"Get current weather for a city\",\"parameters\":{\"type\":\"object\",\"properties\":{\"city\":{\"type\":\"string\"}},\"required\":[\"city\"]}}}],\"tool_choice\":\"auto\"}"

# 6) 流式 SSE 首字
printf '%s' "{\"model\":\"$MODEL\",\"stream\":true,\"messages\":[{\"role\":\"user\",\"content\":\"say ok\"}],\"max_tokens\":32}" > "$OUT/stream.json"
curl -s --max-time 60 -o "$OUT/stream.txt" -w 'stream    HTTP=%{http_code} TTFB=%{time_starttransfer}s\n' \
  "$BASE/chat/completions" -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
  --data-binary @"$OUT/stream.json"
head -c 200 "$OUT/stream.txt"; echo

echo "=== 原始响应留档: $OUT ==="
