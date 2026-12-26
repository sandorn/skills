# -*- coding: utf-8 -*-
"""在原始备份上重建一份 Word 文档（.doc / .docx）—— 幂等，可反复重跑。

用途：就地改写既有中文公文时，**不要在上轮产物上叠加改动**（格式会逐轮漂移）。
改为每轮都从「原始备份」重建，脚本即文档的可执行版本。

用法：
  1. 先备份原件到 历史版本备份/…_原始YYYYMMDD.doc
  2. 改下方 PRISTINE / SRC / BODY / HEADINGS
  3. uv run --with pywin32 python doc_com_rebuild.py

配套阅读：SKILL.md「旧版 .doc（97-2003 二进制）的就地修改」一节。
"""
import os

import win32com.client as wc

# ---------------- 配置 ----------------
BASE = r"C:\path\to\目录"
SRC = os.path.join(BASE, "稿件.doc")                      # 产出（就地覆盖）
PRISTINE = os.path.join(BASE, "历史版本备份", "稿件_原始YYYYMMDD.doc")  # 基准

FMT = 0          # 0 = wdFormatDocument (.doc)；12 = wdFormatXMLDocument (.docx)
DOT = ".doc"     # 仅用于提示语

# 原段号 -> 新正文。原段号由「逐段提取」侦察得到（含空段！）
BODY = {
    # 5: "……",
    # 6: "……",
}

# 新增小标题：{插到第几段之前: 标题文字}
# ⚠️ 必须在所有 BODY 替换完成「之后」再插入 —— InsertBefore 会顶掉段号
HEADINGS = {
    # 8: "二、关于前述款项性质及账务处理的判断",
}
# --------------------------------------

assert os.path.exists(PRISTINE), f"缺少原始备份：{PRISTINE}"

BODY_FONT = "仿宋_GB2312"
HEAD_FONT = "黑体"
SIZE = 16
FIRST_INDENT = 32     # 2 字符 @16pt
LINE_SPACING = 29     # 固定值
ALIGN_JUSTIFY = 3


def style_body(p, font=BODY_FONT):
    """段落 + 字体一起落定。

    注意：Font.Name* 与 Paragraph.Format.Alignment 是两个对象，不能链式写在同一个
    表达式里（如 `p.Range.Font.Name = ... = p.Format.Alignment = ...`）。分开写。
    """
    r = p.Range
    r.MoveEnd(1, -1)              # 1 = wdCharacter：排除段落标记，否则并段
    f = r.Font
    f.Name = font
    f.NameFarEast = font          # 中文必须显式设东亚字体
    f.Size = SIZE
    f.Bold = False
    pf = p.Format
    pf.Alignment = ALIGN_JUSTIFY
    pf.FirstLineIndent = FIRST_INDENT
    pf.LeftIndent = 0
    pf.LineSpacingRule = 4        # 固定值
    pf.LineSpacing = LINE_SPACING
    pf.SpaceBefore = 0
    pf.SpaceAfter = 0


def main():
    app = wc.Dispatch("Word.Application")
    app.Visible = False
    app.DisplayAlerts = 0
    doc = app.Documents.Open(PRISTINE)
    try:
        # ---- 1) 先替换正文（此时段号还是原段号）----
        for idx, text in BODY.items():
            r = doc.Paragraphs(idx).Range
            r.MoveEnd(1, -1)
            r.Text = text
            style_body(doc.Paragraphs(idx))

        # ---- 2) 再插入小标题 ----
        for idx in sorted(HEADINGS):
            title = HEADINGS[idx]
            r = doc.Paragraphs(idx).Range
            r.InsertBefore(title + "\r")
            style_body(doc.Paragraphs(idx), font=HEAD_FONT)
            # 回读校验东亚字体槽位；为空则改用整段 Copy/Paste 克隆同类标题段
            got = doc.Paragraphs(idx).Range.Font.NameFarEast
            if not got:
                print(f"WARN 段 {idx} NameFarEast 为空，需用整段 Copy/Paste 克隆")

        doc.SaveAs2(SRC, FileFormat=FMT)
        doc.Repaginate()
        print(f"OK 保存 {SRC}")
        print(f"页数={doc.ComputeStatistics(2)} 字数={doc.ComputeStatistics(0)} "
              f"字符数={doc.ComputeStatistics(3)} 段落数={doc.Paragraphs.Count}")
        for i in sorted(set(list(BODY) + list(HEADINGS))):
            p = doc.Paragraphs(i)
            f = p.Range.Font
            t = p.Range.Text.replace("\r", "").replace("\x07", "")
            print(f"[{i}] {f.Name}/{f.NameFarEast} {f.Size} | {t[:50]}")
    finally:
        doc.Close(False)
        app.Quit()


if __name__ == "__main__":
    main()
