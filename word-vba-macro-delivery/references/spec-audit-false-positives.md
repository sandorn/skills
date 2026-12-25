# 用规范质检器验收宏产物：误报甄别

> 适用：宏排版产出的 docx 要交给 `officialdocuments` 的 `qa_docx.py` 验收时。
> 该检查器是为 `gb_gongwen.py` 的 styleId 体系定制的，直接套到「Word 内置标题样式 + 模板继承」的
> 产物上会产生系统性误报。**见红不要立刻返工，也不要为了让质检变绿去改本来正确的文档。**

## 一、三类已知误报（实测）

### 1. 样式号体系错位

| styleId | `gb_gongwen.py` 产物 | Normal.dotm + 宏产物 |
|---|---|---|
| 13 | 公文：标题 | Default Paragraph Font |
| 14 | 一级标题 | 公文1级 |
| 15 | 二级标题 | 公文正文 |
| 16 | 三级标题 | 公文2级 |
| 19 | 正文 | 公文标题 |

检查器按自家编号找字体字号，自然报「期望方正小标宋简体 实际 N/A」。
实测产物字体字号全对。

### 2. 段落版式取错了段落

检查器逻辑是「取**第一个**带 `<w:ind>` 的段落」比对 `firstLine=640, line=600`。
而宏的正文缩进写在**样式层**（`firstLine="640" firstLineChars="200"`），段落本身没有 `w:ind`；
于是它命中了**表格单元格**——`firstLine=0, line=240`（240 twips = 12pt，正是表格行距常量）。

→ 报「段落版式不符合」，实际正文缩进与行距完全达标。

### 3. 主题层（见 `wps-theme-inheritance.md`）

新建文档 `theme1.xml` 被 WPS 内置默认覆盖。若产物 `*Theme` 引用为 0、`docDefaults` 显式，
则属防御性拦截，非渲染缺陷。

## 二、正确做法：语义核验，不看编号

解压产物，**解析样式继承链**后按「字体/字号/缩进/行距本意」判定：

```python
import zipfile, re
from xml.etree import ElementTree as ET
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
q = lambda t: f"{{{W}}}{t}"

z = zipfile.ZipFile(path)
root = ET.fromstring(z.read("word/styles.xml"))
styles = {}
for st in root.findall(q("style")):
    sid = st.get(q("styleId"))
    d = {"based": None, "ea": None, "sz": None, "bold": False,
         "jc": None, "flc": None, "line": None}
    b = st.find(q("basedOn"))
    if b is not None:
        d["based"] = b.get(q("val"))
    rpr, ppr = st.find(q("rPr")), st.find(q("pPr"))
    if rpr is not None:
        f, s = rpr.find(q("rFonts")), rpr.find(q("sz"))
        if f is not None:
            d["ea"] = f.get(q("eastAsia"))
        if s is not None:
            d["sz"] = int(s.get(q("val"))) / 2
        d["bold"] = rpr.find(q("b")) is not None
    if ppr is not None:
        j, ind, sp = ppr.find(q("jc")), ppr.find(q("ind")), ppr.find(q("spacing"))
        if j is not None:
            d["jc"] = j.get(q("val"))
        if ind is not None:
            d["flc"] = ind.get(q("firstLineChars"))
        if sp is not None:
            d["line"] = sp.get(q("line"))
    styles[sid] = d

def resolve(sid, key):
    seen = set()
    while sid and sid not in seen and sid in styles:
        seen.add(sid)
        v = styles[sid].get(key)
        if v not in (None, "", False):
            return v
        sid = styles[sid].get("based")
    return None
```

判定项（示例，按 GB/T 9704 本意）：

- 主标题：方正小标宋简体 / 22pt / center
- 一级「一、」：黑体 / 16pt
- 二级「（一）」：楷体_GB2312 / 16pt
- 三级「1．」：仿宋_GB2312 / 16pt / 加粗
- 四级「（1）」：仿宋_GB2312 / 16pt
- 正文：仿宋_GB2312 / 16pt / 行距 600 twips(30pt) / `firstLineChars=200`

> `firstLineChars=200` 与 `firstLine=640` 等价：2 字符 × 16pt = 32pt = 640 twips。

## 三、分清层级

标题匹配时**不要把 `（一）`（中文序号，二级）和 `（1）`（阿拉伯数字，四级）混为一谈**——
两者字体不同是**符合规范**的（二级楷体、四级仿宋），混判会得出假 FAIL。

## 四、报告口径

向用户汇报合规性时，给三张表：

1. **逐项比对表**：规范要求 / 模板实际 / 产物实测 / 判定
2. **阻断项甄别表**：检查器报错 → 真/假 → 依据（命中了哪一段、哪条 XML）
3. **真实缺陷与修复**：能修的给命令，修不了的说明为什么（附实测证据）

一句话原则：**不能回答「符合」或「不符合」，要回答「哪几项符合、哪几项是误报、哪一项真有问题」。**
