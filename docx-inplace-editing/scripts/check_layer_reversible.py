#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分层修订稿的可逆性核验（stdlib + lxml，不需要 python-docx）。

用法：
  python check_layer_reversible.py 改前.docx 改后.docx --ids-file round_ids.json
  python check_layer_reversible.py 改前.docx 改后.docx --author lxj
  python check_layer_reversible.py 改前.docx 改后.docx --author lxj --ids 400,401 --out report.txt

三条判据（同作者多轮修订在途时，A 与 B 都要跑）：
  A 改后件按「本轮 id 集合」拒绝 == 改前件的可见文本   → 本轮可单独回退
  B 改前件与改后件各按「本作者」拒绝全部修订后逐段相等 → 本轮未扰动同作者既有层
  C 逐作者修订内容 Counter((author, ins|del, text)) 前后相等（本作者除外）
    → 没有把他人未接受的修订压平/改写

拒绝语义：被拒绝的 w:ins 内容消失；被拒绝的 w:del 文字复原；未被拒绝的他人修订按接受态
（ins 留、del 生效）。delText 能否复原要看**整条 ins/del 祖先链**——嵌套在「被拒绝的 ins」
内部的 del 不应复原；只判断最近一个修订祖先会得出假 FAIL。

退出码：0 全部 PASS／2 有 FAIL／1 用法或解析错误。stdout 只用 ASCII 标签（GBK 终端安全），
中文差异明细写 --out 的 UTF-8 文件。
"""
import argparse
import json
import sys
import zipfile
from collections import Counter

try:
    from lxml import etree
except ImportError:  # pragma: no cover
    print("NEED lxml: uv run --python 3.12 --with lxml python ...")
    sys.exit(1)

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def load(path):
    with zipfile.ZipFile(path) as z:
        return etree.fromstring(z.read("word/document.xml"))


def rev_chain(el):
    """返回该文本节点的全部 ins/del 祖先（由内到外）。"""
    out, p = [], el.getparent()
    while p is not None:
        if p.tag in (W + "ins", W + "del"):
            out.append(p)
        p = p.getparent()
    return out


def para_text(p, reject_ids=frozenset(), reject_author=None):
    """按「拒绝 reject_ids / reject_author 的修订，其余取接受态」抽取段落文本。"""
    def is_rej(n):
        if reject_author and n.get(W + "author") == reject_author:
            return True
        return n.get(W + "id") in reject_ids

    buf = []
    for el in p.iter():
        if el.tag not in (W + "t", W + "delText"):
            continue
        chain = rev_chain(el)
        if any(n.tag == W + "ins" and is_rej(n) for n in chain):
            continue                       # 拒绝插入 → 整块消失（含其内层 del）
        dels = [n for n in chain if n.tag == W + "del"]
        if dels and not any(is_rej(n) for n in dels):
            continue                       # 删除未被拒绝 → 按接受态不复原
        if el.tag == W + "delText" and not dels:
            continue
        buf.append(el.text or "")
    return "".join(buf)


def rev_counter(root, author):
    c = Counter()
    for tag in ("ins", "del"):
        for n in root.iter(W + tag):
            a = n.get(W + "author")
            if a == author:
                continue
            txt = "".join((e.text or "") for e in n.iter(
                W + ("t" if tag == "ins" else "delText")))
            c[(a, tag, txt)] += 1
    return c


def flatten_ids(obj):
    out = set()
    stack = [obj]
    while stack:
        o = stack.pop()
        if isinstance(o, bool):
            continue
        if isinstance(o, int):
            out.add(str(o))
        elif isinstance(o, str):
            if o.strip().isdigit():
                out.add(o.strip())
        elif isinstance(o, dict):
            stack.extend(o.values())
        elif isinstance(o, (list, tuple, set)):
            stack.extend(o)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--author", default=None, help="本作者署名（B/C 判据用）")
    ap.add_argument("--ids", default=None, help="本轮修订 id，逗号分隔")
    ap.add_argument("--ids-file", default=None, help="本轮 id 的 JSON（list/dict 递归取整数值）")
    ap.add_argument("--out", default=None, help="差异明细 UTF-8 文件")
    args = ap.parse_args()

    ids = set()
    if args.ids:
        ids |= {s.strip() for s in args.ids.split(",") if s.strip()}
    if args.ids_file:
        with open(args.ids_file, encoding="utf-8") as f:
            ids |= flatten_ids(json.load(f))
    if not ids and not args.author:
        print("USAGE: need --ids/--ids-file and/or --author")
        return 1

    rb, ra = load(args.before), load(args.after)
    pb, pa = list(rb.iter(W + "p")), list(ra.iter(W + "p"))
    detail = []
    fails = 0

    def cmp(label, xs, ys):
        nonlocal fails
        if len(xs) != len(ys):
            print("%s FAIL para-count %d vs %d" % (label, len(xs), len(ys)))
            detail.append("[%s] 段落数不同：%d vs %d" % (label, len(xs), len(ys)))
            fails += 1
            return
        bad = [i for i, (x, y) in enumerate(zip(xs, ys)) if x != y]
        print("%s %s (diff paras: %d)" % (label, "PASS" if not bad else "FAIL", len(bad)))
        for i in bad[:40]:
            detail.append("[%s] P%03d\n  X: %s\n  Y: %s" % (label, i, xs[i], ys[i]))
        if bad:
            fails += 1

    print("PARAS before=%d after=%d ids=%d" % (len(pb), len(pa), len(ids)))
    if ids:
        cmp("A reject-round-ids == before-visible",
            [para_text(p, ids) for p in pa],
            [para_text(p) for p in pb])
    if args.author:
        cmp("B reject-author equal before/after",
            [para_text(p, reject_author=args.author) for p in pb],
            [para_text(p, reject_author=args.author) for p in pa])
        cb, ca = rev_counter(rb, args.author), rev_counter(ra, args.author)
        same = cb == ca
        print("C other-author revisions untouched: %s (before=%d after=%d)" % (
            "PASS" if same else "FAIL", sum(cb.values()), sum(ca.values())))
        if not same:
            fails += 1
            for k in (cb - ca) | (ca - cb):
                detail.append("[C] 他人修订计数差 %r" % (k,))

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write("\n".join(detail) if detail else "ALL PASS\n")
        print("WROTE %s (%d lines)" % (args.out, len(detail)))
    print("RESULT %s" % ("PASS" if fails == 0 else "FAIL(%d)" % fails))
    return 0 if fails == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
