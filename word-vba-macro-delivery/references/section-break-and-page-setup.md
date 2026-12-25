# 分节符保护与「页面设置」职责边界

> 适用：宏中有删除段落/空行的逻辑，且目标文档存在多个节（典型：正文纵向 + 附件宽表横向）。
> 本机真实事故：`附件4.某公司2025年组织绩效考核方案.docx`，跑「自动格式化文档」后整篇变横向。

---

## 1. 事故形态

- 现象：正文页跟着附件页一起横向；纸张、页边距全部变成末节的设置。
- 量化特征：`doc.Sections.Count` 由 2 变 1；产物 `word/document.xml` 里 `<w:sectPr` 由 2 处变 1 处，
  且**存活下来的那一个正是末节（横向）**。
- 用户描述往往是「版式变为了横向」，听起来像宏去改了页面方向——**实际宏一行页面设置代码都没有**。

## 2. 根因

分节符不是独立对象，它挂在**段落属性** `w:pPr/w:sectPr` 上。承载它的段落，正文通常只有一个段落标记：

| 探测项 | 实测值（WPS 12.1） |
|---|---|
| `para.Range.Text` | `Chr(12)`，长度 1 |
| `para.Range.Start` | 等于 `Sections(i).Range.Paragraphs.Last.Range.Start` |
| `Range.Sections.Count` | **1**（不能用来判别，会误判为普通段落） |
| `Range.Information(wdActiveEndSectionNumber)` | 2（处于两节交界） |

「删掉只剩段落标记的空行」这条判据（`Len(text) = 1`）与分节符段**天然撞车**，于是分节符被当空行删掉。

> 旁证：表格单元格结束标记是 CR + `Chr(7)`，长度 2，不会被同一判据误删，无需特殊处理。

## 3. 修复（VBA）

删除前登记各节末段，删除时跳过：

```vba
Sub 清理空行()
    Dim secEnds As Object, sIdx As Long, lastPara As Paragraph

    Set secEnds = CreateObject("Scripting.Dictionary")
    On Error Resume Next
    For sIdx = 1 To ActiveDocument.Sections.Count
        Set lastPara = ActiveDocument.Sections(sIdx).Range.Paragraphs.Last
        If Not lastPara Is Nothing Then
            If Not secEnds.Exists(lastPara.Range.Start) Then
                secEnds.Add lastPara.Range.Start, True
            End If
        End If
        Set lastPara = Nothing
    Next sIdx
    On Error GoTo 0

    For i = ActiveDocument.Paragraphs.Count To 1 Step -1
        Set para = ActiveDocument.Paragraphs(i)
        If secEnds.Exists(para.Range.Start) Then GoTo ContinueLoop   ' 保护分节符
        ...
ContinueLoop:
    Next i
End Sub
```

**为什么从后向前删安全**：删除位置永远在当前段落之后，不会改变尚未处理的段落（含已登记的节末段）的 `Range.Start`。
因此不需要每次删除后重建索引。

## 4. 验证（三层，缺一层都不算完）

1. **宏内计时比对**：执行前后各取 `doc.Sections.Count`，并逐节打印 `PageSetup.Orientation/PageWidth/PageHeight`
   （`0`=纵向、`1`=横向）。
2. **产物 XML**：数 `<w:sectPr` 个数与各自 `<w:pgSz>`，确认纵横比与原件一致。
3. **内容未丢**：段落数应只减少「被清理的空行」，表格数不变；抽查各节页边距、`docGrid` 仍在。

## 5. 测试注入的宏时：入口必须改名

`Application.Run("自动格式化文档")` 会**优先命中 Normal.dotm 的全局宏**。
注入到测试文档 VBProject 里的同名 Sub 不会被执行——现象是「改了半天没效果」，极易误判为修复失败。

```python
code_test = code.replace("Sub 自动格式化文档()", "Sub 自动格式化文档_v22()", 1)
assert "自动格式化文档_v22" in code_test
comp.CodeModule.AddFromString(code_test)
app.Run("自动格式化文档_v22")
```

同理，**校验模板里有没有新代码时不要搜 `vbaProject.bin`**（MS-OVBA 压缩，字符串搜不到，是假阴性）：
copy 到 Temp → COM 只读打开 → 读 `VBComponents("ThisDocument").CodeModule.Lines()` → 断言版本号与新增标识符。

## 6. 「页面设置」不在格式化宏的职责内

`自动格式化文档` 只处理字体/字号/缩进/行距/表格，**从不动 PageSetup**。因此：

- 页边距保留原文（本机该附件为上下 1440、左右 1803 twips），质检器报「页面尺寸不符」是**真实偏差不是缺陷**；
- 不要为了这条红字去给宏加 PageSetup —— 强制统一会波及制度类等其它文档；
- 正确做法是**报给用户定夺**：是否加「仅公文类型才套标准页边距（上 3.7 / 下 3.5 / 左 2.8 / 右 2.6 cm）」的开关。

同类还有两个「宏本来就不管」的项，报出来比偷偷改好：

| 项 | 现状 | 建议 |
|---|---|---|
| 落款对齐 | 继承正文左缩进，未右对齐 | 新增「末两段识别为落款 → 右对齐」 |
| 表格内字体 | 设了 `.Range.Style = wdStyleNormal`，但 run 级硬编码（宋体 10pt）优先生效 | 需显式清 run 级字体才统一 |

## 7. 写 VBA 正则时的转义事故（本机真实发生）

用 patch/write_file 直接写 `"^[` + 反斜杠 + `s　` + 反斜杠 + `t` + 反斜杠 + `n` + 反斜杠 + `r]+$"` 这类字面量时，
工具转义层会把**反斜杠 + r** 变成真实回车，字符串当场跨行，VBA 编译失败。

两条对策：

1. **简化正则**：VBScript 的 `\s` 已涵盖空格/制表/换行/回车/换页，字符类里只需再补全角空格，
   不必显式列 `\t\n\r`；
2. **脚本化写回 + 断言**：用 Python 以 `BS = chr(92)` 拼 pattern，写回后断言
   「Pattern 行不含真实回车」「全文孤立 CR 数为 0（`count(CR) == count(CRLF)`）」。

一旦写坏，不要在原行上反复 patch（越补越乱）：定位 `Sub 名称` 到其 `End Sub`，**整段重建**再写回。
