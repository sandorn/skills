# WPS 文档主题继承行为（实测）

> 适用：宏排版 / 模板改造后，产物 `theme1.xml` 仍带日文底子（`游明朝`/`游ゴシック`/`Calibri`），
> 或需要判断「主题脏」到底会不会影响渲染。
> 实测环境：WPS Office 12.1.0.29158 / 12.1.0.28488，ProgID `KWPS.Application`。

## 一、症状

模板 `Normal.dotm` 本体的主题是干净的，但用它新建的文档主题是脏的：

| 部件 | Normal.dotm 本体 | 新建文档 |
|---|---|---|
| `majorFont` ea | 方正小标宋简体 | **空** |
| `minorFont` ea | 仿宋_GB2312 | **空** |
| `Jpan` 回退 | 黑体 / 仿宋_GB2312 | **游ゴシック Light / 游明朝** |
| `latin` | Times New Roman | Calibri Light / Calibri |

## 二、实测矩阵：哪些路径能治

| 尝试 | 结果 |
|---|---|
| `Documents.Add()` 无参 | 脏 |
| `Documents.Add(Normal.dotm)` 显式指定 | **脏**（不继承） |
| `Documents.Add(同内容、改名的 .dotm 副本)` | **干净** ✔ |
| 改 `document theme/WPS.thmx`（应用默认主题） | 脏（不是来源） |
| `Application.SetDefaultTheme(...)` | 参数签名不可用 |
| `ActiveDocument.ApplyTheme(...)` | 调用返回成功但**产物零变化** |
| `ActiveDocument.DocumentTheme.ThemeFonts` | 对象模型不存在 |

**结论**：WPS 对「名为 `Normal.dotm` 的默认模板」做了特殊处理——样式/宏照常加载，
但 `theme1.xml` 被替换为内置默认。文件名/路径一变（同内容副本）就能正常继承，
说明**文件内容本身没问题，改 dotm 内容无法绕开该特例**。

`游明朝`/`游ゴシック` 只以 UTF-16 形式命中 `office6/wpscore.dll`，不在可改的 `*.thmx` / `theme fonts/*.xml` 资源里。

## 三、关键判据：主题脏不等于渲染错

先查产物里到底有没有引用主题字体。**引用数为 0 时，主题空槽永远不会被用到**：

```python
import zipfile, re
z = zipfile.ZipFile(path)
st = z.read("word/styles.xml").decode("utf-8", "ignore")
print("*Theme 引用数:", len(re.findall(r'Theme="', st)))          # 期望 0
m = re.search(r"<w:docDefaults>(.*?)</w:docDefaults>", st, re.S)
print("docDefaults:", re.search(r"<w:rFonts[^/]*/>", m.group(1)).group(0) if m else "无")
```

若 `*Theme` 引用数为 0 且 `docDefaults` 已显式中文字体，则：

- 各级样式用的是显式字体名（仿宋_GB2312 / 方正小标宋简体 / 黑体 / 楷体_GB2312），
- 主题的 `a:ea` 空槽与 Jpan 日文回退**永远不会被触发**，
- 实际渲染正确，只剩规范质检器的防御性拦截（见 `spec-audit-false-positives.md`）。

## 四、可靠解

**产物落盘后用包级修复**，这是唯一实测有效且不依赖 WPS 对象模型的办法：

```bash
python ~/.cc-switch/skills/officialdocuments/scripts/fix_theme_fonts.py "输出.docx"
```

该脚本的修复目标（major ea=方正小标宋简体、minor ea=仿宋_GB2312、Jpan=黑体/仿宋）
与公文模板本体完全一致，实测 2 项主题阻断立即转为通过。

## 五、场景提醒

用户日常多是「打开既有 docx → 跑宏」：此时主题来自**原文档自身**，
与任何模板无关。所以**改模板对这条链路天然无效**，只能走落盘后修复。
