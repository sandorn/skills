# Word / WPS COM 提取与侦察（.doc / .docx 通用）

本机无 MS Office，COM 一律用 WPS 的 `Word.Application`（文字）。Excel 是 `KET.Application`，别混用。
Python 侧用 `uv run --with pywin32 python script.py`，不装包。

> 本 skill 的 `SKILL.md` 在「渲染复核」一节引用过本文件名 —— 它就是这里。

## 1. 逐段提取文本 + 段落样式（侦察第一步）

```python
# -*- coding: utf-8 -*-
import win32com.client as wc

src = r"C:\path\to\稿件.doc"
app = wc.Dispatch("Word.Application")
app.Visible = False

try:
    doc = app.Documents.Open(src, ReadOnly=True)
    out = []
    for i, p in enumerate(doc.Paragraphs, 1):
        t = p.Range.Text.replace("\r", "").replace("\x07", "")
        out.append(f"[{i}][{p.Style.NameLocal}] {t}")
    out.append("=== SECTIONS ===")
    for s in doc.Sections:
        ps = s.PageSetup
        out.append(f"pageW={ps.PageWidth} pageH={ps.PageHeight} "
                   f"mL={ps.LeftMargin} mR={ps.RightMargin} "
                   f"mT={ps.TopMargin} mB={ps.BottomMargin}")
    with open(r"C:\path\to\_提取结果.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print("WROTE")
finally:
    doc.Close(False)
    app.Quit()
```

要点：
- `ReadOnly=True` —— 侦察阶段绝不写入。
- 段落文本结尾带 `\r`，表格单元格文本带 `\x07`，**都要剥掉**再比较。
- 中文在 COM 里进出不乱码，但结果仍落 UTF-8 `.txt` 再 `read_file` 读（GBK 终端坑）。

## 2. 逐段格式侦察（决定要不要克隆段落）

```python
for i, p in enumerate(doc.Paragraphs, 1):
    f, pf = p.Range.Font, p.Format
    print(f"[{i}] {f.Name}/{f.NameFarEast} {f.Size} b={f.Bold} "
          f"al={pf.Alignment} fi={pf.FirstLineIndent} li={pf.LeftIndent} "
          f"ls={pf.LineSpacingRule}/{pf.LineSpacing} "
          f"sb={pf.SpaceBefore} sa={pf.SpaceAfter}")
```

常见的 `Alignment` 取值：`0`=左对齐、`1`=居中、`2`=右对齐、`3`=两端对齐。
`LineSpacingRule`：`0`=单倍、`4`=固定值（此时 `LineSpacing` 是磅数）、`5`=多倍。
`FirstLineIndent` 单位是磅；16pt 正文的 2 字符缩进 = `32`。

> ⚠️ **`NameFarEast` 为空字符串是「字体槽位没落上」的信号**，不是显示问题。
> 见 SKILL.md「COM 改中文文档的三个实测坑」第 1 条 —— 用整段 Copy/Paste 克隆来修，不要只重设 `Font.Name` 了事。

## 3. 导出为文本（供 `search_files` / `grep` 检索）

`.doc` 直接搜不到中文，需先转文本：

```python
doc.SaveAs2(r"C:\path\to\out.txt", 2)   # 2 = wdFormatText
```

⚠️ **导出的 txt 是 GBK 编码**（`file` 报 `ISO-8859 text` 即是判据），
中文在 `search_files` / `grep` 里搜不到，必须先 **`iconv -f GBK -t UTF-8 out.txt`** 转码。

## 4. 一次性扫描整个目录下的 `.doc`

```bash
uv run --with pywin32 python - <<'PY'
# 逐文件在循环里 Dispatch/Open/提取/Close，最后一个 app.Quit()
PY
```
注意：**一个 `Word.Application` 实例循环复用**，不要每个文件起一次 —— 起停开销大且易残留进程。

## 5. 保存与复核

```python
doc.SaveAs2(src, FileFormat=0)   # 0 = wdFormatDocument，保持 .doc 不升级
```

存后复核：

```python
doc.Repaginate()
doc.ComputeStatistics(2)   # 页数
doc.ComputeStatistics(0)   # 字数
doc.ComputeStatistics(3)   # 字符数
```

**必须回读复核**，不能只看脚本退出码。

## 6. 进程与锁

- 脚本务必用 `try/finally` 包住 `doc.Close(False)` + `app.Quit()`，否则残留 `WINWORD.EXE` / `wps.exe`。
- 目录里出现 `~$` 开头的文件 = 文档正被编辑，别硬写，先让用户保存关闭。
- `Documents.Open` 报 "used by another process" 同上处理。

## 7. PowerShell 变体（用户偏好 PS7 + Here-String）

```powershell
$app = New-Object -ComObject Word.Application
$app.Visible = $false
$doc = $app.Documents.Open($src, $false, $true)   # 第三参 = ReadOnly
$doc.SaveAs2($out, 17)                            # 17 = wdFormatPDF
$doc.Close(0); $app.Quit()
```

- 复杂脚本先落地 `.ps1` 再 `pwsh -NoProfile -File` 执行，**禁止单行内联**。
- 写 `.ps1` 时**勿用跨行 `.Replace` 链式调用**（会被断成两条语句），改独立变量逐行赋值。
- ⚠️ PowerShell 里 **`$pid` 是只读内置变量**，循环变量别叫 `$pid`。
- 文件 IO 一律带 `-Encoding UTF8`；禁止 `>` 重定向写中文。
