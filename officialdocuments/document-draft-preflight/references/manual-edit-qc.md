# 手工编辑后版式检测与恢复流程

## 场景

用户在 Word 中手工修改了 `gb_gongwen.py` 生成的 `.docx`（增删条文、调整文字、改附件等），保存后样式体系可能被 Word 重排。**直接运行 `qa_docx.py` 会发现版式项目大量不通过**，但实际渲染字体可能正确。

本文件描述如何区分"真排版错误"与"假阳性"、如何诊断恢复、以及什么情况下可以接受。

## 检测工具链（5层）

### 第1层：`qa_docx.py` 初筛

```bash
python qa_docx.py 输出.docx
```

典型手工编辑后结果：版式项全部标❌，但内容完整性和编号连续性通过。区分假阳性。

### 第2层：PDF 渲染字体提取

```python
import fitz
from collections import Counter
d = fitz.open(r"文档.pdf")
fonts = Counter()
for b in d[0].get_text("dict")["blocks"]:
    for l in b.get("lines", []):
        for s in l["spans"]:
            fonts[(s["font"], round(s["size"]), bool(s["flags"] & 16))] += len(s["text"])
for k, v in fonts.most_common():
    print(f"字体={k[0]:30s} 字号={k[1]:5.1f} 粗={k[2]} 字数={v:4d}")
```

标准渲染值：标题=FZXBSJW--GB1-0 (22pt) / 章=SimHei (16pt) / 正文=FangSong_GB2312 (16pt)。

### 第3层：字符级扫描

```python
import zipfile, re
x = zipfile.ZipFile(r"文档.docx").read("word/document.xml").decode("utf-8")
paras = re.findall(r"<w:p[ >].*?</w:p>", x, re.S)
texts = ["".join(re.findall(r"<w:t[^>]*>(.*?)</w:t>", s, re.S)) for s in paras]
full = "\n".join(texts)
print("全角直引号:", full.count("＂"))
print("全角百分号:", full.count("％"))
print("弯引号 左:", full.count("“"), " 右:", full.count("”"))
half = [(i, t[:15]) for i, t in enumerate(texts) if re.match(r"^第[一二三四五六七八九十]+[条章] ", t)]
print("条号后半角空格:", len(half))
```

### 第4层：条号连续性

```python
CN = "〇一二三四五六七八九十"
def cn2int(s):
    if s == "十": return 10
    if s.startswith("十"): return 10 + CN.index(s[1])
    if "十" in s:
        a, b = s.split("十"); return CN.index(a)*10 + (CN.index(b) if b else 0)
    return CN.index(s)
nums = [cn2int(t) for t in texts if re.match(r"^第[一二三四五六七八九十]+条", t)]
print("条号连续:", nums == list(range(1,len(nums)+1)), "首:", nums[0], "末:", nums[-1] if nums else None)
```

### 第5层（可选）：附件表单一致性

正文新增字段与附件表头是否匹配、正文已删字段是否在附件中残留、签字栏与审批流程是否一致。

### 第6层（章条式专用）：表格出界检测

附件表宽度可能超版心导致右缘出界。从 PDF 的矢量图形提取边框：

```python
draws = last.get_drawings()
xs0 = [r["rect"].x0 for r in draws if r["type"] in ("s","f")]
xs1 = [r["rect"].x1 for r in draws if r["type"] in ("s","f")]
print(f"表格范围: {min(xs0):.0f}-{max(xs1):.0f}pt (版心79-516pt)")
```

版心右缘 = (11906 − 1588 − 1474) / 20 = 521.6pt。超出应等比缩放列宽。

### 第7层：附件表单元格合并结构

从原始 docx 提取真实合并结构，再重建：

```python
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
root = ET.fromstring(zipfile.ZipFile(src).read("word/document.xml"))
tbl = root.find(f".//{W}tbl")
for ri, tr in enumerate(tbl.findall(W+"tr")):
    out=[]
    for tc in tr.findall(W+"tc"):
        tcpr = tc.find(W+"tcPr")
        span = tcpr.find(W+"gridSpan") if tcpr is not None else None
        txt = "".join(t.text or "" for t in tc.iter(W+"t")).strip()
        tag = f"[span{span.get(W+'val')}]" if span is not None else ""
        out.append(f"{txt}{tag}")
    print(ri, " ‖ ".join(out))
```

## 内容层：手改稿即新基线

用户手改常不只动文字，还大段删除内容、改写口径、调整自称（如「我司」改公司简称）。重排前先抽取手改 docx 全文与上一版 md 逐段比对，再按下列判定处理：

1. **删除默认是意图**，不得整段复原；**同一内容被用户删掉第二次即为定论，此后不再补回**。确需保留的仅限「用户先前明确指示过、缺失会使正文自相矛盾」的口径（如已要求费用资本化却无列支句），且只压成一句并入相邻段落——不新建小节、不加附件项、不加结尾请求句；补回内容在回复中单列一句说明并标注「可删」。请示已有「妥否，请批示」即构成完整请求，不要再补「综上，请贵公司批准……」这类请求句。
2. **手改稿高频遗留缺陷逐条扫**：计数词与实际项数不符（写「六个方面」实列五项）；小节标题与段意错位（标题讲内控、首段讲制度依据）；附件项缺顺序编号或跨行断开（编号可补，**附件项不得自行增补**）；正文控制数含某项费用而对应报价附件已被删（只在回复中提示，不自行加回）；并列写出互斥的处理方式（如「单一来源采购并开展竞争性磋商」——二者是不同的采购方式，改为报核准后采用其一、并就价格与实施计划协商谈判）；小节归并后父标题未涵盖子项（实施安排并入「建设范围与部署方式」节须改父标题）。
3. **保留用户的措辞选择**（自称、业务名称、新增业务线表述），只做语病与逻辑修正，不改口径。
4. **多版本谱系必须追到「最早删净版」做回流检测（2026-12 OA 请示事故）**：当备份目录里存在「v 长版 → 用户手改版1 → 用户手改版2 → 助理版」多份稿件时，**只比对相邻两版会漏掉回流**——助理加工稿可能把手改版1已删净的整句/列举又写回，而它夹在用户两次手改之间，导致用户「删了多次却反复出现」。动手前用 python-docx 抽取全部历史版本全文，对用户点名敏感的整句/列举做「存亡矩阵」（短语 × 各版本 √/×）：凡在任一用户手改版中为 ×、而当前稿为 √ 的，一律判为回流，删回用户删净版的概括写法，不得以「最新一版手改稿里还有」为由保留。用户质问「为什么删了又恢复」时，先取三版本证据如实归因（助理稿基线选错，非文档自动恢复），立即删除，不辩解。
5. 改后仍走 `gb_gongwen.py` 重排全稿（手改常破坏样式），重跑 qa 与页数核对；交付回复把「承接了哪些手改」与「修掉了哪些遗留问题」分列两表。

## 恢复方案

如果版式检查通过量 < 20/25，或者表格溢出、用户要求标准版式，**不要手工修复 docx**：

1. 从当前 docx 或备份提取全文文本
2. 重新整理为正确格式的排版源 md
3. 条标式：`gb_gongwen.py` 重新生成；章条式：见 `officialdocuments-zhangtiao` skill 的方案B
4. 重跑 qa_docx → 要求 25/25 通过
5. 渲染 PDF 核验字体和表格范围
6. 删除中间 PDF（不交付）

## 参考

- `officialdocuments-zhangtiao/references/zhangtiao-layout.md` — 章条式制度排版指南
- `officialdocuments/references/format-spec.md` — GB/T 9704 排版规范