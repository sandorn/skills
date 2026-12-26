# WPS 新建文档主题硬编码：实测记录与 .dotx 载体解法

> 2026-11，WPS Office 12.1.0.29158（中文版，本机无 MS Office，`KWPS.Application` 接管）。
> 触发场景：`word.bas` 公文宏（`自动格式化文档`）产物被版式质检判主题不合格。

## 一、现象与本体对照

| 位置 | majorFont | minorFont |
|---|---|---|
| **Normal.dotm 本体** `word/theme/theme1.xml` | ea=方正小标宋简体, Jpan=黑体 | ea=仿宋_GB2312, Jpan=仿宋_GB2312 |
| **新建文档（含宏新建）** | ea=空, Jpan=游明朝 Light, latin=Calibri Light | ea=空, Jpan=游ゴシック Light, latin=Calibri |

模板本体是干净的 → 问题不在模板内容，而在“用 Normal 新建”这条路径。

## 二、六组实验（结论：只有第三条路通）

| # | 尝试 | 结果 |
|---|---|---|
| 1 | 改写 `office6/document theme/WPS.thmx` 内的主题字体 | 新文档仍日文底子 → 无效（已回滚，且改动会外溢全局） |
| 2 | `Documents.Add()` 无参 | 日文底子 |
| 3 | `Documents.Add(-同内容改名的 .dotm 副本)` | **主题干净** ✅ 说明文件内容没问题 |
| 4 | `Documents.Add(Normal.dotm)` 显式指定原路径 | 仍日文底子 → 默认模板被特例化 |
| 5 | `Document.ApplyTheme(公文.xml / 公文.thmx / 主题.thmx)` | 返回成功但零效果 |
| 6 | `Document.DocumentTheme.ThemeFonts` | 对象模型缺失（WPS 未实现），不可写 |

**硬编码位置**：对 `office6` 下 6810 个文件做 UTF-8 / UTF-16LE 双编码扫描，`游明朝`/`游ゴシック`
**仅以 UTF-16 命中 `wpscore.dll` 与 `etcore.dll`**；`document theme/theme fonts/*.xml` 里只有日文 `ＭＳ Ｐゴシック`（那是另一套，不是产物里的字形）。
即：默认主题是程序内置的，不是可改的磁盘资源。

## 三、解法：派生无宏 `.dotx` 作新建载体

保留：`word/styles.xml`（公文样式体系）、`word/settings.xml`（`themeFontLang eastAsia=zh-CN`）、
`word/theme/theme1.xml`（干净字体方案）、`word/document.xml` 的 `sectPr`（pgMar/docGrid）、`fontTable`。
剥离：`word/vbaProject.bin`、`word/vbaData.xml`、`word/_rels/vbaProject.bin.rels` 及
`[Content_Types].xml` 里对应的两个 `Override` 与 `.bin` 的 `Default`。
改类型：`/word/document.xml` 的 ContentType 改为
`application/vnd.openxmlformats-officedocument.wordprocessingml.template.main+xml`。

正文清空但**必须保留 `sectPr`**，否则页边距与文档网格丢失：

```python
m = re.search(r"<w:sectPr\b.*?</w:sectPr>", xml, re.S)
head = re.search(r"<w:document\b[^>]*>", xml).group(0)
new = head + "<w:body>" + (m.group(0) if m else "") + "</w:body></w:document>"
```

同时要清掉 `word/_rels/document.xml.rels` 里指向 vba 部件的 `<Relationship>`，否则引用悬空。

落点：`%APPDATA%/kingsoft/office6/templates/`，命名建议 `<单位>公文模板.dotx`。

## 四、验证口径（必须端到端，不能只看结构）

1. **结构自检**：无 `*vba*` 部件、主文档类型含 `template.main+xml`、`theme1.xml` 不含 `游明`/`游ゴシック`。
2. **端到端**：`Documents.Add(模板)` → 填正文 → `app.Run("自动格式化文档")` → `SaveAs2(dst, 16)` → `Close(0)`。
3. **看产物 theme1.xml**：期望 `ea=方正小标宋简体 / 仿宋_GB2312`、`Jpan=黑体 / 仿宋_GB2312`、`latin=Times New Roman`。
4. **跑版式质检**：本机实测 31 项全过（0 阻断 0 告警）；对照组（同内容用默认 Normal 新建）为 6 项阻断。

## 五、WPS COM 自动化的两个操作坑（本次踩到）

- 脚本结束的 `app.Quit()` 对“新建未存盘的虚拟文稿”可能挂起 → 用 `DispatchEx` 起独立会话、
  存盘后先 `doc.Close(0)` 再 `Quit()`；收尾用 `Get-Process wps | Where MainWindowHandle -eq 0 | Stop-Process -Force`
  清僵尸（**只杀无窗口的**，别动用户正在编辑的实例）。残留僵尸会让后续 COM 调用莫名超时。
- 不要对**真实** `Normal.dotm` 直接 `Documents.Open` 做写入验证：WPS 把它当活动模板锁住，会卡在占用提示。
  验证用“副本 + 哈希等价”替代。
