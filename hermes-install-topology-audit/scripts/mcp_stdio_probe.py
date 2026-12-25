#!/usr/bin/env python3
"""MCP stdio 握手探针：验证 stdio MCP server 能否启动并响应 initialize。

用法:
    python mcp_stdio_probe.py <python.exe> <server.py> [server2.py ...]

输出: 每个 server 一行 OK/FAIL，含 serverInfo 与 capabilities。
退出码: 全部 OK=0，任一失败=1。纯标准库。

用途: MCP 迁移/换解释器/重新启用前后的最硬验证 —— 握手通过 = 解释器、依赖、
.env 读取、脚本本身全部协同正常。
"""
import json
import os
import subprocess
import sys

INIT = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2024-11-05",
        "capabilities": {},
        "clientInfo": {"name": "stdio-probe", "version": "1.0"},
    },
}


def probe(py: str, script: str, timeout: int = 15):
    """返回 (result_dict, None) 或 (None, 错误说明)。"""
    p = subprocess.Popen(
        [py, script],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=os.path.dirname(script) or ".",
    )
    try:
        out, err = p.communicate(json.dumps(INIT) + "\n", timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        return None, "timeout: server 存活但对 initialize 无响应"
    line = out.strip().splitlines()[0] if out.strip() else ""
    if not line:
        return None, "无 stdout; stderr=" + (err.strip()[:200] or "(空)")
    try:
        resp = json.loads(line)
    except json.JSONDecodeError as e:
        return None, f"首行非 JSON: {line[:120]} ({e})"
    if "error" in resp:
        return None, "jsonrpc error: " + json.dumps(resp["error"])[:200]
    return resp.get("result", {}), None


def main(argv):
    args = [a for a in argv if a not in ("--py", "--script")]
    if len(args) < 2:
        print(__doc__)
        return 2
    py, scripts = args[0], args[1:]
    fail = 0
    for script in scripts:
        r, e = probe(py, script)
        if e:
            print(f"FAIL  {script}\n      {e}")
            fail = 1
        else:
            info = r.get("serverInfo", {})
            caps = list(r.get("capabilities", {}).keys())
            print(f"OK    {script}  server={info.get('name')} v{info.get('version')} caps={caps}")
    return fail


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
