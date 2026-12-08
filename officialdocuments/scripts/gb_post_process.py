# -*- coding: utf-8 -*-
"""公文 docx 通用后处理 —— 替代各项目复制改常量的 post_process/format_tables 副本。

配套成稿链：gb_gongwen.py → gb_post_process.py → qa_docx.py
仅用于 gb_gongwen.py 产物；WPS 手改稿勿跑（表格会被强制重排）。

功能（均可重复执行，幂等）：
  1. 主送顶格：自动探测文首 5 段内的主送段（「：」结尾、≤20 字、不含「如下」、
     非附件行），去掉首行缩进；--addressee "公司领导：" 显式指定，--no-addressee 关闭。
  2. 附件分行：「附件：」开头且含「；」的段落 → 单段多行 + 悬挂缩进
     （left=1600 hanging=960，续行序号与首行「1.」对齐），名称去尾标点。
  3. 页码 footer：sectPr 挂 PAGE 域（宋体四号居中）；已有 footer 的文档自动跳过。
  4. 表格重排：tblLayout=fixed + 版心定宽（从 sectPr 实读）、表头行 tblHeader 重复
     + cantSplit、数字列右对齐、字号 <8 列 10.5pt/17 磅否则 9pt/15 磅；
     列宽默认等分，自定义用可重复的 --spec "列数|表头首格|w1,w2,..."（合计须等于版心宽）。
  5. 三行落款：--sign-dept "部门名" 在「机关/日期」两行落款中插入部门行，
     命中数断言=1，回读校验 <w:br/> 计数=2。

用法：
  uv run --with lxml python gb_post_process.py <in.docx> [out.docx] [选项]
  out 省略 = 原地修改。改稿复跑整链即可，无需再复制项目脚本。
"""
import argparse
import re
import shutil
import sys
import zipfile
from pathlib import Path

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
CTNS = "http://schemas.openxmlformats.org/package/2006/content-types"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"

DEFAULT_PAGE_W = 8844  # gb_gongwen 版心 = 11906 - 1588 - 1474
NUM_RE = re.compile(r"^[+−\-–—0-9.,，%]+$")
DATE_RE = re.compile(r"^\d{4}年\d{1,2}月\d{1,2}日$")
ATTACH_PREFIXES = ("附件：", "附件:")
ATTACH_ALIGN, ATTACH_HANG = 1600, 960

FOOTER_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    f'<w:ftr xmlns:w="{W}" xmlns:r="{R}">'
    '<w:p><w:pPr><w:spacing w:line="300" w:lineRule="auto"/><w:jc w:val="center"/>'
    '<w:rPr><w:rFonts w:eastAsia="宋体" w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>'
    '<w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr></w:pPr>'
    '<w:r><w:rPr><w:rFonts w:eastAsia="宋体" w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>'
    '<w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr><w:fldChar w:fldCharType="begin"/></w:r>'
    '<w:r><w:rPr><w:rFonts w:eastAsia="宋体" w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>'
    '<w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
    '<w:r><w:rPr><w:rFonts w:eastAsia="宋体" w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>'
    '<w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr><w:fldChar w:fldCharType="separate"/></w:r>'
    '<w:r><w:rPr><w:rFonts w:eastAsia="宋体" w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>'
    '<w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr><w:t>1</w:t></w:r>'
    '<w:r><w:rPr><w:rFonts w:eastAsia="宋体" w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>'
    '<w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr><w:fldChar w:fldCharType="end"/></w:r>'
    '</w:p></w:ftr>'
)


def el(tag, **attrs):
    e = etree.Element(f"{{{W}}}{tag}")
    for k, v in attrs.items():
        e.set(f"{{{W}}}{k}", str(v))
    return e


def para_text(p):
    return "".join(t.text or "" for t in p.iter(f"{{{W}}}t"))


def content_width(doc):
    """版心宽 = 页宽 - 左右边距（从 sectPr 实读，失败回退引擎默认值）。"""
    sect = doc.find(f"{{{W}}}body/{{{W}}}sectPr")
    try:
        pgsz = sect.find(f"{{{W}}}pgSz")
        pgmar = sect.find(f"{{{W}}}pgMar")
        w = int(pgsz.get(f"{{{W}}}w")) - int(pgmar.get(f"{{{W}}}left")) - int(pgmar.get(f"{{{W}}}right"))
        return w if w > 0 else DEFAULT_PAGE_W
    except Exception:
        return DEFAULT_PAGE_W


# ── 1. 主送顶格 ─────────────────────────────────────────────
def find_addressee(doc, explicit=None):
    body = doc.find(f"{{{W}}}body")
    paras = body.findall(f"{{{W}}}p")
    if explicit:
        for p in paras:
            if para_text(p).strip() == explicit:
                return p
        sys.exit(f"error: 未找到主送段：{explicit!r}")
    for p in paras[:5]:
        txt = para_text(p).strip()
        if not txt or len(txt) > 20:
            continue
        if txt.endswith(("：", ":")) and "如下" not in txt and not txt.startswith(ATTACH_PREFIXES):
            return p
    return None


def fix_addressee(doc, explicit=None):
    p = find_addressee(doc, explicit)
    if p is None:
        return None
    ppr = p.find(f"{{{W}}}pPr")
    if ppr is not None:
        for old in ppr.findall(f"{{{W}}}ind"):
            ppr.remove(old)
    return para_text(p).strip()


# ── 2. 附件分行 ─────────────────────────────────────────────
def set_para_text(p, text):
    """把段落文字压成单 run，保留首个 run 的字符属性。"""
    runs = p.findall(f"{{{W}}}r")
    if not runs:
        r = etree.SubElement(p, f"{{{W}}}r")
        runs = [r]
    rpr = runs[0].find(f"{{{W}}}rPr")
    for extra in runs[1:]:
        p.remove(extra)
    for t in runs[0].findall(f"{{{W}}}t") + runs[0].findall(f"{{{W}}}br"):
        runs[0].remove(t)
    if rpr is not None:
        runs[0].insert(0, rpr)
    t = etree.SubElement(runs[0], f"{{{W}}}t")
    t.set(XML_SPACE, "preserve")
    t.text = text


def layout_attachments(doc):
    body = doc.find(f"{{{W}}}body")
    n = 0
    for p in body.findall(f"{{{W}}}p"):
        txt = para_text(p).strip()
        pref = next((x for x in ATTACH_PREFIXES if txt.startswith(x)), None)
        if pref is None or "；" not in txt:
            continue
        items = [s.strip().rstrip("。；;") for s in txt[len(pref):].split("；") if s.strip()]
        if len(items) < 2:
            continue
        ppr = p.find(f"{{{W}}}pPr")
        if ppr is None:
            ppr = el("pPr")
            p.insert(0, ppr)
        for old in ppr.findall(f"{{{W}}}ind"):
            ppr.remove(old)
        ppr.append(el("ind", left=ATTACH_ALIGN, hanging=ATTACH_HANG))
        set_para_text(p, pref + items[0])
        rpr = p.findall(f"{{{W}}}r")[0].find(f"{{{W}}}rPr")
        rpr_xml = etree.tostring(rpr) if rpr is not None else None
        for it in items[1:]:
            r = etree.SubElement(p, f"{{{W}}}r")
            if rpr_xml is not None:
                r.append(etree.fromstring(rpr_xml))
            etree.SubElement(r, f"{{{W}}}br")
            t = etree.SubElement(r, f"{{{W}}}t")
            t.set(XML_SPACE, "preserve")
            t.text = it
        n += len(items)
    return n


# ── 3. 表格重排 ─────────────────────────────────────────────
def parse_specs(spec_list, page_w):
    specs = {}
    for s in spec_list or []:
        parts = s.split("|")
        if len(parts) != 3:
            sys.exit(f'error: --spec 格式应为 "列数|表头首格|w1,w2,..."：{s}')
        ncols, head = int(parts[0]), parts[1]
        widths = [int(x) for x in parts[2].split(",")]
        if len(widths) != ncols:
            sys.exit(f"error: --spec 列宽个数 {len(widths)} != 列数 {ncols}：{s}")
        if sum(widths) != page_w:
            sys.exit(f"error: --spec 列宽合计 {sum(widths)} != 版心宽 {page_w}：{s}")
        specs[(ncols, head)] = widths
    return specs


def cell_text(tc):
    return "".join(t.text or "" for t in tc.iter(f"{{{W}}}t"))


def reformat_table(tbl, page_w, specs):
    rows = tbl.findall(f"{{{W}}}tr")
    if not rows:
        return
    headers = [cell_text(tc) for tc in rows[0].findall(f"{{{W}}}tc")]
    ncols = len(headers) or max(len(r.findall(f"{{{W}}}tc")) for r in rows)
    widths = specs.get((ncols, headers[0] if headers else ""))
    if widths is None:
        widths = [page_w // ncols] * ncols
        widths[-1] += page_w - sum(widths)
    assert sum(widths) == page_w, f"列宽合计 {sum(widths)} != 版心 {page_w}"

    tblpr = tbl.find(f"{{{W}}}tblPr")
    if tblpr is None:
        tblpr = el("tblPr")
        tbl.insert(0, tblpr)
    for tag in ("tblW", "tblLayout"):
        for old in tblpr.findall(f"{{{W}}}{tag}"):
            tblpr.remove(old)
    tblpr.insert(0, el("tblLayout", type="fixed"))
    tblpr.insert(0, el("tblW", w=page_w, type="dxa"))

    grid = tbl.find(f"{{{W}}}tblGrid")
    if grid is not None:
        tbl.remove(grid)
    grid = el("tblGrid")
    for w in widths:
        grid.append(el("gridCol", w=w))
    tblpr.addnext(grid)

    size, line = (21, 340) if ncols < 8 else (18, 300)
    for ri, tr in enumerate(rows):
        trpr = tr.find(f"{{{W}}}trPr")
        if trpr is None:
            trpr = el("trPr")
            tr.insert(0, trpr)
        for old in trpr.findall(f"{{{W}}}cantSplit") + trpr.findall(f"{{{W}}}tblHeader"):
            trpr.remove(old)
        trpr.append(el("cantSplit"))
        if ri == 0:
            trpr.append(el("tblHeader"))
        for ci, tc in enumerate(tr.findall(f"{{{W}}}tc")):
            if ci >= len(widths):
                break
            tcpr = tc.find(f"{{{W}}}tcPr")
            if tcpr is None:
                tcpr = el("tcPr")
                tc.insert(0, tcpr)
            for old in tcpr.findall(f"{{{W}}}tcW"):
                tcpr.remove(old)
            tcpr.append(el("tcW", w=widths[ci], type="dxa"))
            txt = cell_text(tc).strip()
            numeric = bool(txt) and bool(NUM_RE.match(txt)) and any(ch.isdigit() for ch in txt)
            if ri == 0:
                align = "center"
            elif numeric:
                align = "right"
            elif ci == 0:
                align = "left"
            else:
                align = "center"
            for p in tc.findall(f"{{{W}}}p"):
                ppr = p.find(f"{{{W}}}pPr")
                if ppr is None:
                    ppr = el("pPr")
                    p.insert(0, ppr)
                for tag in ("spacing", "jc", "ind"):
                    for old in ppr.findall(f"{{{W}}}{tag}"):
                        ppr.remove(old)
                ppr.append(el("spacing", line=line, lineRule="exact", before=20, after=20))
                jc = el("jc", val=align)
                ppr.append(jc)
                if align == "left":
                    ppr.insert(list(ppr).index(jc), el("ind", left=60))
                for r_ in p.findall(f"{{{W}}}r"):
                    rpr = r_.find(f"{{{W}}}rPr")
                    if rpr is None:
                        rpr = el("rPr")
                        r_.insert(0, rpr)
                    for tag in ("sz", "szCs"):
                        for old in rpr.findall(f"{{{W}}}{tag}"):
                            rpr.remove(old)
                    rpr.append(el("sz", val=size))
                    rpr.append(el("szCs", val=size))


# ── 4. 三行落款 ─────────────────────────────────────────────
def add_sign_dept(doc, dept):
    """「机关/日期」两行落款中插入部门行 →「机关/部门/日期」。"""
    hits = []
    for p in doc.iter(f"{{{W}}}p"):
        ppr = p.find(f"{{{W}}}pPr")
        if ppr is None:
            continue
        jc = ppr.find(f"{{{W}}}jc")
        if jc is None or jc.get(f"{{{W}}}val") != "center":
            continue
        ts = p.findall(f".//{{{W}}}t")
        brs = p.findall(f".//{{{W}}}br")
        if len(ts) == 2 and len(brs) == 1 and DATE_RE.match((ts[1].text or "").strip()):
            hits.append((p, ts))
    if len(hits) != 1:
        sys.exit(f"error: 两行落款段命中 {len(hits)} 处，应为 1（须为 gb_gongwen --author/--date 产物）")
    p, ts = hits[0]
    author, date = ts[0].text or "", ts[1].text or ""
    new_br, new_t = el("br"), el("t")
    new_t.set(XML_SPACE, "preserve")
    new_t.text = dept
    ts[0].addnext(new_t)
    ts[0].addnext(new_br)
    brs2 = p.findall(f".//{{{W}}}br")
    texts = [t.text for t in p.findall(f".//{{{W}}}t")]
    assert len(brs2) == 2 and texts == [author, dept, date], f"落款补行回读校验失败: {texts}"
    return author, dept, date


# ── 5. 页码 footer ──────────────────────────────────────────
def ensure_footer(items, doc):
    body = doc.find(f"{{{W}}}body")
    sect = body.find(f"{{{W}}}sectPr")
    if sect is None or sect.find(f"{{{W}}}footerReference") is not None:
        return False
    if any(n.startswith("word/footer") for n in items):
        return False  # 已有 footer 部件的文档不猜关系，跳过
    items["word/footer1.xml"] = FOOTER_XML.encode("utf-8")
    items["word/_rels/footer1.xml.rels"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{RELS}"/>'
    ).encode("utf-8")

    drels_name = "word/_rels/document.xml.rels"
    drels = etree.fromstring(items[drels_name])
    rid = etree.SubElement(drels, f"{{{RELS}}}Relationship")
    rid.set("Id", "rId100")
    rid.set("Type", f"{R}/footer")
    rid.set("Target", "footer1.xml")

    ref = etree.SubElement(sect, f"{{{W}}}footerReference")
    ref.set(f"{{{W}}}type", "default")
    ref.set(f"{{{R}}}id", "rId100")
    sect.insert(0, ref)

    ct = etree.fromstring(items["[Content_Types].xml"])
    ov = etree.SubElement(ct, f"{{{CTNS}}}Override")
    ov.set("PartName", "/word/footer1.xml")
    ov.set("ContentType", "application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml")

    items[drels_name] = etree.tostring(drels, xml_declaration=True, encoding="UTF-8", standalone=True)
    items["[Content_Types].xml"] = etree.tostring(ct, xml_declaration=True, encoding="UTF-8", standalone=True)
    return True


# ── 主流程 ─────────────────────────────────────────────────
def main(src, dst, addressee=None, no_addressee=False, no_attachments=False,
         no_footer=False, tables="auto", specs=None, sign_dept=None):
    with zipfile.ZipFile(src) as z:
        items = {n: z.read(n) for n in z.namelist()}
    doc = etree.fromstring(items["word/document.xml"])
    page_w = content_width(doc)
    specs = parse_specs(specs, page_w)

    if sign_dept:
        a, d, dt = add_sign_dept(doc, sign_dept)
        print(f"三行落款: {a} / {d} / {dt}")

    top = None
    if not no_addressee:
        top = fix_addressee(doc, addressee)
        print(f"主送顶格: {top!r}" if top else "主送段未检出，跳过")

    ntab = 0
    if tables == "auto":
        for tbl in doc.iter(f"{{{W}}}tbl"):
            reformat_table(tbl, page_w, specs)
            ntab += 1

    natt = 0 if no_attachments else layout_attachments(doc)
    footer = False if no_footer else ensure_footer(items, doc)

    items["word/document.xml"] = etree.tostring(doc, xml_declaration=True, encoding="UTF-8", standalone=True)
    tmp = Path(dst).with_suffix(".tmp.docx")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in items.items():
            if not name.endswith("/"):
                z.writestr(name, data)
    shutil.move(str(tmp), dst)
    print(f"完成: 版心={page_w} 表格={ntab} 主送顶格={1 if top else 0} 附件分行={natt} "
          f"页码={'已加' if footer else '跳过'} -> {dst}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="公文 docx 通用后处理（gb_gongwen 产物专用）")
    ap.add_argument("input", help="输入 .docx")
    ap.add_argument("output", nargs="?", help="输出 .docx（省略=原地）")
    ap.add_argument("--addressee", help='显式指定主送段全文，如 "公司领导："（默认自动探测）')
    ap.add_argument("--no-addressee", action="store_true", help="跳过主送顶格")
    ap.add_argument("--no-attachments", action="store_true", help="跳过附件分行")
    ap.add_argument("--no-footer", action="store_true", help="跳过页码")
    ap.add_argument("--tables", choices=["auto", "none"], default="auto", help="表格重排（默认 auto）")
    ap.add_argument("--spec", action="append",
                    help='自定义表列宽，可重复："列数|表头首格|w1,w2,..."（合计=版心宽）')
    ap.add_argument("--sign-dept", help="两行落款中插入部门行，成三行落款")
    args = ap.parse_args()
    main(args.input, args.output or args.input, args.addressee, args.no_addressee,
         args.no_attachments, args.no_footer, args.tables, args.spec, args.sign_dept)
