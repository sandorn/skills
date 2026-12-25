#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""VBA .bas 静态校验：块结构配平 + 编码 + 残留关键字。注入前的低成本闸门。

用法:
    python check_bas.py <文件.bas>

要点：先剥离注释与字符串字面量再判块 —— 注释里出现 "MsgBox"、"End Sub" 会让朴素
计数误报（本机被版本头注释「去除全部阻塞式 MsgBox」打挂过）。
"""
import re
import sys


def strip_code(s):
    """去掉行尾注释和字符串内容，保留代码骨架用于关键字判断。"""
    out, inq = [], False
    for ch in s:
        if ch == '"':
            inq = not inq
            out.append(ch)
        elif not inq and ch == "'":
            break
        else:
            out.append(ch)
    return "".join(out)


PAIRS = {
    "Sub": (r"^\s*(Public |Private |Friend )?Sub\b", r"^\s*End Sub\b"),
    "Function": (r"^\s*(Public |Private |Friend )?Function\b", r"^\s*End Function\b"),
    "With": (r"^\s*With\b", r"^\s*End With\b"),
    "Select": (r"^\s*Select Case\b", r"^\s*End Select\b"),
    "For": (r"^\s*For\b", r"^\s*Next\b"),
    "Do": (r"^\s*Do\b", r"^\s*Loop\b"),
}


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    path = sys.argv[1]
    raw = open(path, "rb").read()
    has_bom = raw[:3] == b"\xef\xbb\xbf"
    crlf = raw.count(b"\r\n")
    lone_lf = raw.count(b"\n") - crlf
    print(f"字节 {len(raw)} | BOM {has_bom} | CRLF {crlf} | loneLF {lone_lf}")
    if has_bom:
        print("  提示: VBE AddFromString 用无 BOM UTF-8 更稳")

    text = raw.decode("utf-8-sig")
    lines = text.replace("\r\n", "\n").split("\n")

    code = []
    for ln, l in enumerate(lines, 1):
        c = strip_code(l).rstrip()
        if c.strip():
            code.append((ln, c))

    bad = []
    for name, (op, cl) in PAIRS.items():
        n_op = sum(1 for _, c in code if re.match(op, c))
        n_cl = sum(1 for _, c in code if re.match(cl, c))
        if n_op != n_cl:
            bad.append(name)
        flag = "OK" if n_op == n_cl else "!! 不配平"
        print(f"{name:9s} 开 {n_op:3d}  闭 {n_cl:3d}  {flag}")

    n_if = sum(1 for _, c in code if re.match(r"^If\b.*\bThen\s*$", c.strip()))
    n_endif = sum(1 for _, c in code if re.match(r"^End If\b", c.strip()))
    status = "OK" if n_if == n_endif else "!! 不配平"
    print(f"If(多行)  开 {n_if:3d}  闭 {n_endif:3d}  {status}")
    if n_if != n_endif:
        bad.append("If")

    # 残留检查：只看代码行（已剥离注释）
    checks = {
        "MsgBox": [c.strip() for _, c in code if "MsgBox" in c],
        "InputBox": [c.strip() for _, c in code if "InputBox" in c],
        "Stop": [c.strip() for _, c in code if re.match(r"^Stop\s*$", c.strip())],
        "双反斜杠 \\\\d": [c.strip() for _, c in code if "\\\\d" in c],
    }
    for k, v in checks.items():
        print(f"{k}: {'无' if not v else v[:3]}")

    print("\n=== 结论:", "全部通过" if not bad else f"存在问题 {bad}", "===")
    sys.exit(0 if not bad else 1)


if __name__ == "__main__":
    main()
