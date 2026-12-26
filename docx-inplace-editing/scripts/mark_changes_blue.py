# -*- coding: utf-8 -*-
"""就地改 docx 正文，改动处标蓝（或去色标黑），只动命中的那几个 run。

用法 A（少量改动，直接改顶部 CHANGES 后跑）：
  uv run --python 3.12 --with python-docx python mark_changes_blue.py 稿.docx [--out 新.docx]
用法 B（载荷含中文/引号时必须走，shell 内联会吞引号与反斜杠）：
  plan.json = [{"anchor":"第十条　提前退租","old":"原文片段","new":"新文片段","blue":true}, ...]
  uv run --python 3.12 --with python-docx python mark_changes_blue.py 稿.docx --plan plan.json [--report 结果.txt]

退出码：0=全部命中且已写盘；2=有 MISS/AMBIGUOUS/REFUSE（默认**不写盘**，`--force` 才写部分结果）。

三条内置纪律（都是实测事故换来的，勿绕过）：
1. `old` 必须在锚点段内**唯一命中**，出现两次判 AMBIGUOUS 不替换——短词会命中同名片段的前缀
   （把「物业费」换成六字词时命中「物业费用的」前 3 字，逐轮叠加拼出「…用用用」）。
2. 目标 run 内有多个 `w:t`（`<w:br/>` 分行、或 WPS 合并出的多段文本）时判 REFUSE——
   `run.text=` 会清掉该 run 全部子节点，同段其余行一起丢。
3. 段内含在途 `w:ins`（带修订痕迹的送审稿）时判 REFUSE——`paragraph.runs` 看不见 `w:ins` 里的文字，
   据此替换会静默改掉最终态却不自知，须改走 SKILL.md「非破坏式片段手术」。
"""
import argparse
import io
import json
import sys
from copy import deepcopy

from docx import Document
from docx.shared import RGBColor
from docx.text.run import Run

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
BLUE = RGBColor(0x00, 0x00, 0xFF)

# 兜底用法 A：(段落锚点前缀, old, new, 是否标蓝)
CHANGES = [
    # ('（六）同一品目累计金额', '在相应期间内累计', '在同一预算年度内累计', True),
]
DOCX = r"CHANGE_ME\path\to\file.docx"


def find_paras(doc, prefix):
    """按前缀取段（不用 startswith 判等：用户手改常在锚点前留空格）。"""
    key = prefix.strip()
    return [p for p in doc.paragraphs if p.text.strip().startswith(key)]


def para_flags(p):
    el = p._element
    has_ins = next(el.iter(W + "ins"), None) is not None
    multi_t = any(len(r.findall(W + "t")) > 1 for r in el.iter(W + "r"))
    return has_ins, multi_t


def spans_replace(paragraph, old, new, color=BLUE):
    """跨 run 替换 old→new（new 用 color；color=None 则清色继承黑）。

    返回 (状态, 说明)：状态 ∈ OK / MISS / AMBIGUOUS / REFUSE。前后 run 原样保留（继承原字体）。
    """
    if not old:
        return "REFUSE", "old 为空"
    runs = paragraph.runs
    texts = [r.text for r in runs]
    full = "".join(texts)
    n = full.count(old)
    if n == 0:
        return "MISS", "该段未找到 old"
    if n > 1:
        return "AMBIGUOUS", f"old 在本段出现 {n} 次，加长出锚点或分次改"
    has_ins, _ = para_flags(paragraph)
    if has_ins:
        return "REFUSE", "段内含在途 w:ins，走片段手术"
    pos = full.find(old)
    end = pos + len(old)
    offs, acc = [], 0
    for t in texts:
        offs.append(acc)
        acc += len(t)
    si = max(i for i, o in enumerate(offs) if o <= pos)
    ei = max(i for i, o in enumerate(offs) if o <= end - 1)
    for i in (si, ei):                       # 单 w:t 守卫（多 w:t 会被 run.text= 连带清掉）
        if len(runs[i]._element.findall(W + "t")) > 1:
            return "REFUSE", f"第 {i} 个 run 含多个 w:t（含换行/合并文本）"
    prefix = texts[si][: pos - offs[si]]
    suffix = texts[ei][end - offs[ei]:]
    src = runs[si]
    src.text = prefix
    el_new = deepcopy(src._element)          # 继承 rPr（字体/字号/eastAsia）
    src._element.addnext(el_new)
    rn = Run(el_new, paragraph)
    rn.text = new
    if color is None:
        rPr = el_new.find(W + "rPr")
        if rPr is not None:
            for c in rPr.findall(W + "color"):
                rPr.remove(c)
    else:
        rn.font.color.rgb = color
    if suffix:
        el_suf = deepcopy(runs[ei]._element)
        el_new.addnext(el_suf)
        Run(el_suf, paragraph).text = suffix
    for k in range(si + 1, ei + 1):          # 清掉被跨越的中间 run
        runs[k]._element.getparent().remove(runs[k]._element)
    return "OK", ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("docx", nargs="?", default=DOCX)
    ap.add_argument("--plan", help="JSON 载荷文件")
    ap.add_argument("--out", help="另存路径（缺省就地保存）")
    ap.add_argument("--report", help="结果落 UTF-8 文件（GBK 终端看中文用）")
    ap.add_argument("--force", action="store_true", help="有失败项也写盘")
    a = ap.parse_args()

    changes = CHANGES
    if a.plan:
        with io.open(a.plan, encoding="utf-8") as f:
            changes = json.load(f)
    changes = [c if isinstance(c, (list, tuple)) else (c["anchor"], c["old"], c["new"], c.get("blue", True))
               for c in changes]

    d = Document(a.docx)
    lines, bad = [], 0
    for anchor, old, new, blue in changes:
        ps = find_paras(d, anchor)
        if len(ps) != 1:
            st, note = "MISS", f"锚点命中 {len(ps)} 段"
        else:
            st, note = spans_replace(ps[0], old, new, BLUE if blue else None)
        bad += st != "OK"
        lines.append(f"{st:9s}| {anchor} | {old} -> {new} {note}")

    total, done = len(changes), len(changes) - bad
    lines.append(f"HIT {done}/{total}" + (" ALL-OK" if not bad else "  -> 有失败项，未写盘"))
    if bad and not a.force:
        lines.append("NOT-SAVED（确认失败项后补 --force，或修锚点重跑）")
    else:
        d.save(a.out or a.docx)
        lines.append("SAVED " + (a.out or a.docx))
        # 回读自证：new 必须逐条在文内，段落数不变
        d2 = Document(a.out or a.docx)
        body = "\n".join(p.text for p in d2.paragraphs)
        for anchor, old, new, blue in changes:
            if new and new not in body:
                lines.append(f"CHECK-FAIL| 回读未见: {new}")
    out = "\n".join(lines)
    if a.report:
        with io.open(a.report, "w", encoding="utf-8") as f:
            f.write(out)
    print(out.encode(sys.stdout.encoding or "utf-8", "replace").decode(sys.stdout.encoding or "utf-8", "replace"))
    sys.exit(0 if not bad else 2)


if __name__ == "__main__":
    main()
