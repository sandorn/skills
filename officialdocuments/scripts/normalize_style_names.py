# -*- coding: utf-8 -*-
"""样式名统一：把公文五样式的变体名改为标准名，全库一个口径。

标准名（唯一真相源在 qa_docx.STYLE_CANON，与 gb_gongwen.py 的 STYLES 一致）：
    公文：标题 / 公文：一级标题 / 公文：二级标题 / 公文：三级标题 / 公文：正文

用法：
    python normalize_style_names.py <文件或目录>...            # 默认只报告（dry-run）
    python normalize_style_names.py <文件或目录>... --fix      # 就地改名，自动留备份

安全约定：
    · 只改 word/styles.xml 里 <w:name> 的值；document.xml 及其它部件字节不变。
    · 同一 key 命中多个样式（如同时存在「正文」与「公文正文」）时不自动改名，只报告，
      避免制造重名样式。
    · --fix 前先写 <原文件名>.styles-bak.docx，改后回读逐项校验。

退出码：0=无需改动/已改完，2=存在待统一项（dry-run 模式下）。
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qa_docx import STYLE_CANON, _style_key  # noqa: E402  唯一命名真相源

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}


def iter_docx(targets: list[str]) -> list[Path]:
    out: list[Path] = []
    for t in targets:
        p = Path(t)
        if p.is_dir():
            out.extend(sorted(q for q in p.rglob("*.docx")
                              if not q.name.startswith("~$")
                              and not q.name.endswith(".styles-bak.docx")))
        elif p.suffix.lower() == ".docx":
            out.append(p)
    return out


def plan(path: Path, aggressive: bool = False) -> tuple[list, list, str]:
    """返回 ([(styleId, 现行名, 标准名)] 待改名, [建议项], 说明)。

    默认只改「公文」开头的变体（公文标题/公文1级/公文正文…），这类名字无歧义；
    通用名（标题/一级标题/二级标题/正文）先不自动改——合同、方案等文档常用同名样式，
    改名会破坏其语义。aggressive=True（--all）时才一并改名。
    """
    try:
        with zipfile.ZipFile(path) as z:
            styles_bytes = z.read("word/styles.xml")
    except Exception as e:  # 损坏/占用
        return [], f"打不开：{e}"
    root = ET.fromstring(styles_bytes)
    by_key: dict[str, list[tuple[str, str]]] = {}
    for style in root.iter(f"{{{W}}}style"):
        sid = style.get(f"{{{W}}}styleId", "")
        nm = style.find("w:name", NS)
        name = nm.get(f"{{{W}}}val", "") if nm is not None else ""
        key = _style_key(name)
        if key:
            by_key.setdefault(key, []).append((sid, name))
    todo: list[tuple[str, str, str]] = []
    hints: list[str] = []
    skipped: list[str] = []
    for key, items in by_key.items():
        canon = STYLE_CANON[key]
        cand = [(sid, nm) for sid, nm in items if nm != canon]
        if not cand:
            continue
        if len(items) > 1:  # 同 key 多候选（已有标准名或重名），不自动合并
            skipped.append(f"{canon}（现有 {', '.join(n for _, n in items)}）")
            continue
        sid, name = cand[0]
        if aggressive or name.startswith("公文"):
            todo.append((sid, name, canon))
        else:
            hints.append(f"{name}（可统一为 {canon}，未自动改名）")
    note = ""
    if skipped:
        note = "同 key 多候选，跳过：" + "；".join(skipped)
    return todo, hints, note


def apply_fix(path: Path, todo: list[tuple[str, str, str]]) -> None:
    bak = path.with_name(path.stem + ".styles-bak.docx")
    with zipfile.ZipFile(path) as z:
        items = {n: z.read(n) for n in z.namelist()}
        before = {n for n in items if not n.endswith("/")}
    shutil.copy2(path, bak)
    # 只做定点字符串替换，不经 ElementTree 重序列化：除目标 <w:name> 外 styles.xml 逐字节不变
    text = items["word/styles.xml"].decode("utf-8")
    renamed: list[str] = []
    for sid, old, new in todo:
        m = re.search(r'(<w:style[^>]*w:styleId="%s"[^>]*>)(.*?)(</w:style>)'
                      % re.escape(sid), text, re.S)
        assert m, f"未找到 styleId={sid} 的样式块"
        block = m.group(2)
        nb, n = re.subn(r'<w:name w:val="[^"]*"/>',
                        '<w:name w:val="%s"/>' % new, block, count=1)
        assert n == 1, f"{sid} 的 <w:name> 替换命中 {n} 次"
        text = text[:m.start(2)] + nb + text[m.end(2):]
        renamed.append(f"{old}→{new}")
    items["word/styles.xml"] = text.encode("utf-8")
    tmp = path.with_suffix(".tmp.docx")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in items.items():   # 目录条目原样保留，部件清单不变
            z.writestr(n, d)
    shutil.move(str(tmp), path)
    # 回读校验：其余部件字节不变，样式名已统一
    with zipfile.ZipFile(path) as z:
        after = {n: z.read(n) for n in z.namelist()}
    assert {n for n in after if not n.endswith("/")} == before, "部件清单被改动"
    for n in before - {"word/styles.xml"}:
        assert after[n] == items[n], f"部件 {n} 被改动，已中止"
    root = ET.fromstring(after["word/styles.xml"])
    names = {}
    for style in root.iter(f"{{{W}}}style"):
        nm = style.find("w:name", NS)
        if nm is not None:
            names[style.get(f"{{{W}}}styleId", "")] = nm.get(f"{{{W}}}val", "")
    for sid, old, new in todo:
        assert names.get(sid) == new, f"回读校验失败：{sid} 仍为 {names.get(sid)}"
    print(f"    已改名 {len(renamed)} 项；备份 {bak.name}")


def main() -> int:
    ap = argparse.ArgumentParser(description="统一公文样式名")
    ap.add_argument("targets", nargs="+", help="docx 文件或目录（目录递归）")
    ap.add_argument("--fix", action="store_true", help="就地改名（默认只报告）")
    ap.add_argument("--all", action="store_true",
                    help="连通用名（标题/一级标题/正文…）一并统一；默认只改「公文」开头的变体")
    args = ap.parse_args()

    files = iter_docx(args.targets)
    pending = 0
    for f in files:
        todo, hints, note = plan(f, args.all)
        if note.startswith("打不开"):
            print(f"⚠️ {f}\n    {note}")
            continue
        if not todo:
            if note or hints:
                print(f"· {f}")
            if note:
                print(f"    {note}")
            for h in hints:
                print(f"    建议：{h}")
            continue
        pending += 1
        print(f"{'✏️ ' if args.fix else '🔎 '}{f}")
        for _, old, new in todo:
            print(f"    {old} → {new}")
        if note:
            print(f"    {note}")
        for h in hints:
            print(f"    建议：{h}")
        if args.fix:
            apply_fix(f, todo)
    print(f"\n扫描 {len(files)} 个 docx，待统一 {pending} 个，"
          f"模式={'就地改名' if args.fix else '仅报告'}")
    if not args.fix and pending:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
