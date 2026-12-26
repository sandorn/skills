# -*- coding: utf-8 -*-
"""把「整段改写」注入成真正的 Word 修订痕迹（w:ins / w:del），可接受/可拒绝。

python-docx 没有修订 API，蓝字 ≠ 修订；本脚本按字符级 diff 重建段落内容，
并在写盘前做双侧回环断言（拒绝态==原文、接受态==新文案），任一 FAIL 即不写文件。

用法：
    uv run --python 3.12 --with python-docx python scripts/inject_track_changes.py \
        稿.docx 新文案.json 输出.docx --author lxj [--date 2026-01-01T09:00:00Z] [--dry]

新文案.json 形状（键＝段落下标，0 基，字符串）：
    {"3": "第三段改写后的全文……", "4": "……"}
未列出的段落逐字不动（脚本会断言其前后完全一致）。

退出码：0 成功 / 1 校验失败或参数错误。
"""
import difflib
import json
import re
import sys
import zipfile
import datetime
from copy import deepcopy

from lxml import etree
from docx import Document

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML = "http://www.w3.org/XML/1998/namespace"
TERM = "。！？；"
MAX_EQ_MERGE = 2          # 并入相邻改动的 equal 片段长度上限（字）


def qn(tag):
    return "{%s}%s" % (W, tag)


def segments(old, new):
    """[(kind, old_part, new_part)]：把零碎的 equal 块并成连续改动块。

    合并一律在文本片段层做字符串相加——按索引区间合并时，连续两次合并会让起点
    回退，静默吃掉中间若干原文字。
    """
    ops = difflib.SequenceMatcher(a=old, b=new, autojunk=False).get_opcodes()
    segs = []
    for tag, i1, i2, j1, j2 in ops:
        a, b = old[i1:i2], new[j1:j2]
        segs.append(("equal", a, a) if tag == "equal" else ("change", a, b))
    changed = True
    while changed:
        changed = False
        for k in range(1, len(segs) - 1):
            kind, a, _b = segs[k]
            if (kind == "equal" and 0 < len(a) <= MAX_EQ_MERGE
                    and not any(c in TERM for c in a)
                    and segs[k - 1][0] == "change" and segs[k + 1][0] == "change"):
                p, n = segs[k - 1], segs[k + 1]
                segs[k - 1:k + 2] = [("change", p[1] + a + n[1], p[2] + a + n[2])]
                changed = True
                break
    return segs


def states(doc):
    """逐段 (拒绝态, 接受态)。不能用 paragraph.text——它不进 w:ins。"""
    out = []
    for para in doc.paragraphs:
        fin, orig = [], []
        for el in para._p.iter():
            if el.tag == qn("t"):
                anc = [a.tag for a in el.iterancestors()]
                if qn("del") not in anc:
                    fin.append(el.text or "")
                if qn("ins") not in anc:
                    orig.append(el.text or "")
            elif el.tag == qn("delText"):
                orig.append(el.text or "")
        out.append(("".join(orig), "".join(fin)))
    return out


def make_run(rpr_el, text, deltext=False):
    r = etree.Element(qn("r"))
    if rpr_el is not None:
        r.append(deepcopy(rpr_el))
    t = etree.SubElement(r, qn("delText") if deltext else qn("t"))
    t.set("{%s}space" % XML, "preserve")
    t.text = text
    return r


def wrap(tagname, child, rid, author, date):
    el = etree.Element(qn(tagname))
    el.set(qn("id"), str(rid))
    el.set(qn("author"), author)
    el.set(qn("date"), date)
    el.append(child)
    return el


def die(msg):
    print("FAIL: %s" % msg)
    sys.exit(1)


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if len(args) < 3:
        die("需要 <稿.docx> <新文案.json> <输出.docx>")
    src, jpath, out = args[0], args[1], args[2]
    author = "lxj"
    date = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for i, a in enumerate(argv):
        if a == "--author" and i + 1 < len(argv):
            author = argv[i + 1]
        elif a == "--date" and i + 1 < len(argv):
            date = argv[i + 1]
    dry = "--dry" in argv

    texts = {int(k): v for k, v in json.load(open(jpath, encoding="utf-8")).items()}
    doc = Document(src)
    npara = len(doc.paragraphs)
    base = states(doc)
    for k in texts:
        if not 0 <= k < npara:
            die("段下标 %d 越界（共 %d 段）" % (k, npara))

    ids = [0]
    for el in doc.element.iter():
        if el.tag in (qn("ins"), qn("del")):
            v = el.get(qn("id"))
            if v and v.isdigit():
                ids.append(int(v) + 1)
    nextid = max(max(ids), 1)

    n_ins = n_del = 0
    for idx in sorted(texts):
        new = texts[idx]
        para = doc.paragraphs[idx]
        pel = para._p
        old = "".join(t.text or "" for t in pel.iter(qn("t")))
        if old == new:
            print("P%02d 无变化，跳过" % idx)
            continue
        segs = segments(old, new)
        if "".join(s[1] for s in segs) != old or "".join(s[2] for s in segs) != new:
            die("P%02d 回环不等——合并逻辑有 bug，未写盘" % idx)
        runs = list(pel.findall(qn("r")))
        cmap = []                     # 每个可见字符 -> 所属源 run
        for r in runs:
            t = r.find(qn("t"))
            for _ in range(len((t.text or "") if t is not None else "")):
                cmap.append(r)
        if len(cmap) != len(old):
            die("P%02d 字符映射长度 %d/%d 不符（段内有 w:br/tab/域等非常规 run，"
                "请改用非破坏式片段手术）" % (idx, len(cmap), len(old)))
        for r in runs:
            pel.remove(r)
        pos = 0
        for kind, a, b in segs:
            if kind == "equal":
                pel.append(make_run(cmap[pos].find(qn("rPr")), a))
                pos += len(a)
                continue
            if a:
                pel.append(wrap("del", make_run(cmap[pos].find(qn("rPr")), a, True),
                                nextid, author, date))
                nextid += 1
                n_del += 1
                pos += len(a)
            if b:
                src_run = cmap[pos - 1] if pos > 0 else cmap[0]
                pel.append(wrap("ins", make_run(src_run.find(qn("rPr")), b),
                                nextid, author, date))
                nextid += 1
                n_ins += 1
        if pos != len(old):
            die("P%02d 原文未消费完 %d/%d，未写盘" % (idx, pos, len(old)))

    if dry:
        print("DRY RUN  ins=%d del=%d（未写盘）" % (n_ins, n_del))
        return 0
    doc.save(out)

    after = states(Document(out))
    bad = []
    for k, v in texts.items():
        if after[k][0] != base[k][0]:
            bad.append("P%02d 拒绝态 != 原文" % k)
        if after[k][1] != v:
            bad.append("P%02d 接受态 != 新文案" % k)
    for i in range(npara):
        if i not in texts and after[i] != base[i]:
            bad.append("P%02d 未列入却变了" % i)
    x = zipfile.ZipFile(out).read("word/document.xml").decode("utf-8")
    rid = re.findall(r'<w:(?:ins|del) w:id="(\d+)"', x)
    if len(rid) != len(set(rid)):
        bad.append("w:id 有重复")
    if zipfile.ZipFile(out).testzip() is not None:
        bad.append("zip 损坏")
    print("ins=%d del=%d 标记=%d 唯一id=%d 段落 %d->%d" % (
        n_ins, n_del, len(rid), len(set(rid)), len(base), len(after)))
    if bad:
        for b in bad:
            print("  !! " + b)
        return 1
    print("PASS -> %s（作者 %s）" % (out, author))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
