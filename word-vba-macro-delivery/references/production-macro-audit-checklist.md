# 产物增量核验清单（qa 绿灯之外必须做的 10 项）

> 触发场景：宏已跑完、规范质检器（如 `officialdocuments/scripts/qa_docx.py`）报「通过」，
> 用户仍问「还有没有问题」。**质检全绿不代表合规**——本机实测出现过 31 项通过、0 阻断 0 告警，
> 但文档大纲被污染、一级标题缺号、标题样式带自动段间距的一批真实缺陷。
>
> 核心方法：**拿原件备份与产物逐项对比增量**，而不是只审视产物本身。
> 只查产物看不出「宏改坏了什么」，只有 diff 才看得出。

---

## 先备好对比基线

```python
NEW = r"...产物.docx"
OLD = r"...原件备份-YYYYMMDD.docx"   # 跑宏前必须留
```

没有基线就先找同名 `.原件备份-*.docx`；确实没有则只能做绝对合规判定，报告里要声明「无基线，仅绝对项核验」。

---

## 1. 分节数与页面方向（守恒）

| 查什么 | 判据 |
|---|---|
| `sectPr` 个数 | 前后相等；2→1 即分节符被删（见陷阱 11） |
| 每节 `pgSz` 方向 | `orient="landscape"` 与 `w>h` 一致，纵向 `h>w` |
| 每节 `pgMar` | 纵向 GB/T 9704 = 上 2098 / 下 1985 / 左 1588 / 右 1474 twips（±2 取整容差） |

```python
import re
secs = re.findall(r"<w:sectPr\b.*?</w:sectPr>", doc_xml, re.S)
```

横向节的边距要换轴（装订线仍在长边）：上 1474 / 下 1474 / 左 1985 / 右 2098。

---

## 2. 表格单元格内段落数（守恒）★ 最容易漏

**只看文字是否一致会漏掉这类缺陷**——单元格多段被并成一段后，拼接文本完全相同。

```python
# 原件与产物分别统计，必须相等
tot = sum(len(tc.findall(W + "p")) for tbl in root.iter(W + "tbl")
          for tr in tbl.findall(W + "tr") for tc in tr.findall(W + "tc"))
```

本机实测案例：`190 → 166`，缩掉 24 段；「整体费用」+「预算执行率」两个单元格段落
并成「整体费用预算执行率」一段，`1./2./3./4.` 四条并成一段，**拼接文本 0 差异**。

判据：段落总数守恒 + 「非空段数」守恒（本例 170→170）。

---

## 3. 落款位置与右缘对齐

落款**不一定在文末**——以「附件：xxx」+ 附表收尾的公文，落款在附件说明**之前**。

```python
for p in root.iter(W + "p"):
    ind = p.find(W + "pPr/" + W + "ind")
    right = ind.get(W + "right") if ind is not None else None
```

判据：署名与日期两段 `jc=right`，右缩进（Twips）：

| 行 | 右缩进 | 含义 |
|---|---|---|
| 签名（较长） | 1280 | 右空四字（16pt 字 → 64pt = 1280 twips） |
| 日期（较短） | 2240 | 右空二字，其余补足使右缘对齐 |

两段**右缘落在同一竖直线**才是对的。用右缩进实现，不要用左缩进。

---

## 4. 一级标题序列连续性

```python
nums = [re.match(r"^([一二三四五六七八九十]+)[、．.]", t).group(1) for t in level1]
```

判据：`一 二 三 四 …` 严格递增、无断号无重号。

**若断号，先查原件**：本机案例产物是 `一 二 四 五 六 七`，回查原件**同样缺「三、」**，
全文连「三、」字样都不存在 → 属**原稿内容缺失**，不是宏增加的缺陷。
报告要明确区分「宏引入」与「原稿自带」，不要混为一谈让用户以为是宏弄坏的。

---

## 5. 大纲污染：长正文被套上标题样式（量化判据）

宏常靠「数字编号前缀」识别三级标题：`^[0-9]+[、．.](?![0-9])`。
它只排除了小数，没排除长句，于是把整段正文套成「标题 4」，`outlineLvl=3`，
导航窗格与自动目录里冒出一堆长「标题」。

```python
# 疑似误判：以数字编号开头 且 长度 > 25 字
if re.match(r"^[0-9]+[、．.]", s) and len(s) > 25:
    ...
```

本机实测 5 条被误判（`（一）方案细化` 下 4 条 + `五、考核确认` 下 1 条），
每条 60~90 字。

**注意：视觉上加粗可能已被取消，看着没问题。** 见第 6 项。

### 已落地验证的判据（word.bas v2.5/v2.7）

单靠长度不够：`1.母公司政策调整；` 只有 10 字，但它是正文列举项（分号收尾），
同样不应套标题样式。三条同时满足才算标题：

```vba
Private Function IsHeadingText(txt As String) As Boolean
    Dim s As String, lastCh As String
    IsHeadingText = False
    ' 必须先剥控制字符：Range.Text 末尾带 Chr(13)，VBA 的 Trim 不吃
    s = Replace(Replace(Replace(txt, Chr(13), ""), Chr(7), ""), Chr(12), "")
    s = Trim(s)
    If Len(s) = 0 Then Exit Function
    If Len(s) > HEADING_TEXT_MAX Then Exit Function          ' ① 长度上限 25
    lastCh = Right(s, 1)
    If lastCh = "；" Or lastCh = "。" Or lastCh = "，" _        ' ② 末尾非句读
       Or lastCh = "、" Or lastCh = "：" Or lastCh = ";" Then Exit Function
    IsHeadingText = True                                      ' ③ 编号开头 (调用方已用正则判)
End Function
```

一级（`一、`）、二级（`（一）`）、三级（`1.`）、四级（`（1）`）全部接入。
本机实测：标题段落 15 → 14 条，4 条长条款 + 1 条分号结尾项全部回落正文，
`1.公平管理` / `4.分类管理` 等真标题不受影响。

### ★ 验证必须从原件备份重跑，不能在成品上验证

`识别公文标题` 只做「正文 → 标题」的**升级**，**没有反向降级**。
文档被跑过一遍（带着误判）後再跑第二遍，已被误判的段落因 `isTitle=True` 走 `NextPara`
**原样保留旧样式**。在成品上验证会得出「修复无效」的假结论。

正确姿势：`copy2(原件备份 → 干净路径)` → 跑宏 → 核验。本机曾因在成品上重跑，
加上下文说的 `Chr(13)` 问题，连续误判了三次。

---

## 6. ★ XML 解析会误判加粗来源，必须 COM 复核

这是本机差点误报的真实事故，也是最容易踩的方法论坑。

**现象**：某段 `pStyle=heading 4`，`styles.xml` 里 heading 4 定义 `b=1`，
按「样式继承解析」得出「加粗=True」→ 差点报告成「长条款被加粗，观感被破坏」。

**真相**：该段 run 级写的是 `<w:rPr><w:b w:val="0"/></w:rPr>`，**显式取消加粗**。
visual 上根本不加粗，真正的缺陷只有大纲污染（第 5 项）。COM 读 `Font.Bold` 得 `0`。

**根因**：WPS 给非加粗正文套上加粗标题样式时，会自动写 run 级 `b=0` 保持视觉不变。
于是「视觉没变」掩盖了「大纲被污染」——两者必须分开判。

**规则**：任何涉及「加粗/字体/字号」的结论，样式链解析后**必须再查 run 级覆盖**，
关键结论再用 COM 复核：

```python
f = p.Range.Font
print(f.NameFarEast, f.NameAscii, f.Size, f.Bold)   # COM 是渲染真相
```

优先级：run 级 `rPr` > 段落 `pPr/rPr` > `pStyle` 样式链 > `docDefaults`。
只解析样式链 = 只算了一半。

---

## 7. 字体是否显式：**不要凭 XML 缺省就判缺陷**（本机曾误报）

标题样式常只写 `ascii`/`hAnsi` 而**缺 `eastAsia`**。但缺 ≠ 错——
**`basedOn` 链会继承**。OM 层只把「与继承值不同」的属性落到样式 XML，
不写重复值才是正确做法。

```python
rf = style_rpr.find(W + "rFonts")
ea = rf.get(W + "eastAsia") if rf is not None else None   # None = 未显式，但可能继承
# 必须再解 basedOn 链，并用 COM 复核终值
```

**本机反面案例**：`heading 5` 的 `rFonts` 无 `eastAsia`，被列入待修清单；
COM 读 `Range.Font.NameFarEast` 实为 **仿宋_GB2312**（`basedOn → Normal` 继承生效），
**完全正确，已撤回该缺陷**。若按错误结论去 "顺手补齐"，反而会写出冗余重复值。

同样：`heading 2/3/4` 的 `firstLine` 为空也不是缺失，是继承 `Normal` 的
`firstLineChars=200`。

**判据**：字体/缩进是否合规以 **COM 实测终值**为准（`NameFarEast` / `Font.Size`）。
XML 只用来查「有没有显式写错值」，不用来查「有没有写」（没写可能是在继承）。

若确实需要显式化（如防止 `docDefaults` 变更后漂移），那是**主动加固**，
不是修缺陷，报告里要分开说。

---

## 8. 标题样式带的自动段间距

`heading 2` 里若有 `<w:spacing w:beforeAutospacing="1" w:afterAutospacing="1"/>`，
WPS/Word 会按默认值给「一、」这类一级标题加段前段后空白，与「段前 0 / 段后 0」的
公文规范冲突，一级标题上下会多出空隙。

判据：`beforeAutospacing` / `afterAutospacing` 不应出现，显式 `before=0 after=0`。

修法（v2.5 已落地）：遍历标题样式统一写入

```vba
sty.ParagraphFormat.SpaceBefore = 0
sty.ParagraphFormat.SpaceAfter = 0
sty.ParagraphFormat.SpaceBeforeAuto = False
sty.ParagraphFormat.SpaceAfterAuto = False
```

验收：跑宏后全文不应再有 `beforeAutospacing="1"` 的标题段落。

---

## 9. 证明“没删用户文件”靠只读代码审计，不靠口头保证

核验过程发现文件从原位置消失时，用户的第一反应是「你脚本删的」。
此时**不要说「不是我的」（无凭）也不要默许责任**，而是把自己的代码摊开取证：

```python
# 安全范式：只读打开 + 不保存关闭（Close(0)）
doc = app.Documents.Open(path, ReadOnly=True, AddToRecentFiles=False)
...
doc.Close(0)   # 0 = wdDoNotSaveChanges
```

审计点：全脚本搜 `Unlink` / `Delete` / `Kill` / `os.remove` / `rmtree` / `SaveAs`。
一个都没有、且所有 `Open` 均带 `ReadOnly=True`，就可以确凿地说「不是我删的」。

同时实际去查可能的去向而不是空口：回收站 `Shell.Application` Namespace(10)、
`%APPDATA%/kingsoft/office6/backup`（WPS 自动备份）、同目录 `~$xxx.docx` 临时锁文件。
都没有就如实说「已查回收站与 WPS 备份目录均无，建议你确认是否移走」。

**顺带教训**：验证脚本如果写成了 `Close(-1)`（保存）或去掉 `ReadOnly`，
就真的可能改摔用户的文件。批量只读核验一律固定 `ReadOnly=True` + `Close(0)`。

---

## 10. ★ 判据在流程内失效、单独调用却正常：先查取值脏

修标题判据这类“文本判断”逻辑时，最容易陷入的误判循环。本机为此反复清进程重部署三次，
最终发现与部署无关。

**症状**：`app.Run("IsHeadingText", "1.母公司政策调整；")` 单独求值返回 `False`（正确），
跑宏后该段仍是「标题 4」。

**一气式排查（按顺序，每步都能排掉一类假设）**：

```python
s_from_flow = para.Range.Text          # 流程内实际拿到的
s_from_arg  = "1.母公司政策调整；"      # 外部传参的
print(len(s_from_flow), repr(s_from_flow[-3:]))
print(len(s_from_arg),  repr(s_from_arg[-3:]))
```

差 1 且末尾是 `\r` → 就是 **`Range.Text` 末尾带段落标记 `Chr(13)`**，
而 VBA `Trim` 只去空格 `Chr(32)`、不吃控制字符。于是 `Right(s,1)` 取到 `\r`，
末尾句读判据整体失效，`Len` 长度阈值也多算 1。

**与陷阱 12（`Application.Run` 命中 Normal.dotm 全局宏）区分**：两者症状一模一样。
区分办法：给入口改名后重跑，症状不变则是取值问题；症状消失则是全局宏问题。
本机先当成后者反复试错，才转向拆字符串。

**通用规则**：凡“函数返回值与预期不符”，先把**函数内实际拿到的入参**打印出来比对，
再怀疑函数逻辑。`Range.Text` / 表格 `Cell.Range.Text` / 页眉域结果都带控制字符，
`Chr(7)` 单元格标记、`Chr(12)` 分页/分节符同理。统一入口先剥：

```vba
Cln = Replace(Replace(Replace(txt, Chr(13), ""), Chr(7), ""), Chr(12), "")
```

---

## 报告口径

必须分三段写，不要把「宏引入的缺陷」和「原稿自带的问题」混在一起：

1. **质检器结果**（通过/阻断/告警 + 告警是否属惰性豁免）
2. **已确认正确的项**（逐项带实测数值，不是「符合规范」四个字）
3. **发现的问题**，每条标明 `宏引入` / `原稿自带` / `设计如此待确认`

用户对排版是零容忍的：数值要给具体值（twips / pt / cm 换算后），避免「大致正确」。
