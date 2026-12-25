---
name: officialdocuments
version: 2.5.0
description: "起草、修改和排版央国企正式公文（请示、报告、通知、函件等）。"
tags: [official-documents, 公文, 正式文档, 央国企, 报告]
category: document
linked_files:
  references:
    - references/templates.md
    - references/examples.md
    - references/errors.md
    - references/workflow.md
    - references/format-spec.md
    - references/checklist.md
    - references/vocabulary.md
    - references/diff_docx_parts.md
    - references/gongwen-draft-optimization.md
    - references/staffing-and-headcount-plan.md
  scripts:
    - scripts/gb_gongwen.py
    - scripts/gb_post_process.py
    - scripts/qa_docx.py
    - scripts/fix_theme_fonts.py
    - scripts/make_gongwen_dotx.py
---


> **过程文件位置（2026-12-25 起）**：本文提到的 `历史版本备份/`、临时 md 源稿、一次性脚本、渲染件，一律写入 `C:/Users/Administrator/Documents/_过程文件/`，按分区存放：`历史版本备份/<项目>/<原相对路径>/`（改稿基线与旧版）、`源稿md/<项目>/<原相对路径>/`（docx 的 md 输入）、`脚本/<年月>/`、`临时/`（探针输出与渲染件，可整目录清空）。**不得再在 `中言地产/`、`子管/` 等业务目录下新建《历史版本备份》或放过程文件**，也不要依赖 Hermes scratch（空闲 24h 自动清理）。规则详见该目录 README.md。

# 公文 Skill

## 角色

资深央国企公文写作专家。遵循"先建文件→再写正文→对话仅摘要"原则。

---

## 触发词与文种

| 触发词 | 文种 | 行文方向 | 结尾用语 |
|--------|------|----------|----------|
| 请示、申请、恳请批复 | 请示 | 上行，一文一事，事前行文 | 妥否，请批示 |
| 报告、汇报、情况 | 报告 | 上行，陈述性，不可夹带请示事项 | 以上报告如无不妥，请审阅 |
| 通知、印发、批转 | 通知 | 下行 | 特此通知 |
| 函、商洽、询问、答复、提示函 | 函/提示函 | 平行（不相隶属机关） | 如蒙同意，请即函复 / 特此函告 |
| 建议书、建议、优化建议、改革建议 | 建议书 | 上行 | 以上建议请审阅 |
| 检查报告、督导检查、安全检查 | 检查报告 | 上行/下行 | 请按整改要求落实 / 以上报告请审阅 |
| 修改/精简/扩充/结构重整 + 公文 | 公文编辑 | — | 须输出改动说明 |
| /公文 | 显式调用 | — | — |
| 制度、管理办法、实施细则、管理规定、管理总则 | 内部管理制度 | 内部 | 章/条结构，非公文六要素 |

> **严禁"请示报告"叠用。** 向不相隶属机关禁用"请示"，下行禁用"请示"。

### 不触发场景

网页文章/公众号推文、普通邮件/会议纪要、学术论文/商业计划书、纯文字润色（无文种触发词）、用户明示不用公文格式、仅询问规范知识——以上不触发本 skill。

---

## 核心规则

1. **先建文件再写作** — 创建 `公文_<文种>_<事由简称>.md`，全文写入文件；对话仅输出 ≤5 行摘要
2. **一文一事** — 请示类多个独立事项 → 拆分为多份
3. **待确认项必须列出** — 不确定的数据/人名/日期用 `XX` 占位，列入 `## 待确认事项`
4. **格式不合格必须返工** — 回到 `format-spec.md` 重新生成，不解释
5. **交付前必须质检** — `.docx` 产物必须运行 `scripts/qa_docx.py` 并在回复中报告结果。CRITICAL/ERROR 项必须全部通过。
6. **文种定详略——事项请示不写实施方案内容** — 请示正文只写需要上级拍板的事项：建设/办理必要性、范围（主体与边界）、功能或方案的概述、投资控制数及其构成、资金列支口径、采购方式、结尾请求句。功能模块清单表、人天与单价明细、服务器规格与备案/证书配置、逐周进度表与交付物、风险防控、组织保障、切换安排等实施层内容一律下沉附件，正文用一句概述＋「详见附件」承接。用户提示「这不是实施方案，是事项请示」即按本条砍细节，不辩解、不保留表格。控制数只给合计上限与构成，行项金额留在附件。
7. **改版先留底再覆盖** — 重新生成同名 `.docx` 前，先 `cp` 上一版到 `历史版本备份/<题名>_<说明>_<日期>.docx`（用户手改版必须留底，覆盖后不可还原），md 与配套「待确认事项」同法处理。`write_file` 拒写此前仅分页读过的文件：把旧稿 `mv` 进 `历史版本备份/` 再写新文件，一次动作同时满足守卫与留底要求。
8. **「全面核验／检查逻辑与矛盾」类指令＝只报不改** — 先重新 dump 现稿并重测上轮列过的缺陷（用户手改往往已自行修掉，复述旧结论即误报），再做机器勾稽：逐格重算分档/上限规则、表体分组加总对账正文宣称的合计、`第X条／附件X` 引称与标题集合做差、同义称谓与套话整句计数、`w:ins`/批注/Markdown 残留扫描。交付按五段编号：通过项（带实测数字）→ 必须改（每条附可直接落句的改写）→ 建议修 → 冗余 → 需你拍板。**凡数值、时限、比例、定义门槛与上一版母本一致的，一律不列为问题**，只报不一致处并给依据；要改哪几处等用户回编号，不抢先动文档。细则见 `references/checklist.md`「制度文稿（正文条款＋附件表格）全面核验」。
9. **用户手改稿即新基线——只减不增** — 收到「重新读取文件、理解我的风格再优化」类指令时，以手改 `.docx` 提取文本为唯一基线；用户删掉的内容（结尾请求句、附件项、实施细节小节、表格）一律不得补回，**同一内容被删第二次即定论**。只做语言层（去重复、因果衔接、计数词与实际项数一致、父标题涵盖并入的子项）与版式层（附件分行、编号、成文日期更新）修改，改动控制在个位数处并逐处列明。确有自洽缺口（正文控制数缺附件支撑、口径缺失）只在回复里单列一句提示并标注「可删／可补附件」，不动文档。细则见 skill `document-draft-preflight` → `references/manual-edit-qc.md`（`skill_view('document-draft-preflight','references/manual-edit-qc.md')`）。

### 工作流

1. 创建 md 草稿 → 查阅 `references/templates.md` → 用 `references/checklist.md` 自检
2. 导出 docx：`python scripts/gb_gongwen.py "输入.md" "输出.docx" [--author "机关" --date "日期"]`
3. 后处理：`uv run --with lxml python scripts/gb_post_process.py "输出.docx"`（主送顶格/附件分行/页码 footer/表格重排，全自动探测、原地修改；三行落款加 `--sign-dept "部门"`）
4. 质检：`python scripts/qa_docx.py "输出.docx" [--format json]`
5. 制度类不传 `--author --date`（内部管理制度不需要落款）

---

## 子文件

| 文件 | 用途 |
|------|------|
| `references/templates.md` | 文种模板 |
| `references/vocabulary.md` | 词汇库、句式 |
| `references/examples.md` | 各文种完整示例 |
| `references/errors.md` | 常见错误与修正、脚本陷阱 |
| `references/workflow.md` | 起草流程与导出 |
| `references/format-spec.md` | GB/T 9704-2012 排版参数 + 10 项交付质量门（含「附件说明」分行与悬挂缩进落法） |
| `references/checklist.md` | 发文前自检清单；含**制度文稿（正文条款＋附件表格）全面核验**节：逐格重算、加总对账、引称做差、术语与冗余计数、母本比对、只报不改的五段报告结构 |
| `references/diff_docx_parts.md` | 包级修复后的「内容零影响」验证脚本与判定标准 |
| `references/gongwen-draft-optimization.md` | **既有草稿「完整优化」工作流**（文件名/标题/正文）：前置审计→佐证提取→请示要素补齐清单→语病对照表→三行落款外科补行脚本→改动说明表交付 |
| `references/staffing-and-headcount-plan.md` | **岗位／编制／定岗类方案**：花名册与分工表取证清单、七节结构模板、内控落点速查、数字自洽校验 |
| `scripts/gb_gongwen.py` | Word 排版引擎（纯 XML+zipfile） |
| `scripts/gb_post_process.py` | **通用后处理（零配置）**：主送顶格（自动探测）/附件分行/页码 footer/表格定宽重排（`--spec` 自定义列宽）/三行落款（`--sign-dept`）；替代各项目 post_process 副本 |
| `scripts/qa_docx.py` | 产物质检工具（31 项自动化检查）；样式名经 `STYLE_NAME_MAP` 归一化匹配 |
| `scripts/fix_theme_fonts.py` | 存量 docx 主题字体修复（MS 明朝/ja-JP/裸 Courier） |
| `scripts/normalize_style_names.py` | 存量 docx 样式名统一（`公文标题/公文1级/…` → `公文：标题/公文：一级标题/…`）；默认只报告，`--fix` 留 `.styles-bak.docx` |
| `scripts/make_gongwen_dotx.py` | 由 Normal.dotm 派生无宏公文模板 `.dotx`（绕开 WPS 内置日文主题底子）|

---

## 脚本已知陷阱

- **`--author` `--date`** 会生成落款——内部管理制度传这两个参数会在末尾插入公司名称和日期，制度类应省略。
- **公司名称行**：md 第一行如果是公司全称标题头（如 `# XX公司`），是标题组成部分而非落款，不应删除。传入 `--title` 时脚本会自动处理。
- **Markdown 残留**：`gb_gongwen.py` 已内置 `_strip_markdown_inline()` 清理 `**` / `__` / `---`，qa_docx.py 会兜底验证。
- **制度编号重置**（2.3.1+）：`_xml_document()` 遇到**行首**"第X条"的正文段落自动重置二级/三级计数器，避免跨条连续编号 bug。
- **标题层级靠中文编号识别，不认 `#` 语法**：`H1_RE`/`H2_RE`/`H3_RE` 匹配的是"一、xxx"/"（一）xxx"/"1. xxx"。喂入 md 时必须保留中文编号（编号值可任意，脚本会重排），**不能只留 `##` 标记**——否则整篇降级为正文，标题样式全部丢失。
- **编号由脚本重排**：无需在 md 中算好编号，写"（一）"占位即可；一级标题会重置二级计数器。
- **Markdown 有序列表会变三级标题**：`1. xxx` 被识别为样式16并参与全局三级编号。正文中的并列说明若不想进标题层级，改用"其一，""第一，"等表述。
- **Windows CRLF**：脚本已用单反斜杠 `\r\n`/`\n` 分割；修改后必须在 Windows 原生 Python 验证 CRLF 输入。
- **质检报错先辨真伪**：`qa_docx.py` 的编号连续性检查曾有三处误报（正文引用"第七条"、一级标题未识别为边界、表格金额被当编号），均已在 2.3.2 修复。若再遇编号类报错，先按 `references/errors.md` 第九节的排查脚本定位，确认是文档问题还是检查器缺陷，**不要为了让质检通过而改动本身正确的文档**。
- **项目特定约束**（如人员规模、部门名称、弹性措辞等）→ 查阅项目工作目录下的 `AGENTS.md`，不在本 skill 内维护。
- **二级标题 >10 项必须验证编号**（2.3.2+）：脚本 `cn_num()` 支持 1-99 中文序号。生成后 grep `^\（\d+\）` 检查标题行，确认无 `（11）（12）` 残留（正文款项 `（1）` 属正常）。详见 `references/errors.md` 第九节缺陷4。
- **MS 明朝是包级污染**（2.4.0+）：`gb_gongwen.py` 已显式输出 settings.xml/theme1.xml，东亚 ea 槽位非空、`themeFontLang=zh-CN`。**存量带雷 docx**（原文件自带，不只新增段）用 `python scripts/fix_theme_fonts.py "稿件.docx"` 原地修复（自动留 .bak）；qa_docx 新增「第三·五层」6 项拦截。详见 `references/errors.md` 第九节缺陷5。
- **python-docx 默认模板产物同雷**（2026.12 欢瑞决策表实测）：python-docx 自带 default 模板的 theme1.xml 空 `a:ea` 槽＋Jpan→「ＭＳ 明朝」回退、settings.xml `themeFontLang ja-JP`、styles.xml docDefaults 带 `eastAsiaTheme` 引用（非惰性主题）——凡未显式指定东亚字体的文本在 WPS 中即显示 MS 明朝，且用户 WPS 手改重存会原样保留该底子。python-docx 直建的表单/表格类产物交付前一律跑 `fix_theme_fonts.py`（先 `-o` 测试稿＋部件字节比对＋全文逐字 diff 验证内容零影响，再原地修复），qa 第三·五层复查；**不因未走 gb_gongwen 引擎而豁免**。**根治资产**：`assets/python_docx_clean_template.docx`——python-docx 默认模板经 fix_theme_fonts 清洗固化（ea 槽＝方正小标宋简体/仿宋_GB2312、Jpan 槽改中文字体、themeFontLang＝zh-CN、裸 Courier 清零，已端到端复扫验证）；直建脚本一律 `Document(<skill_dir>/assets/python_docx_clean_template.docx)` 起步，杜绝带雷出生；忘用模板的存量产物照跑 fix_theme_fonts.py 兜底。注意 python-docx 的 `font.name` 只写 ascii/hAnsi 两槽、**不写 eastAsia**（中文渲染只看 eastAsia 槽），run 级必须补 `rFonts.set(qn('w:eastAsia'), 字体)`。另：officecli（1.0.152 实测）`create` 产物为 zh-CN 原生干净底子（a:ea＝等线、themeFontLang＝zh-CN、docDefaults 显式字体零 *Theme 引用），无此雷，可放心直建。officecli 边界（2026-12 实测）：目标文件被 WPS 占用即报错；驻留模式下非 officecli 程序读取前必须 `officecli close`；`validate` 对 python-docx 系文件报模板固有 schema 噪声（uiPriority/themeFontLang 顺序，Word/WPS 容忍）不当门禁。定位＝只读侦察（view text/outline/get/query，paraId 稳定寻址）＋版式目检（view screenshot/html）＋一次性轻编辑（find 自动拆 run／tracked changes），页数校准、交付级 PDF、公式重算仍归 WPS COM。落地细节见 skill `document-draft-preflight` → `references/word-com-extraction.md`（`skill_view('document-draft-preflight','references/word-com-extraction.md')`） 第三节。注意 qa 对此类非公文表单报的页边距/公文样式字体字号/首行缩进等阻断项属规格错配误报，甄别后不改文档。
- **裸 Courier 缺字弹窗**（2.4.0+）：同一类包级字体污染——`styles.xml`/`fontTable.xml` 引用系统不存在的裸名 `Courier`（macro 样式），打开弹「是否替换为 Courier New」。`fix_theme_fonts.py` 已内置 `LEGACY_FONT_MAP` 一并消除（负向前瞻保护 `Courier New` 不被误改）。详见 `references/errors.md` 第九节缺陷5附带的雷。
- **修复稿必须验证内容零影响**：对存量 docx 做任何包级修复前，先产出 `-o` 测试稿，用 `references/diff_docx_parts.md` 的比对脚本验证「非目标部件字节一致 + 正文段落逐字 diff 一致」，结果报告给用户、经目检确认后才原地修复原件。文件被 Word/WPS 占用时 zip 打开会报 "used by another process"，需先关闭。
- **损坏/异常 docx 抢救**：批量扫描须捕获 `zipfile.BadZipFile`；按文件头 8 字节甄别空壳、macOS 资源叉、WPS 私有封装（`F1 03 F2 03 F3 03 F4 03`，需 COM 转档后补跑 `fix_theme_fonts.py`）、半截 zip（扫 `PK\x03\x04` 逐条重打包抢救）。详见 `references/errors.md` 第九节缺陷6。
- **落款只支持两行，三行需外科补行**：`--author/--date` 生成「机关 / 日期」两行；不少单位的**部门请示**惯例是三行「机关 / 部门 / 日期」。对 `document.xml` 落款段做定点正则补 `<w:br/>`，`subn` 的命中数**必须断言 = 1**（防静默改错位置），补行后回读该段确认 `<w:br/>` 计数为 2。完整脚本见 `references/gongwen-draft-optimization.md`。
- **落款「机关与日期不对齐」＝首行缩进被 WPS 提升进样式**（2026-12 实测）：gb_gongwen 把首行缩进写在**段落**（`<w:ind w:firstLine="640"/>`），落款段只写 `w:left`。用户在 WPS 手改重存后，WPS 把 `firstLine=640/firstLineChars=0` 提到「公文：正文」**样式**里，落款段随之继承 2 字首行缩进 → 机关署名行被右移 2 字、与日期行**中心错开 1 字（实测 16pt，两行中心 401.6 / 385.6）**。修法：落款段 `w:ind` 显式补 `w:firstLine="0" w:firstLineChars="0"`（引擎 2.5.2 起已默认写入，WPS 重存会保留显式 0，实测耐久）。判定法：导出 PDF 取落款两行 span 的 x0/x1 比中心；正常值＝两行中心相同、较长行右缘距右版心 64pt（右空四字）。
- **主送机关会被缩进**：引擎给所有正文段加 `firstLine=640`，md 里的「公司领导：」也会被缩进；公文主送机关应**顶格**，需在补行脚本里一并去掉该段 `<w:ind>`。
- **含表公文必须做表格后处理并补页码**：`_xml_table()` 只出等宽列、单元格 12pt、沿用正文固定行距、无 `tblHeader` 重复表头，且 `sectPr` 不带 footer——**引擎产物没有页码**，而 GB/T 9704 要求页码。凡正文含表的公文，导出后必须再跑一轮后处理：表格改 `tblLayout=fixed`＋版心定宽分列、单元格降到 9—10.5pt 并独立行距、数字列右对齐、首行设 `tblHeader`、`sectPr` 挂 footer 域码出页码。新文档一律用 `scripts/gb_post_process.py`（已吸收 `format_tables.py` 与各项目 `post_process*.py` 全部逻辑：列宽默认等分，自定义用可重复的 `--spec "列数|表头首格|w1,w2,..."`）；旧项目目录下的既有脚本仍可复现使用。
- **成稿标准链（所有公文）**：`gb_gongwen.py` → `scripts/gb_post_process.py`（零配置自动：主送段去缩进＋附件分行＋`sectPr` 挂 footer 补页码——引擎产物一律无页码，**零表格的请示同样必跑**；含表时自动定宽重排，三行落款加 `--sign-dept`）→ `qa_docx.py`（须全绿）→ 版式目检（首选 `officecli view <稿> screenshot|html`，原生免插件、无 COM 进程风险；文件被 WPS 占用先复制到 scratch）→ COM 取页数判密度（**页数/字数/交付级 PDF 仍必须 WPS COM**，officecli 无排版引擎）→ 回读 docx 做数字与文字机检：正文汇总数须与附件表合计行、明细逐行求和三方一致，英文词残留与 ASCII 双引号须为零。跳过取页数会误判篇幅：三号字／30 磅版式下约 5,000 字含 4 表 ≈ 11 页属正常，不必为此砍内容。内容层红线（计数口径、法条引文、源表矛盾）归 `document-draft-preflight`。
- **岗位/编制/定岗类方案** → 取证清单、七节结构模板与内控落点见 `references/staffing-and-headcount-plan.md`。
- **样式命名唯一真相源：`STYLE_NAME_MAP`（2.5.2+）** — 公文五（六）个标准名 = gb_gongwen 的 `STYLES`：`公文：标题／公文：一级标题／公文：二级标题／公文：三级标题／公文：四级标题／公文：正文`。qa 一律先把样式名归一化（去全角符号/空白、去「公文」前缀）成 key 再查表定位，**styleId 只作最后兜底**；变体（「公文标题」「公文1级」「标题」…）只需在 `STYLE_NAME_MAP` 加一行，不要再往 `STYLE_SPEC` 堆 alias。Word 内置样式（`heading 1..4`／`Title`／`Normal`／`Body Text`）带大纲级别与目录语义，放 `STYLE_WORD_FALLBACK` **只用于匹配兜底、绝不参与改名**。存量文件统一用 `python scripts/normalize_style_names.py <目录或文件> [--fix]`：默认只报告（退出码 2 表示有待统一项），`--fix` 就地改名并留 `<文件名>.styles-bak.docx`，只改 `word/styles.xml` 的目标 `<w:name>`、其余部件逐字节校验不变（实测改名后页数/字数/渲染字体零变化）。同一 key 命中多个样式（如同时有「正文」与「公文正文」）时脚本不自动合并，只报告，避免制造重名样式。
- **qa 按样式名解析，不认 styleId 编号**（2.4.1+）：`STYLE_SPEC` 的 `id` 只是 gb_gongwen 产物的固有编号，实际按样式名归一化后的 key（见上一条 `STYLE_NAME_MAP`）定位，并沿 `basedOn` 链补齐字体字号。此前硬编码 13/14/15/19 会把 **WPS 宏产物**（套装名「公文标题/公文1级/…」、编号 18/13/15/16）和 **英文样式名的既有 Word 文档**（heading 1..6）判成大面积不合格——那是检查器误报，不是文档问题。
- **WPS 手改重存会重排 styleId**（2026-12 修订租赁办法报告实测）：用户在 WPS 手改 gb_gongwen 产物并保存后，styleId 被重映射（13→4、19→8 等），样式名不变（「公文：标题／公文：一级标题／…」）。样式名归一化匹配落地后此类文件**直接判绿**（实测 31/31）；若仍报 #13/#14/#15/#19 四项 N/A 阻断，先解包读 `word/styles.xml` 看样式名是否真的是「公文：」套装名，再确认五样式字体字号完整（标题 方正小标宋简体 44／一级 黑体 32／二级 楷体_GB2312 32／三级与正文 仿宋_GB2312 32）。**不要为过 qa 去「修复」用户手改稿**——手改稿即新基线，只需回读确认渲染层未坏。
- **首行缩进以 firstLineChars 为准**（2.4.2+）：`w:ind` 同时有 `firstLine`（绝对 twips 快照）与 `firstLineChars`（字符倍数）时，Word 按后者渲染；`firstLine=880` 只是 22pt 时代的残留，实际 2 字符 = 640 twips。检查器取 chars 换算，避免误判。
- **主题拦截可被「惰性主题」豁免**（2.4.1+）：当 `document.xml`+`styles.xml` 的 `w:*Theme` 引用数为 0，且 `docDefaults` 已显式锁定 `eastAsia` 字体时，`theme1.xml` 的空 `a:ea` 槽与 `Jpan` 日文回退**永不参与渲染**，第三·五层降为 WARNING 不阻断；真依赖主题的文档（`refs>0` 或 docDefaults 无东亚字体）仍照常拦截。判定函数 `_theme_inert()`。
- **宏产物主题脏 ≠ 版式错**：`word.bas` 的公文宏（`自动格式化文档`）产物 `*Theme` 引用为 0、字体全显式，实际渲染正确；仅 `theme1.xml` 底子来自 WPS 内置日文主题。根治只能换新建载体——用 **`中言公文模板.dotx`**（`%APPDATA%\kingsoft\office6\templates\`，由 Normal.dotm 剥离 VBA 派生，主题干净）新建文档后再跑宏，产物 31/31 全绿。详见 `references/errors.md` 第九节缺陷7。
- **二级标题不可与正文同行**：`（一）小标题。正文……` 写在一行会让**整段**套上楷体二级标题样式。小标题要么单独成行，要么不用二级、改用「一是/二是」写在正文段内。
- **起草/优化前先找「配套材料」**：同目录往往已有**采购需求单、先例请示、所涉制度**。草稿里的「大厦」「此合同」「相关规定」等含糊指代，能从这些材料坐实为具体名称/日期/文号/金额。请示缺**预算总额**、缺**标的概况**是硬伤——照需求单补齐，每个数字都要能在既有材料里指出来并在改动说明表中标注出处；拿不到出处的用 `XX` 占位并列入待确认。
- **多个附件必须分行且序号对齐**：引擎把 `附件：1.××；2.××` 整行排成一段，既不分行也不对齐。后处理须在该段插入 `<w:br/>` 分行，并设 `w:ind left=1600 hanging=960`（三号字 1 全角 = 320 twips：首行自 640 左空二字起排，续行自 1600 起排，序号与首行「1.」上下对齐）。**禁止拆成多个段落**——以「2.」开头的独立段落会被 `qa_docx.py`「三级编号跨节重置」判为阻断项。附件名称后不加标点，末项分号须清掉。落法见 `references/format-spec.md`「附件说明」。
- **scratch 内临时脚本名勿撞标准库模块名**：在 scratch 目录里跑 `uv run --with lxml python 某.py` 时 `sys.path[0]` 就是该目录，历史遗留的 `inspect.py`/`token.py`/`types.py` 会遮蔽同名标准库，lxml 等三方包导入即崩且报错指向无关行，极易误判为包问题。命名一律带任务前缀；崩了先列目录找同名 stdlib 文件、改名后重跑。
- **起草前先检索目标目录**：制度类任务开工前，先 `search_files` 目标目录下是否已有同名/近似制度稿（含"待审定""清洁版"等后缀）。用户既有稿件可能基于同一上位制度改写，先发现才能避免产出平行冲突稿。
- **制度修订送总办会审议＝提请审议体裁，不是情况报告**：用户说「修订××制度的报告，作为总办会议题提交审议」时，标题用《关于修订××的报告》（不是「修订情况的报告」），四段式——修订必要性／修订过程（含征求意见条数与采纳数）／主要修订内容／需会议决定事项，结语「以上报告，请予审议」，末尾列附件（制度文本＋新旧对照表）。**逐条对照细节一律下沉附件对照表**，正文用「一是……六是……」段内并列、不给每项配小标题，否则必然超篇幅（与用户「事项文书不写实施细节、细节入附件」偏好同源）。
- **三号字／30 磅公文 2 页预算＝正文约 750 字**（含标题 2 行、主送 1 行、每个结构层次序数占整行、附件说明分行 2 行、三行落款）。同一篇议题报告实测：1225／967／827／800／767 字都是 3 页，750 字才落到 2 页。**按 750 字一次写够，别先写长再砍**——反向砍字每轮只能省 1 页的 1/5，我这次砍了六轮。
- **落款前的空段会把「附件说明＋落款」整块挤到下页**：`gb_post_process.py --sign-dept` 产物在落款段前留有 1 个空 `w:p`，即使本页看着还剩两三行余量也照样被整块推走，症状是「字数砍了不少仍是 3 页、且第 3 页只有落款」。定位：末尾含 ≥2 个 `w:br` 的段即三行落款段，向上删空 `w:p` 即回落（公文落款本不加空行）。另：含表附件的事项列要给到 2200 twips（≈110pt≈9 字），否则短语被断成孤字。
- **纯表格附件过 qa 必报两项阻断，属规格错配不改文档**：「一级标题编号不存在」「未找到带缩进的正文段落」——对照表只有标题＋表格，既无「一、」层级也无正文段；甄别后保留，主体公文仍须 31/31 全绿。
- **python-docx 读企业存量 docx 会被 `/docProps/thumbnail.` 卡死**（`KeyError: no content type for partname '/docProps/thumbnail.'`）：该部件无扩展名、内容类型表里没有它。抽取比对文本一律 lxml 直读 `word/document.xml`（段落＋`w:tbl/w:tr/w:tc` 逐格），不要指望 python-docx。
