# -*- coding: utf-8 -*-
"""按正文顺序导出 docx 的段落与表格（核验/定位手改条款用）。
用法：uv run --python 3.12 --with python-docx python dump_body.py <文件.docx> [输出.txt]
     加 --flags 额外打印每段「整段加粗 / 含蓝色 run」标记，用于自证改动标示。
     注：bold 只看 run 级显式 w:b（已排除 w:val="0"），样式继承的加粗不计入——flags 是线索不是结论。
段落标 P###，表格标 TABLE rows=.. cols=.. 后逐行给单元格文字；表格与段落均按 document.body 原序编号。"""
import sys, io
from docx import Document
from docx.oxml.ns import qn

BLUE = "0000FF"


def run_flags(p_el):
    bold_all, has_blue, n = None, False, 0
    for r in p_el.findall(qn('w:r')):
        txt = ''.join(t.text or '' for t in r.findall(qn('w:t')))
        if not txt.strip():
            continue
        n += 1
        rPr = r.find(qn('w:rPr'))
        b = False
        if rPr is not None:
            for bt in (qn('w:b'), qn('w:bCs')):
                e = rPr.find(bt)
                if e is not None and (e.get(qn('w:val')) or '1').lower() not in ('0', 'false', 'none'):
                    b = True
        bold_all = b if bold_all is None else (bold_all and b)
        if rPr is not None:
            for c in rPr.findall(qn('w:color')):
                if (c.get(qn('w:val')) or '').upper() == BLUE:
                    has_blue = True
    return bold_all, has_blue, n


def para_text(p_el):
    out = []
    for node in p_el.iter():
        if node.tag == qn('w:t'):
            out.append(node.text or '')
        elif node.tag in (qn('w:br'), qn('w:cr')):
            out.append('\\n')
    return ''.join(out)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith('--') else None
    flags = '--flags' in sys.argv
    d = Document(src)
    body = d.element.body
    lines = ["FILE: %s" % src]
    pi = ti = 0
    for child in body.iterchildren():
        if child.tag == qn('w:p'):
            txt = para_text(child).strip()
            tag = "[P%03d]" % pi
            pi += 1
            if flags:
                b, bl, n = run_flags(child)
                tag += " bold=%s blue=%s runs=%d" % (b, bl, n)
            lines.append("%s %s" % (tag, txt if txt else "<empty>"))
        elif child.tag == qn('w:tbl'):
            rows = child.findall(qn('w:tr'))
            ncols = max((len(r.findall(qn('w:tc'))) for r in rows), default=0)
            lines.append("%s[TABLE rows=%d cols=%d]" % ("[T%02d]" % ti, len(rows), ncols))
            ti += 1
            for ri, r in enumerate(rows):
                cells = ['/'.join(t.text or '' for t in tc.iter(qn('w:t'))).strip() for tc in r.findall(qn('w:tc'))]
                lines.append("   R%02d | %s" % (ri, " | ".join(cells)))
    out = "\n".join(lines) + "\n"
    if dst:
        io.open(dst, 'w', encoding='utf-8').write(out)
        print("WROTE %s  段落=%d 表格=%d" % (dst, pi, ti))
    else:
        sys.stdout.write(out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
