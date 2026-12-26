# -*- coding: utf-8 -*-
"""
改动标示完整性审计：当前稿 vs 原件备份，逐段字符级 diff，
输出每处差异文本及其在当前稿中的颜色，判定是否全部为蓝字(0000FF)。

用法：改下面 CUR / OLD 两个路径，然后
    uv run --with python-docx python audit_blue_changes.py
结果写到 OUT(.txt)，再用 read_file 读（GBK 终端坑）。
"""
import difflib
from docx import Document

CUR = r"C:\path\to\当前稿.docx"
OLD = r"C:\path\to\历史版本备份\…_原件_YYYYMMDD备份.docx"
OUT = r"C:\path\to\_diff.txt"
BLUE = "0000FF"


def para_chars(p):
    """返回 (text, colors)：逐字符颜色（None=继承样式/黑）。"""
    text, colors = "", []
    for r in p.runs:
        c = r.font.color
        try:
            rgb = str(c.rgb) if (c is not None and c.type is not None and c.rgb is not None) else None
        except Exception:
            rgb = None
        for ch in r.text:
            text += ch
            colors.append(rgb)
    return text, colors


def main():
    cur, old = Document(CUR), Document(OLD)
    out = ["当前段落数: %d / 原件段落数: %d" % (len(cur.paragraphs), len(old.paragraphs))]
    changed, issues = [], []
    n = max(len(cur.paragraphs), len(old.paragraphs))
    for i in range(n):
        ct, cc = para_chars(cur.paragraphs[i]) if i < len(cur.paragraphs) else ("", [])
        ot, oc = para_chars(old.paragraphs[i]) if i < len(old.paragraphs) else ("", [])
        if ct == ot:
            continue
        sm = difflib.SequenceMatcher(None, ot, ct, autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                continue
            seg = ct[j1:j2]
            cols = set(cc[j1:j2]) if j2 > j1 else set()
            changed.append((i, tag, seg, cols))
            if j2 > j1 and cols != {BLUE}:
                issues.append((i, tag, seg, cols))

    out.append("\n===== 差异总数: %d 处 =====" % len(changed))
    for i, tag, seg, cols in changed:
        mark = "OK蓝" if cols == {BLUE} else ("删除" if not seg else "★非蓝")
        out.append("[段%d][%s][%s] %r 颜色=%s" % (i, tag, mark, seg[:80], cols))
    out.append("\n===== 非蓝差异（漏标，需处理）: %d 处 =====" % len(issues))
    for i, tag, seg, cols in issues:
        out.append("[段%d][%s] %r 颜色=%s" % (i, tag, seg, cols))

    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print("done ->", OUT)


if __name__ == "__main__":
    main()
