# WPS Normal.dotm：版式国标化 + VBA 宏维护（实修记录 2026-11）

本机环境事实（2026-11-05 实测）：

- `Word.Application` 与 `KWPS.Application` **两个 ProgID 都被 WPS 接管**，COM 报产品名 “Microsoft Word”、版本 12.0。
- `NormalTemplate.FullName` 恒为 `%APPDATA%\Kingsoft\office6\templates\wps\zh_CN\Normal.dotm`；这是**唯一生效**的默认模板。
- 两个备用副本：`%APPDATA%\Microsoft\Templates\Normal.dotm`、`%APPDATA%\Kingsoft\office6\templates\kpluginwrapper\zh_CN\Normal.dotm`（后两者内容全等，但与生效版的 `vbaProject.bin` 二进制不同）。
- 该 Normal 的设计：heading 1-4（styleId 2/5/7/9）通过 `basedOn` 挂接到 `公文1级/2级/3级/4级`（styleId 3/6/8/10）继承中文字体。改 heading 的字体要么改被挂接的公文样式，要么显式写 `rFonts`。
- `kpluginwrapper` 是 WPS 插件框架（`addons\kpluginwrapper\kpluginwrapper.dll`）的宿主模板区，**不建议删除**：路径硬编码在闭源 dll 内，删后要么自动重建（丢国标改造）要么插件报错。

## 一、部件级手术（保留宏）

```python
# theme1.xml：major/minor 的 a:ea 空槽 + 回退槽 + latin/cs
spec = {
    "majorFont": dict(ea="方正小标宋简体", latin="Times New Roman", cs="Times New Roman",
                      fb={"Jpan": "黑体", "Hang": "黑体", "Hans": "黑体", "Hant": "黑体"}),
    "minorFont": dict(ea="仿宋_GB2312", latin="Times New Roman", cs="Times New Roman",
                      fb={"Jpan": "仿宋_GB2312", "Hang": "仿宋_GB2312",
                          "Hans": "仿宋_GB2312", "Hant": "仿宋_GB2312"}),
}
```

- `styles.xml`：`docDefaults` 的 `rFonts` 若是 `asciiTheme/minorEastAsia` 之类引用，改成显式（中文 eastAsia + 西文 TNR），避免隐式回退；各样式 `rFonts` 统一为 `eastAsia=中文字体` + `ascii/hAnsi/cs=Times New Roman`，并清掉 `asciiTheme`/`cstheme` 等主题属性。
- `document.xml` 的 `sectPr`：页边距 `top=2098 bottom=1985 left=1588 right=1474`（twips，即 37/35/28/26mm）；`docGrid type="lines" linePitch="312"`（与 `gb_gongwen.py` 一致）。
- `fontTable.xml`：删掉零引用的 `Calibri` / `Arial` / `Calibri Light` 登记（先算全包引用，别误删仍在用的）。
- 写回时必须**逐部件原样透传**，只替换上述几个 XML；`vbaProject.bin`、`vbaData.xml`、`[Content_Types].xml` 不动。写完后断言 `md5(new.vbaProject.bin) == md5(old.vbaProject.bin)`。

复验要点（三副本都要跑）：ZIP `testzip()`、全部 XML 可解析、`[Content_Types].xml` 含 `macroEnabledTemplate.main+xml`、各样式 `rFonts`、主题 `ea` 非空、`pgMar`、`docGrid`。

## 二、改 VBA：副本写入 + 回填

```powershell
# 1) 复制模板到 Temp
Copy-Item $tpl "$env:LOCALAPPDATA\Temp\vt\work$n.dotm" -Force
# 2) 可写打开副本（不要直接开真模板，会被 WPS 占用卡死）
$doc = $app.Documents.Open($tmp, $false, $false)
# 3) 按 FileName 精确匹配工程（列表里会出现两个同名 Normal 工程）
for ($i=1; $i -le $app.VBE.VBProjects.Count; $i++) {
    $pr = $app.VBE.VBProjects.Item($i)
    if ($pr.FileName -eq $tmp) { $target = $pr; break }
}
$cm = $target.VBComponents.Item("ThisDocument").CodeModule
$cm.DeleteLines(1, $cm.CountOfLines)
$cm.AddFromString($code)      # 整段代码一次传入
$doc.Save(); $doc.Close($false)
# 4) 结束后台 wps（MainWindowHandle -eq 0）后覆盖回原位
Copy-Item $tmp $tpl -Force
```

坑：

- `$doc.VBProject` 会因“信任对 VBA 工程对象模型访问”而挂起；用 `$app.VBE.VBProjects`。
- 直接 `Documents.Open($真模板)` 在 WPS 驻留时卡住；先改副本。
- 自己的 COM 实例也会把 Normal 锁住 → 回填前先 `Quit()` 并结束无窗口 `wps` 进程（先判 `MainWindowHandle -eq 0`）。
- `$app.VBE.ActiveVBProject` 在新建文档场景可能仍指向模板工程，注入诊断代码会污染模板；用后必须核对 `CountOfLines`。
- 读回比对：`$cm.Lines(1, $cm.CountOfLines)` 与源文件逐行比（忽略行尾空白），确认 0 差异且中文未乱码。

## 三、宏审计清单（PPA-Universal 公文排版宏，17 个过程）

发现并修复的缺陷（判据可复用）：

| 级 | 缺陷 | 判据 / 修法 |
|---|---|---|
| P0 | `千分位格式化` 的 `[0-9]{4,}` 把 `2026年` 打成 `2,026年`；`Val("1,234")` 截断成 `1` 毁数据 | 用 RegExp 匹配独立数字，后置断言排除 `[年月日号条款项章节篇]`、小数、百分号；先 `Replace(",","")` 再 `CDbl`，可重复运行 |
| P0 | 非捕获组 `(?:...)` 不支持 → 抛错被 `On Error` 吞掉 | 全改捕获组；`SubMatches` 0-based，注意分组位移 |
| P0 | 普通公文主标题被降级为正文 | 首个非空段（在首个编号标题之前）→ `Heading1` |
| P0 | 正则写了双反斜杠 `\\d` | 字符类里实际不含数字，`第1章` 永远识别不到 |
| P1 | 出错跳 Cleanup 时未 `EndCustomRecord` | 模块级 `mUndoStarted` 标记，Cleanup 里兜底结束 |
| P1 | `.NameAscii = 中文字体` | 西文/数字应 `Times New Roman`，东亚才设中文字体 |
| P1 | 样式名硬编码中文 | 内置常量（-1/-2…）+ 中文名兜底 |
| P1 | 三级标题未加粗；`1.5亿` 被误判为三级标题 | 按国标加粗；正则加 `(?!\d)` |
| P1 | 章节体标题“居中 + 首行缩进”错位 | 居中时同步清 `FirstLineIndent` / `CharacterUnitFirstLineIndent` |
| P2 | 三个副本表格参数不一致（10/12pt、行距 12/14、表头黑体、底纹深浅） | 以最新版为基准统一 |

验证顺序（照抄可用）：① 静态结构检查（Sub/Function、If/End If、For/Next、With、括号配对）→ ② 写入副本 → ③ COM 读回逐行比对 → ④ `$app.Run("无 MsgBox 的宏")` 验证编译 → ⑤ 用具体文本实测效果（如 `收入1234567元` → `收入1,234,567元`）。

注意：`自动格式化文档` 这类主入口中途有 `MsgBox`，会阻塞自动化，无法端到端自动跑完——改为逐个子过程验证编译与运行，主入口交用户手工点一次。

## 四、已知边界

- `千分位格式化` 会对 8 位以上连续数字（如压紧日期 `20260604`）加千分位；金额与普通数字正常。
- 宏安全策略若禁止运行宏，`$app.Run` 会抛错而非静默。
