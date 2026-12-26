#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""章条式制度/长文 docx 机检（只读）。适用于任何新建或改版后的第X章/第X条稿件。

用法：
  uv run --python 3.12 --with python-docx python verify_zhangtiao.py 稿件.docx \\
      [--keys 130,2096.57] [--source 源文档.docx]
退出码：0 = 无 FAIL；1 = 有 FAIL（WARN 不阻断）。
"""
import argparse
import re
import sys
import zipfile

from docx import Document
from docx.oxml.ns import qn

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
CN = '零一二三四五六七八九十'


def cn2int(s):
    """中文数字 1-99 → int。"""
    m = {a: i for i, a in enumerate(CN)}
    if s == '十':
        return 10
    if len(s) == 1:
        return m[s]
    if s.startswith('十'):
        return 10 + m[s[1]]
    if s.endswith('十'):
        return m[s[0]] * 10
    a, b = s.split('十')
    return m[a] * 10 + (m[b] if b else 0)


fails, warns = [], []


def fail(msg):
    fails.append(msg)
    print('FAIL  ' + msg)


def warn(msg):
    warns.append(msg)
    print('WARN  ' + msg)


def ok(msg):
    print('  ok  ' + msg)


def fonts_of(p):
    ea, sz, bold = set(), set(), set()
    for r in p.runs:
        if not r.text.strip():
            continue
        rp = r._element.find(qn('w:rPr'))
        f = rp.find(qn('w:rFonts')) if rp is not None else None
        z = rp.find(qn('w:sz')) if rp is not None else None
        ea.add(f.get(qn('w:eastAsia')) if f is not None else None)
        sz.add(z.get(qn('w:val')) if z is not None else None)
        bold.add(bool(r.bold))
    return (','.join(sorted(str(x) for x in ea)),
            ','.join(sorted(str(x) for x in sz)),
            ','.join(sorted(str(x) for x in bold)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('docx')
    ap.add_argument('--keys', default='', help='必须出现的数值/字符串，逗号分隔')
    ap.add_argument('--source', default='', help='图片来源文档，用于比对图片显示比例')
    a = ap.parse_args()

    d = Document(a.docx)
    texts = [p.text.strip() for p in d.paragraphs]
    full = '\n'.join(texts)
    print('== %s：段落 %d，表格 %d，正文去空白 %d 字'
          % (a.docx, len(texts), len(d.tables), len(re.sub(r'\s', '', full))))

    # 1 条号连续、无重复
    nums = [cn2int(m.group(1)) for m in re.finditer(r'^第([一二三四五六七八九十]+)条', full, re.M)]
    if not nums:
        warn('未抽到「第X条」，确认是否章条式')
    else:
        gaps = [i for i in range(1, max(nums) + 1) if i not in nums]
        dup = sorted({n for n in nums if nums.count(n) > 1})
        if gaps:
            fail('条号缺号 %s' % gaps)
        if dup:
            fail('条号重复 %s' % dup)
        if not gaps and not dup:
            ok('条号连续 1..%d（共 %d 条）' % (max(nums), len(nums)))
    chs = [t for t in texts if re.match(r'^第[一二三四五六七八九十]+章', t)]
    ordn = [cn2int(re.match(r'^第([一二三四五六七八九十]+)章', t).group(1)) for t in chs]
    if not ordn:
        warn('未抽到「第X章」，确认是否章条式')
    elif ordn != list(range(1, len(ordn) + 1)):
        fail('章序不连续：%s' % ordn)
    else:
        ok('章序连续 1..%d' % len(ordn))

    # 2 附件自洽
    heads = {m.group(1) for t in texts for m in [re.match(r'^附件([一二三四五六七八九十])[ 　]', t)] if m}
    refs = set(re.findall(r'附件([一二三四五六七八九十])', full))
    for r in sorted(refs - heads, key=cn2int):
        fail('正文引致附件%s，但无该附件标题段' % r)
    for r in sorted(heads - refs, key=cn2int):
        warn('附件%s 有标题但正文未引致' % r)
    if not (refs - heads):
        ok('附件引致与标题对号：%s' % sorted(heads | refs, key=cn2int))

    # 3 表格：纵向合并真伪 + 每行单元格数
    for ti, t in enumerate(d.tables):
        rows = t._tbl.tr_lst
        ncols = len(t.columns)
        for ci in range(ncols):
            seq = []
            for tr in rows:
                tcs = tr.findall(qn('w:tc'))
                if len(tcs) != ncols:
                    break
                tcpr = tcs[ci].find(qn('w:tcPr'))
                vm = tcpr.find(qn('w:vMerge')) if tcpr is not None else None
                seq.append('R' if vm is not None and vm.get(qn('w:val')) == 'restart'
                           else ('c' if vm is not None else '-'))
            s = ''.join(seq)
            if 'R' not in s and 'c' not in s:
                continue
            orphan = [i for i in range(1, len(s)) if s[i] == 'c' and s[i - 1] not in 'Rc']
            if orphan:
                fail('TABLE%d col%d 存在孤立 continue（无 restart 头）行 %s' % (ti, ci, orphan))
            else:
                ok('TABLE%d col%d 纵向合并 %s' % (ti, ci, s))
        dist = {}
        for ri, tr in enumerate(rows):
            dist.setdefault(len(tr.findall(qn('w:tc'))), []).append(ri)
        if len(dist) > 1:
            warn('TABLE%d 每行单元格数不一致（gridSpan 或 merge 产物）%s'
                 % (ti, {k: len(v) for k, v in dist.items()}))

    # 4 图片几何
    def extents(path):
        out = []
        for b in Document(path).element.body.findall('.//{%s}drawing' % W):
            ext = b.findall('.//{%s}ext' % A)
            if ext:
                cx, cy = int(ext[0].get('cx')), int(ext[0].get('cy'))
                out.append((cx, cy))
        return out

    new_ext = extents(a.docx)
    for cx, cy in new_ext:
        print('  图片 %.2f x %.2f cm 比例 %.3f' % (cx / 360000, cy / 360000, cx / cy))
    if a.source:
        src = extents(a.source)
        if new_ext and src and abs(new_ext[0][0] / new_ext[0][1] - src[0][0] / src[0][1]) > 0.05:
            warn('图片显示比例与源文档不一致（%.3f vs %.3f）——add_picture 只传了 width，'
                 '原生像素比例被还原，应同时传 width 与 height'
                 % (new_ext[0][0] / new_ext[0][1], src[0][0] / src[0][1]))
        elif src:
            ok('图片显示比例与源文档一致')

    # 5 字体按角色归类（供人工比对版式基座）
    groups = {}
    for p in d.paragraphs:
        t = p.text.strip()
        if not t:
            continue
        if re.match(r'^第[一二三四五六七八九十]+章', t):
            role = '章标题'
        elif re.match(r'^第[一二三四五六七八九十]+条', t):
            role = '条标题'
        elif re.match(r'^附件[一二三四五六七八九十][ 　]', t):
            role = '附件标题'
        elif t.startswith('注：'):
            role = '表下注'
        else:
            role = '正文'
        groups.setdefault(role, []).append(fonts_of(p))
    for k, v in sorted(groups.items()):
        print('  %-8s n=%-3d 字体=%s 字号=%s bold=%s' % (
            k, len(v), sorted({x[0] for x in v}), sorted({x[1] for x in v}),
            sorted({b for x in v for b in x[2].split(',')})))

    # 6 残留与关键值
    if re.search(r'\*\*|__|^#', full, re.M):
        fail('Markdown 标记残留')
    else:
        ok('无 Markdown 残留')
    n_ascii = len(re.findall(r'"', full))
    if n_ascii:
        warn('ASCII 双引号 %d 处，公文应用弯引号 \u201c\u201d' % n_ascii)
    for kw in [x for x in a.keys.split(',') if x.strip()]:
        body_hit = kw in full
        cell_hit = any(kw in c.text for t in d.tables for r in t.rows for c in r.cells)
        if not (body_hit or cell_hit):
            fail('关键值未出现：%s' % kw)
    if a.keys.strip():
        ok('关键值检查完成（%d 项）' % len([x for x in a.keys.split(',') if x.strip()]))
    if zipfile.ZipFile(a.docx).testzip() is not None:
        fail('zip 部件损坏')
    else:
        ok('zip 完好')

    print('== 结果：FAIL %d / WARN %d' % (len(fails), len(warns)))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
