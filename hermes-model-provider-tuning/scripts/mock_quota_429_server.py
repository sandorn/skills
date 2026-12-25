#!/usr/bin/env python3
"""
复刻「套餐额度耗尽」的 429 响应，用于在隔离的 HERMES_HOME 里验证 Hermes 主模型回退。

用途：验证 fallback_providers 真的会在主模型报容量错误时切换（而不是只信文档）。
报文与火山方舟 /api/plan/v3 的真实报错同形（本机 agent.log 2026-10-14 17:50 实证），
Hermes 会识别为 openai.RateLimitError -> 重试 agent.api_max_retries 次 -> 触发回退。

用法：
    python mock_quota_429_server.py [port]     # 默认 8899

配好后把临时 home 的主模型指过来：
    HERMES_HOME=<tmp> hermes config set model.base_url http://127.0.0.1:8899/v1
"""
import http.server
import json
import sys

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8899

# 字段与真实报文一致：code=AccountQuotaExceeded, type=TooManyRequests
BODY = json.dumps(
    {
        "error": {
            "code": "AccountQuotaExceeded",
            "message": (
                "You have exceeded the weekly usage quota. "
                "It will reset at 2026-10-19 00:00:00 +0800 CST. "
                "We recommend upgrading your plan for more quota, or waiting for the reset."
            ),
            "param": "",
            "type": "TooManyRequests",
        }
    },
    ensure_ascii=False,
).encode("utf-8")


class QuotaExhaustedHandler(http.server.BaseHTTPRequestHandler):
    def _send_429(self):
        self.send_response(429)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(BODY)))
        self.end_headers()
        self.wfile.write(BODY)

    # 任何方法（含 /v1/models 之类的 GET 探测）都回 429
    do_POST = _send_429
    do_GET = _send_429

    def log_message(self, *args):  # 静音，避免刷屏
        pass


if __name__ == "__main__":
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), QuotaExhaustedHandler)
    print(f"mock 429 (AccountQuotaExceeded) listening on 127.0.0.1:{PORT}", flush=True)
    srv.serve_forever()
