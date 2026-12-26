#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""抽取 docx 的修订痕迹与批注，输出「逐处增删对照 + 批注归属段落」。

为什么需要：read_file / python-docx 的 paragraph.text 抽的是**接受全部修订后的净稿**，
关键回改（倍数改回、扣除→没收）与尚未闭环的批注会全部隐身，据此审查必然漏项。

用法（零第三方依赖，stdlib only）：
    python scripts/dump_revisions.py <in.docx> <out.txt>
输出落 UTF-8 文件后用 read_file 读——中文别在 GBK 终端直接 print。

判读局限：标记/最终/原始三行只反映**文字**差异。整段删除的段标记写在 `w:pPr/w:rPr` 里、
不带 `w:t`，因而不出现在标记行，该段看起来像没变。头部计数用 `findall('.//w:ins')`，
**已含 pPr 内的段标记修订**——故「w:del 计数 > 标记行可见删除处数」即存在整段删除，
需要时单独查 `p.find('.//w:pPr/w:rPr/w:del')`。
"""
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def comment_texts(path):
    """{comment id: (author, date, text)}；无 comments.xml 返回空。"""
    try:
        raw = zipfile.ZipFile(path).read("word/comments.xml")
    except KeyError:
        return {}
    out = {}
    for c in ET.fromstring(raw).findall(W + "comment"):
        txt = "".join(t.text or "" for t in c.iter(W + "t"))
        out[c.get(W + "id")] = (c.get(W + "author") or "?", c.get(W + "date") or "", txt)
    return out


def render(p):
    """段落 → (带标记文本, 最终态, 原始态)。
    带标记：插入包 {+…+}、删除包 {-…-}；最终态=接受全部修订；原始态=拒绝全部修订。"""
    pm = {c: pr for pr in p.iter() for c in pr}
    marked, final, orig = [], [], []
    for el in p.iter():
        if el.tag not in (W + "t", W + "delText"):
            continue
        anc = []
        cur = el
        while cur is not None:
            if cur.tag == W + "ins":
                anc.append("I")
            if cur.tag == W + "del":
                anc.append("D")
            cur = pm.get(cur)
        txt = el.text or ""
        if "D" in anc:                      # 删除文字：只存在于原始态
            marked += "{-" + txt + "-}"
            orig.append(txt)
        elif "I" in anc:                    # 插入文字：只存在于最终态
            marked += "{+" + txt + "+}"
            final.append(txt)
        else:                               # 未改动
            marked += txt
            final.append(txt)
            orig.append(txt)
    return marked, "".join(final), "".join(orig)


def main(src, out):
    root = ET.fromstring(zipfile.ZipFile(src).read("word/document.xml"))
    cmap = comment_texts(src)
    body = root.find(W + "body")
    assert body is not None, "no w:body"

    lines, n_ins, n_del, n_par = [], 0, 0, 0
    for i, p in enumerate(body.iter(W + "p")):
        n_ins += len(p.findall(".//" + W + "ins"))
        n_del += len(p.findall(".//" + W + "del"))
        ids = [r.get(W + "id") for r in p.findall(".//" + W + "commentReference")]
        if (p.find(".//" + W + "ins") is None and p.find(".//" + W + "del") is None
                and not ids):
            continue
        n_par += 1
        marked, final, orig = render(p)
        lines.append(f"[{i}] 段落")
        lines.append(f"  标记: {marked.strip()}")
        lines.append(f"  最终: {final.strip()}")
        if orig.strip() != final.strip():
            lines.append(f"  原始: {orig.strip()}")
        for cid in ids:
            a, d, t = cmap.get(cid, ("?", "", "(comments.xml 无此 id)"))
            lines.append(f"  批注#{cid} @{a} {d}: {t}")
        lines.append("")

    unmatched = set(cmap) - {c for l in lines for c in re.findall(r"批注#(\d+)", l)}
    head = [f"FILE: {src}", f"w:ins={n_ins}  w:del={n_del}  含修订/批注段={n_par}  批注总数={len(cmap)}"]
    if unmatched:
        head.append(f"!! 未落到任何段落的批注 id: {sorted(unmatched)}")
    head.append("判读：净稿==最终态，即 read_file 看到的内容；关键差异一律看「标记」行。")
    head.append("=" * 70)

    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(head + lines) + "\n")
    print(f"WROTE {out}  ins={n_ins} del={n_del} paras={n_par} comments={len(cmap)}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("usage: dump_revisions.py <in.docx> <out.txt>")
    main(sys.argv[1], sys.argv[2])
