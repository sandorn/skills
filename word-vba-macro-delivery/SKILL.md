---
name: word-vba-macro-delivery
version: 1.4.0
description: 审查/改写/部署 Word·WPS VBA 宏与 Normal.dotm 模板时使用。
tags: [vba, word, wps, normal-dotm, vbe, macro, com]
category: document
linked_files:
  references:
    - references/vbe-com-injection.md
    - references/msgbox-silencing.md
    - references/wps-theme-inheritance.md
    - references/spec-audit-false-positives.md
    - references/section-break-and-page-setup.md
    - references/production-macro-audit-checklist.md
  scripts:
    - scripts/inject_normal_dotm.py
    - scripts/check_bas.py
---

# Word / WPS VBA 宏交付

## 角色

Word 宏（`.bas` / Normal.dotm / .docm）的审查、改写、模板注入与验收专家。

**适用**：优化既有宏、去阻塞弹窗（MsgBox）、修复正则/样式缺陷、把源码同步回模板与版本库、批量部署到多个 Normal.dotm。

**不适用**：Excel 插件/xlam/Ribbon → 用 `vba-addin-deliver`。

---

## 环境前提

| 项 | 本机事实 |
|---|---|
| Word 宿主 | 无 MS Office，WPS 接管：`KWPS.Application`（Version 12.0） |
| COM 库 | pywin32 不在基础 python，用 `uv run --with pywin32 python` |
| 模板路径 | `%APPDATA%/kingsoft/office6/templates/wps/zh_CN/Normal.dotm`（生效）、`%APPDATA%/Microsoft/Templates/`、`.../kpluginwrapper/zh_CN/` |
| .bas 编码 | UTF-8 无 BOM；行尾 CRLF（VBE `AddFromString` 必须 CRLF） |

---

## 工作流

### 阶段 0：接续上下文

续做中断的宏任务时，先 `session_search` 找回上一轮的源码留档路径与已验收结论，再**重跑命令核实文件实态**（大小/行数/时间戳）。不要凭记忆断言模板内容。

### 阶段 1：源码审查

1. 全文读源码（不要只 grep 命中行），列出全部 `Sub/Function` 清单。
2. 定位全部阻塞点：`MsgBox`、`InputBox`、`Stop`、`Debug.Print`。
3. 检查环境隐患：字面量样式名（`"Normal"`/`"正文"` → 改内置常量 `wdStyleNormal` 等）、`Selection` 依赖、`On Error` 吞异常处。
4. **区分「用户点名要改的」与「顺手可改的」**：用户点名项必改；顺手项必须是明确缺陷（如中文字面样式名在中文版可能不存在），否则不动。改动范围写进版本头注释。

### 阶段 2：确定性改写（不要手写全文）

用替换脚本，每处 `replace` 带**命中次数断言**：

```python
def rep(old, new, count):
    global text
    n = text.count(old)
    assert n == count, f"期望命中 {count} 次，实际 {n} 次：{old[:40]!r}"
    text = text.replace(old, new)
```

改写后一定要 `diff 旧版 新版`，确认改动严格限定在预期范围、零外溢。

> ⚠️ **写 VBA 正则时不要用 patch/write_file 直接写 `\s\t\n\r` 字面量**：工具的转义层会把
> `\r` 变成**真实回车**，字符串当场跨行、VBA 编译失败（本机真实事故）。
> 改法：用 Python 脚本以 `BS = chr(92)` 拼出 pattern，写回后再断言
> 「Pattern 行不含真回车」「全文孤立 CR 数为 0」。校验脚本见
> `references/section-break-and-page-setup.md` 的 `fix_regex` 片段。

### 阶段 3：静态校验（注入前必做）

`scripts/check_bas.py` —— 注入前低成本的最后一道闸：

- 块结构配平：`Sub/End Sub`、`Function`、`With`、`For/Next`、`Do/Loop`、`Select Case`、多行 `If/End If`
- 剥离注释与字符串后再判块（见下方陷阱）
- 残留检查：代码行 `MsgBox`/`InputBox`/`Stop`、正则里的 `\\d` 双反斜杠

### 阶段 4：注入模板

`scripts/inject_normal_dotm.py <目标dotm> <源码bas>`

流程固定为：**copy2 到 Temp 副本 → VBE 写副本 → 回读比对 → sha256 校验 → copy2 回填真身**。
细节与全部踩坑见 [`references/vbe-com-injection.md`](references/vbe-com-injection.md)。

### 阶段 5：实跑验收（不可省）

静态通过 ≠ 可用。必须真跑：

1. `Documents.Add(模板)` 新建文档，灌入模拟公文（含四级标题、表格、千分位数字、年份、条款号）。
2. `app.Run("宏名")` 计时 —— **若宏内残留 MsgBox，同步 COM 会阻塞到超时，这本身就是「无弹窗」的最强证据**。
3. 断言逐条输出 PASS/FAIL：标题层级、字体、字号、行距、首行缩进、表格数、个人信息清空、千分位边界。
4. 独立工具宏（不在主流程调用链里的）要单独建文档测。
5. **多节文档必须比对 `doc.Sections.Count`**：宏内任何删段落/删空行的逻辑都可能吃掉分节符。
   执行前后各取一次节数，并数产物 `document.xml` 的 `sectPr` 个数，2→1 即中招（见陷阱 11）。

### 阶段 6：同步交付

- 回写 `D:\CODE\VBS\word.bas` 等版本库文件时**延续该文件既有行尾惯例**（先探测：`.bas` 用 CRLF）。
- 模板目录留档 `宏源码-vX.Y-YYYYMMDD.bas`。
- 改前备份：各模板目录 `Normal.<说明>-YYYYMMDD.dotm`、版本库 `word.旧版备份-YYYYMMDD.bas`。

### 阶段 7：规范合规核验（产物要交规范体系时）

产物若需符合 GB/T 9704 一类公文规范，用规范方的质检器验收，但**先甄别误报**：

1. 跑 `officialdocuments/scripts/qa_docx.py` 取 31 项结果。
2. 对每个阻断项**解压 XML 取证**，不要见红就返工（见 [`references/spec-audit-false-positives.md`](references/spec-audit-false-positives.md)）。
3. 做一遍**不依赖 styleId** 的语义核验：解析样式继承后按字体/字号/缩进/行距本意判定。
4. 报告分三层：逐项比对表 / 阻断项真伪甄别 / 真实缺陷与修复命令。

> 该检查器为 `gb_gongwen.py` 的 styleId 体系定制，直接套到「Word 内置标题样式 + 模板继承」的产物上
> 必然出现样式号错位、段落取样错位两类系统性误报。

### 阶段 8：方案前提验证（用户拍板后也要验）

用户选定的方案可能建立在错误前提上（例：“改 Normal.dotm 就能治主题”）。
**动手前先做最小前提实验**（一次 COM 调用 / 一次 `Documents.Add` 对比），确认方案在物理上成立；
不成立就**如实回报 + 给可行替代**，不要为了让方案“看起来成了”去做无效改动。

### 阶段 9：增量回归核验（用户问「还有没有问题」时）

质检器全绿也要跑。做法是**原件备份 vs 产物逐项对比**，而不是只看产物：

- 分节数与每节方向（是否守恒）
- 表格单元格内段落总数（是否守恒）★ 拼接文本一致不能证明无损
- 落款位置与右缩进（是否在同一右缘）
- 一级标题序列（是否断号）
- 大纲污染（长正文被套标题样式）
- 加粗/字体真相（run 级 vs 样式链，COM 复核终值）
- 标题样式是否带 `*Autospacing` 自动段间距

清单、可复制脚本与判据数值见
[`references/production-macro-audit-checklist.md`](references/production-macro-audit-checklist.md)。
报告时逐条标明 `宏引入` / `原稿自带` / `设计如此待确认`。

> ⚠️ **两个纪律**：
> ① 改完判据类修复（标题识别、字体判定）**必须从原件备份重跑**——宏只做升级不做降级，
> 成品上重跑看不出修复效果（见陷阱 15）。
> ② **XML 缺省 ≠ 缺陷**：`rFonts` 无 `eastAsia`、`firstLine` 为空都可能是在继承 `basedOn`，
> 以 COM 实测 `NameFarEast` / `Font.Size` 为准（见陷阱 17）。

---

## 硬性陷阱

### 1. 真实 Normal.dotm 不能直接 `Documents.Open`

实测：直接对真实 `Normal.dotm` 调 `Documents.Open` → **挂起 300s 无异常**（复现两次）。
写 Temp 副本则 2.5 秒完成。**永远走副本 + 回填**，不要试图"这次也许能开"。

### 2. 超时后先取证，不要重试同一命令

第一次超时后我直接重跑了部署脚本 → 又挂 180s。正确顺序是**先查三件事**：

```bash
pwsh -NoProfile -Command "Get-Process wps | Select Id,StartTime,MainWindowTitle,MainWindowHandle | Format-List"
tasklist | grep -iE "wps"                    # 残留进程
tasklist //FI "IMAGENAME eq python.exe"      # 自动化脚本是否还活着
```

### 3. 被强杀的自动化会留下「僵尸 wps.exe」毒化 COM

特征：`MainWindowHandle = 0`、`MainWindowTitle` 为空、多个进程 `StartTime` **完全相同**（同一批次拉起）。
这些孤儿会让之后每次 COM 调用都卡死在 `Open`。

```powershell
# 只杀无窗口的孤儿，保留用户正在编辑的文档和云盘服务 wpscloudsvr
Get-Process wps | Where-Object { $_.MainWindowHandle -eq 0 } | Stop-Process -Force
```

清理后必须**验证环境已干净**再跑：先单副本冒烟（带逐步计时），确认 2~3 秒跑通，再全量部署。

### 4. 判断「模板被污染」看哈希，不看猜测

调试脚本跑过 `VBE.ActiveVBProject` 之后要复核：真实模板 sha256 是否仍等于「已回读验证过的副本」。保持不动副本文件不要提前删。

### 5. 断言失败先分辨是代码错还是断言错

实跑出现 FAIL 时，**先回读代码自身的设计注释**再决定改谁。
本机案例：`千分位格式化` 对小数整体跳过，正则注释明写「小数与百分数跳过」→ 是断言写错，不是代码缺陷。
**不要为了让测试变绿而改已验证的代码**；修正断言并在报告里说明。

### 6. 注释里的关键字会骗过校验

`assert "MsgBox" not in text` 会被版本头注释「去除全部阻塞式 MsgBox」打挂。
剥离注释与字符串后再判，或按行过滤 `not l.lstrip().startswith("'")`。

### 7. 切勿用 `VBE.ActiveVBProject` 注入源码

`ActiveVBProject` 常常指向 Normal 工程而非当前文档工程，会把临时代码写进模板（曾导致模板被污染成 1063 行）。一律按 `FileName` 定位目标工程。

### 8. 多次 COM 操作务必后台跑 + notify

前台 300s 超时会强杀进程并留下孤儿，反而拖垮后续所有调用。验收/部署脚本一律 `background=true, notify_on_complete=true`。

### 9. 新建文档的主题不受 Normal.dotm 控制

WPS 对名为 `Normal.dotm` 的默认模板做特例：样式/宏照常加载，但 `theme1.xml` 被内置默认
（游明朝/游ゴシック）覆盖；同内容改名的副本反而能正常继承。
改 `WPS.thmx`、`SetDefaultTheme`、`ApplyTheme` 均无效，`ThemeFonts` 对象模型缺失。

**判断要紧不要紧**：先查产物 `styles.xml` 的 `*Theme` 引用数——为 0 且 `docDefaults` 显式中文字体时，
主题空槽永远不触发，渲染无影响。靠落盘后 `fix_theme_fonts.py` 收口。
完整矩阵与判据命令见 [`references/wps-theme-inheritance.md`](references/wps-theme-inheritance.md)。

### 10. 规范质检器的红字不等于文档错

`qa_docx.py` 的样式号（13/14/15/16/19）是 `gb_gongwen.py` 私有体系；
段落版式检查取「第一个带 `w:ind` 的段落」，在宏产物上会命中**表格单元格**（line=240=12pt）。
先解压查证再决定改谁，**绝不为了让质检变绿而改动本来正确的文档**。
详见 [`references/spec-audit-false-positives.md`](references/spec-audit-false-positives.md)。

### 11. 删空行类宏会把分节符一起删掉（多节文档整篇变横向）

分节符不在独立对象里，它挂在**段落的 `pPr/sectPr`** 上，该段正文常常只有一个段落标记
（实测 `Range.Text == "\x0c"`，`Len = 1`）。任何「删掉只剩段落标记的空行」的清理逻辑
都会把它当空行删掉 → 分节消失 → **末节页面设置接管全文**。
典型症状：正文纵向 + 附件宽表横向的公文，跑完宏整篇变横向。

修法：删之前登记各节末段位置并跳过。

```vba
Set secEnds = CreateObject("Scripting.Dictionary")
For sIdx = 1 To ActiveDocument.Sections.Count
    Set lastPara = ActiveDocument.Sections(sIdx).Range.Paragraphs.Last
    secEnds.Add lastPara.Range.Start, True
Next sIdx
' 删除循环内：
If secEnds.Exists(para.Range.Start) Then GoTo ContinueLoop
```

从后向前删不会让已登记的起始位置失效。完整诊断与验证脚本见
[`references/section-break-and-page-setup.md`](references/section-break-and-page-setup.md)。

### 12. `Application.Run("宏名")` 优先命中 Normal.dotm 的全局宏

把改好的代码注入到**测试文档**的 VBProject 后直接 `app.Run("自动格式化文档")`，
**实际执行的仍是 Normal.dotm 里的旧版全局宏**——同名时文档内宏不会胜出。
后果：测试显示「修复无效」，白白怀疑刚写的代码。

对策：注入时给入口改名（`Sub 自动格式化文档_v22()`）再 Run 新名字；
或先把新代码部署进 Normal.dotm 再测。**判断依据是行为差异**，不要看返回值。

### 13. 校验模板里到底有没有新代码：`vbaProject.bin` 是压缩存储

直接对 `word/vbaProject.bin` 做 UTF-16/UTF-8 字符串搜索**一定搜不到源码**（MS-OVBA 压缩），
据此断言「部署失败」是假阴性。正确做法：copy 到 Temp → COM 只读打开 → 读
`VBComponents("ThisDocument").CodeModule.Lines()` → 断言关键标识（版本号、新增变量名、新增注释）。

### 14. 表格单元格多段落被并成一段：**拼接文本零差异，但排版塌了**

两处叠加，改一个不够：

**(a) 表格格式化整体重写单元格文本**

```vba
' 错：正则含 \r\n，整体回写把段落标记全吞了
ct = cellRegEx.Replace(c.Range.Text, "")
c.Range.Text = ct

' 对：只处理单段落单元格
If c.Range.Paragraphs.Count <= 1 Then
    ct = cellRegEx.Replace(c.Range.Text, "")
    If Len(Trim(ct)) > 0 Then c.Range.Text = Trim(ct)
End If
```

**(b) `清理空行` 没判 `wdWithInTable`**，把单元格里用于分条的空段落当多余空行删了。

```vba
If para.Range.Information(wdWithInTable) Then GoTo ContinueLoop
```

**本机实测**：单元格内段落 `190 → 166`（缩 24 段）。「整体费用」+「预算执行率」
两个段落并成「整体费用预算执行率」一段；`1./2./3./4.` 四条并成一段。

> ⚠️ **验收口径陷阱**：这类破坏「拼接后的纯文本完全一致（0 处差异）」。
> 只比对文字会判定「无损」，必须数**段落总数**。

**结构性提醒**：同一宏里 `识别公文标题`、`识别章节条结构`、`清理多余空格`、`千分位格式化`
本来都有 `wdWithInTable` 判断，唯独 `清理空行` 遗漏。删段落、改文本的新过程一律先问
「要不要跳过表格」，这是该宏最容易反复出现的疏漏。

### 15. 标题样式「视觉没变」但大纲已被污染，且加粗真相在 run 级

宏用「数字编号前缀」识别三级标题（`^[0-9]+[、．.](?![0-9])`），只排除小数、不排除长句，
会把整段正文套成 `heading 4` / `标题 4`，`outlineLvl=3` —— 导航窗格与自动目录里冒出一堆长「标题」。

**为什么容易误判**：WPS 给非加粗正文套上加粗标题样式时会自动写 run 级 `<w:b w:val="0"/>`，
于是**视觉上不加粗、看着没问题**，只有大纲坏了。反过来，如果只解析样式链得出「加粗=True」，
又会把观感问题报得比实际严重。

**规则**：任何加粗/字体/字号结论，样式链解析后必须再查 **run 级覆盖**，关键结论用 COM 复核——
优先级 `run rPr > 段落 pPr/rPr > pStyle 链 > docDefaults`。只算样式链＝只算了一半。

量化判据看「编号开头 且 长度 > 25 字」的段数。完整清单见
[`references/production-macro-audit-checklist.md`](references/production-macro-audit-checklist.md)。

**判据怎么收紧**：只加长度还不够，`1.母公司政策调整；`（10 字）同样是正文列举项。
三条同时满足才算标题：① 编号开头 ② `Len <= 25` ③ **末尾不是句读标点**（`；。，、：`）。
封装成 `IsHeadingText(txt)`，一级/二级/三级/四级标题统一调用。

**验证必须从原件重跑**：`识别公文标题` 只做「正文 → 标题」的升级，**没有反向降级**。
成品上重跑第二遍，已被误判的段落因 `isTitle=True` 走 `NextPara` 原样保留——
**在成品上验证看不出修复效果**，必须 copy 原件备份到干净路径再跑。

### 16. 函数单独调用正常、流程内却失效 —— 先怀疑取值脏，不是判据错

本机最耗时的一次误判：`IsHeadingText("1.母公司政策调整；")` 用
`app.Run` 单独求值返回 `False`（正确），但跑宏后该段仍是「标题 4」。
一度误判为「`Application.Run` 命中了 Normal.dotm 旧宏」，反复清进程重新部署数次无效。

**真根因**：`text = Trim(para.Range.Text)` —— `Range.Text` 末尾带**段落标记 `Chr(13)`**，
而 VBA 的 `Trim` 只去空格 `Chr(32)`，**不吃控制字符**。

| 项目 | `app.Run` 传参 | 流程内 `Range.Text` |
|---|---|---|
| 末尾字符 | `；` | `Chr(13)` |
| `Len()` | 10 | 11 |
| `Right(s,1)` 判据 | 命中「；」→ 排除 | 取到 `\r` → 判据整体失效 |

函数逻辑完全正确，坏在**取值环节**。长度阈值也因此多算 1 个字符。

```vba
' 函数入口先剥控制字符，再 Trim
s = Replace(Replace(Replace(txt, Chr(13), ""), Chr(7), ""), Chr(12), "")
s = Trim(s)
```

`Chr(7)` 是单元格结束标记、`Chr(12)` 是分页/分节符，一并剥掉。

**排查口径**：把同一字符串**同时**用 `app.Run` 传参和从 `para.Range.Text` 取，比对 `Len`；
差 1 就是段落标记。**只看外部求值结果会误判成「宏没生效」**。
注意与陷阱 12（Application.Run 命中全局宏）分开证伪，两者症状相同、根因不同。

### 17. `rFonts` 缺 `eastAsia` ≠ 渲染错（假缺陷，不要"顺手补齐"）

XML 查 `heading 5` 只有 `ascii/hAnsi`、没有 `eastAsia`，看着像漏配；
但 COM 读 `Range.Font.NameFarEast` 实为 **仿宋_GB2312**，渲染完全正确。

**原因**：该样式 `basedOn` 指向 `Normal`（`eastAsia=仿宋_GB2312`），继承生效。
OM 层只把「与继承值不同」的属性落到样式 XML，**不写重复值才是正确做法**。

**判据**：字体是否合规以 **COM 实测 `NameFarEast`** 为准，不要只凭 XML 缺省判缺陷。
同类：`heading 2/3/4` 的 `firstLine` 为空也是继承 `Normal` 的 `firstLineChars=200`，非缺失。

**纪律**：报告缺陷前先解析 `basedOn` 链 + COM 复核，否则会把正确的继承报成缺陷，
再按错误结论去"修"，反而写出冗余重复值。本机此项曾列入待修清单，核验后**撤回**。

### 18. 规范质检器 31/31 全绿 ≠ 合规

本机实测：`qa_docx.py` 报 29 通过 / 0 阻断 / 2 告警（均为惰性主题豁免），
但文档仍存在三类真实缺陷——大纲被长条款污染、一级标题序列断号（缺「三、」）、
`heading 2` 带 `beforeAutospacing/afterAutospacing` 自动段间距。

质检器的 31 项是**有限枚举**，不覆盖增量回归。用户问「还有没有问题」时，
必须再做一遍**原件 vs 产物的增量核验**（分节数、表格段落数、落款右缘、标题序列、大纲污染、
字体显式性、段间距），逐项带实测数值。清单与可复制脚本见
[`references/production-macro-audit-checklist.md`](references/production-macro-audit-checklist.md)。

**报告纪律**：每条问题必须标明 `宏引入` / `原稿自带` / `设计如此待确认`。
本机「缺三、」经回查原件确认是原稿自带，若不分清会让用户以为是宏弄坏的。

---

## 静默化原则

去 MsgBox 不是「全删」，按语义分类处置，详见 [`references/msgbox-silencing.md`](references/msgbox-silencing.md)：

| 类型 | 处置 |
|---|---|
| 完成提示（"已完成 XX"） | 直接删除，状态栏已足够 |
| 前置校验（"文档中没有表格"） | 改 `Exit Sub` 静默退出 |
| 异常处理（ErrHandler） | `Debug.Print` + `Application.StatusBar`，不打断批量流程 |

---

## 交付报告口径

用户说「逐一优化完善」时，报告要**逐条可核对**，不要写散文：

1. 检测结果表（位置 / 原文 / 处置）
2. 改动清单（编号 + 一句说明，标明哪些是用户点名项、哪些是顺手修）
3. 真实执行证据（实跑耗时、断言 PASS/FAIL、哈希校验值）—— 不接受"应该没问题"
4. 交付物绝对路径 + 备份路径
5. 过程异常如实交代（超时、写错的断言），说清根因与已做的处置

---

## 子文件

| 文件 | 内容 | 何时用 |
|---|---|---|
| [`references/vbe-com-injection.md`](references/vbe-com-injection.md) | VBE CodeModule 注入全流程 + 全部踩坑 | 注入/定位工程/回读时 |
| [`references/msgbox-silencing.md`](references/msgbox-silencing.md) | MsgBox 分类处置与替换写法 | 去阻塞弹窗时 |
| [`references/wps-theme-inheritance.md`](references/wps-theme-inheritance.md) | WPS 主题继承实测矩阵与「要紧不要紧」判据 | 产物主题脏 / 方案涉及改模板主题时 |
| [`references/spec-audit-false-positives.md`](references/spec-audit-false-positives.md) | 用规范质检器验收宏产物的误报甄别与语义核验 | 产物要交 GB/T 9704 体系时 |
| [`references/production-macro-audit-checklist.md`](references/production-macro-audit-checklist.md) | 产物增量核验 10 项清单：分节/表格段落数守恒/落款右缘/标题序列/大纲污染/run 级加粗真相/字体继承真相/段间距/只读取证/取值脏排查 | 质检器报通过但用户仍问「还有没有问题」时 |
| [`references/section-break-and-page-setup.md`](references/section-break-and-page-setup.md) | 分节符保护（多节/横向附件）、页面设置职责边界、测试入口改名 | 宏要删段落/空行，或文档有多节时 |
| [`scripts/inject_normal_dotm.py`](scripts/inject_normal_dotm.py) | 副本注入 + 回读 + 哈希回填 | 部署到模板 |
| [`scripts/check_bas.py`](scripts/check_bas.py) | .bas 块结构配平静态校验 | 注入前 |
