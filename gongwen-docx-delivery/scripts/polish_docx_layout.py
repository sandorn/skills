#!/usr/bin/env python
"""交付前版式补丁（幂等，原地保存）：页码一字线 / 标题语义断行 / 标题与下段同页。

gb_gongwen.py 产物固定缺这三项，生成后必跑：
  1) 页脚是纯 PAGE 域，GB/T 9704 要求「— 1 —」；
  2) 标题是一个 run，超版心由 WPS 自动折行，会在词中间断开；
  3) 引擎不给标题设「与下段同页」，标题会孤悬页末。

用法：
  uv run --with python-docx python polish_docx_layout.py 稿.docx --pagenum --keep-next
  uv run --with python-docx python polish_docx_layout.py 稿.docx --title-break-after "富泽人寿大厦物业服务资金专项审计"

先自行备份（或让上游把旧稿 mv 进 历史版本备份/）。
"""
import argparse
import copy
import sys
from xml.sax.saxutils import escape

import docx.oxml as oxml
from docx import Document
from docx.oxml.ns import qn

TH = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
HEADING_STYLES = ("公文：标题", "公文：一级标题", "公文：二级标题", "公文：三级标题")


def patch_pagenum(doc):
    """页脚 PAGE 域两侧各加一条一字线；已含「—」则跳过。"""
    n = 0
    for sec in doc.sections:
        for para in sec.footer.paragraphs:
            xml = para._p.xml
            if "PAGE" not in xml or "—" in xml:
                continue
            runs = list(para._p.findall(qn("w:r")))
            if not runs:
                continue
            pre = oxml.parse_xml('<w:r xmlns:w="%s"><w:t xml:space="preserve">— </w:t></w:r>' % TH)
            post = oxml.parse_xml('<w:r xmlns:w="%s"><w:t xml:space="preserve"> —</w:t></w:r>' % TH)
            rpr = runs[0].find(qn("w:rPr"))
            if rpr is not None:
                pre.insert(0, copy.deepcopy(rpr))
                post.insert(0, copy.deepcopy(rpr))
            runs[0].addprevious(pre)
            runs[-1].addnext(post)
            n += 1
    return n


def patch_title_break(doc, frag):
    """在第一段（标题）的 frag 之后插入 <w:br/>，保留原 run 的 rPr。"""
    p = doc.paragraphs[0]
    if p._p.findall(".//" + qn("w:br")):
        print("  标题已含 <w:br/>，跳过")
        return 0
    text = p.text
    idx = text.find(frag)
    if idx < 0:
        print("  !! 标题里找不到片段「%s」，未改" % frag, file=sys.stderr)
        return -1
    cut = idx + len(frag)
    head, tail = text[:cut], text[cut:]
    if not tail:
        print("  !! 片段已在标题末尾，无需断行", file=sys.stderr)
        return -1
    runs = list(p.runs)
    rpr = copy.deepcopy(runs[0]._r.find(qn("w:rPr"))) if runs else None
    for r in runs:
        r._r.getparent().remove(r._r)

    def add(t, br=False):
        r = oxml.parse_xml('<w:r xmlns:w="%s"><w:t xml:space="preserve">%s</w:t></w:r>' % (TH, escape(t)))
        if rpr is not None:
            r.insert(0, copy.deepcopy(rpr))
        if br:
            r.append(oxml.parse_xml('<w:br xmlns:w="%s"/>' % TH))
        p._p.append(r)

    add(head, br=True)
    add(tail)
    print("  标题断行：%s | %s" % (head, tail))
    return 1


def patch_keep_next(doc):
    """四个公文标题样式设 keep_with_next（样式级，不逐段改）。"""
    n = 0
    for s in doc.styles:
        if s.name in HEADING_STYLES:
            s.paragraph_format.keep_with_next = True
            n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("docx")
    ap.add_argument("--pagenum", action="store_true", help="页脚 PAGE 域两侧加一字线（— 1 —）")
    ap.add_argument("--title-break-after", metavar="片段", help="在该片段之后插入换行（第一段＝标题）")
    ap.add_argument("--keep-next", action="store_true", help="四个公文标题样式设「与下段同页」")
    a = ap.parse_args()
    if not (a.pagenum or a.title_break_after or a.keep_next):
        ap.error("至少指定 --pagenum / --title-break-after / --keep-next 之一")
    d = Document(a.docx)
    if a.title_break_after:
        patch_title_break(d, a.title_break_after)
    if a.pagenum:
        print("  页码补一字线：%d 个页脚" % patch_pagenum(d))
    if a.keep_next:
        print("  keepNext：%d 个标题样式" % patch_keep_next(d))
    d.save(a.docx)
    print("saved:", a.docx)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
