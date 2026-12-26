# -*- coding: utf-8 -*-
"""Run 级版式普查：接手用户手改稿时，用数字判定版式异常是谁引入的。

三方对照跑（现稿 / 本轮改前备份 / 参照母本），输出每个角色的 run 数与加粗率、
东亚字体分布、颜色分布（含标蓝 run 清单）。输出全 ASCII 标签，避开 GBK 终端乱码。

用法：
  uv run --with python-docx python format_census.py A.docx [B.docx C.docx ...]
判读：母本 BODY bold=0% 而现稿 BODY bold>0% ⇒ 加粗是手改/粘贴引入，非本轮脚本引入；
     本轮新增段沿用同段 rPr，会继承该异常——只报告，给三选一处置，不擅自重刷全篇。
     BLUE 清单即本轮标蓝范围，应与预期改动数一致（多出的说明误染，缺失说明漏标）。
"""
import re
import sys
from collections import Counter
from docx import Document
from docx.oxml.ns import qn


def rpr_get(run, tag, attr=None):
    rp = run._element.find(qn('w:rPr'))
    if rp is None:
        return None
    if tag == 'w:b':
        e = rp.find(qn('w:b'))
        return e is not None and e.get(qn('w:val')) not in ('0', 'false', 'none')
    if tag == 'w:color':
        e = rp.find(qn('w:color'))
        return (e.get(qn('w:val')) or '').upper() if e is not None else None
    if tag == 'w:sz':
        e = rp.find(qn('w:sz'))
        return e.get(qn('w:val')) if e is not None else None
    e = rp.find(qn('w:rFonts'))
    return e.get(qn('w:eastAsia')) if e is not None else None


def role(text, in_table=False):
    t = text.strip()
    if in_table:
        return 'TABLE'
    if re.match(r'^第[一二三四五六七八九十]+[章篇部分]', t):
        return 'CHAPTER'
    if re.match(r'^第[一二三四五六七八九十百]+条', t):
        return 'CLAUSE_HEAD' if len(t) <= 24 else 'CLAUSE_BODY'
    if re.match(r'^（[一二三四五六七八九十]+）', t):
        return 'ITEM'
    return 'BODY'


def census(path, tag, blue_list=False):
    d = Document(path)
    st = {}

    def feed(run, rl):
        if not run.text.strip():
            return
        s = st.setdefault(rl, {'runs': 0, 'bold': 0, 'ea': Counter(), 'sz': Counter(), 'color': Counter()})
        s['runs'] += 1
        s['bold'] += bool(rpr_get(run, 'w:b'))
        s['ea'][str(rpr_get(run, 'w:rFonts'))] += 1
        s['sz'][str(rpr_get(run, 'w:sz'))] += 1
        col = rpr_get(run, 'w:color')
        s['color'][col or 'inherit'] += 1
        if blue_list and col == '0000FF':
            print("  BLUE [%s] %s" % (rl, run.text[:70]))

    for p in d.paragraphs:
        rl = role(p.text)
        for r in p.runs:
            feed(r, rl)
    for t in d.tables:
        for row in t.rows:
            for c in row.cells:
                for p in c.paragraphs:
                    for r in p.runs:
                        feed(r, 'TABLE')
    print("== %s  %s" % (tag, path.split('/')[-1]))
    for rl in ('TITLE', 'CHAPTER', 'CLAUSE_HEAD', 'CLAUSE_BODY', 'ITEM', 'BODY', 'TABLE'):
        s = st.get(rl)
        if not s:
            continue
        pct = 100.0 * s['bold'] / max(1, s['runs'])
        print("  %-12s runs=%-4d bold=%-4d %5.1f%%  ea=%s sz=%s color=%s" % (
            rl, s['runs'], s['bold'], pct,
            s['ea'].most_common(2), s['sz'].most_common(2), s['color'].most_common(3)))
    return st


if __name__ == '__main__':
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        raise SystemExit(2)
    res = [census(p, 'FILE%d' % (i + 1), blue_list=(i == 0)) for i, p in enumerate(args)]
    if len(args) >= 2:
        print("== BOLD RATE MATRIX (role x file)")
        print("  %-13s %s" % ("role", " ".join("FILE%d" % (i + 1) for i in range(len(args)))))
        for rl in ('CHAPTER', 'CLAUSE_HEAD', 'CLAUSE_BODY', 'ITEM', 'BODY', 'TABLE'):
            row = []
            for st in res:
                s = st.get(rl)
                row.append("   ----" if not s else "%5.1f%%" % (100.0 * s['bold'] / max(1, s['runs'])))
            print("  %-13s %s" % (rl, " ".join(row)))
