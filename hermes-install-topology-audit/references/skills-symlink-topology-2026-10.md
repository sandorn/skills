# Skills 多客户端软链接网络实测（2026-10-21）

> 第 12 原则的实证底稿。全部数据来自当日只读核查（进程 / JSON / 链接属性 / git），未做任何改动。

## 1. 拓扑全图

```
C:\Users\Administrator\.cc-switch\skills\      ← 真相源：12 个自定义 skill 实体（唯一可写源）
     ▲ SymbolicLink ×12                          ▲ SymbolicLink ×12
hermes-home\skills\<name>                     ~\.claude\skills\<name>
（hermes-home\skills 共 31 项：内置分类实体目录 + 12 软链 + .curator_backups 等）
（~\.claude\skills 共 13 项：12 软链 + novel-pipeline-cc 悬空链）

旁路：~\.agents\skills\ = gitee 备份 git 仓（origin fetch=gitee.com/sandorn/skills，
      push 双远端 gitee+github；HEAD 1c998d9 2026-08-05）——非真相源，已漂移
```

home 层别名（第 3 原则旧识，本轮复核一致）：

```
%USERPROFILE%\.hermes                                    ──Junction──┐
%APPDATA%\cn.org.hermesagent.desktop\runtime\hermes-home ──Junction──┴─► %LOCALAPPDATA%\hermes（实体）
profiles\ 不存在（单 profile）；plugins\ 仅 hermes-achievements 一个
```

## 2. 12 个真相源 skill 与两侧链接（全部存活，除注明外）

browser-act、hermes-desktop-plugins、karpathy-guidelines、neat-freak、novel-pipeline、officecli、officialdocuments、officialdocuments-zhangtiao、pdf、vba-addin-deliver、web-tools、writer

悬空 2 条：

| # | 链接 | 目标 | 状态 | git 侧证据 |
|---|---|---|---|---|
| 1 | `hermes-home\skills\devops\ai-infra-manual`（Junction） | `.agents\skills\ai-infra-manual` | 目录不存在 | HEAD 中有 18 文件；工作区 27 条未提交变更，其中 `D ai-infra-manual/*` —— 被删未提交，**可从 git 恢复** |
| 2 | `~\.claude\skills\novel-pipeline-cc`（SymbolicLink） | `.agents\skills\novel-pipeline-cc` | 目录不存在 | HEAD 中 0 文件 —— 从未提交过，git 救不回 |

## 3. 双副本漂移明细（真相源 cc-switch vs 备份仓 .agents）

| skill | cc-switch | .agents(除.git) | 判定 |
|---|---|---|---|
| browser-act / karpathy-guidelines / neat-freak / officecli / officialdocuments-zhangtiao / pdf / vba-addin-deliver / web-tools / writer | 1~76 文件 | 同数 | 内容一致 |
| novel-pipeline | 21 | 2252 | 差异主体是误入库的 `.venv`（2231 个 site-packages 文件）；**真差异仅 2 个**：`references/env-template.md`（1487 vs 2011 B）、`.env`（1188 vs 1206 B） |
| officialdocuments | 26 | 30 | **实质性漂移**，见下 |

officialdocuments 漂移细节：
- 仅 .agents 有（10）：整个 `document-draft-preflight.bak-litecln-20261016-143339/` 备份目录（10-16 的中间备份混进了 git 仓）
- 仅 cc-switch 有（6）：`scripts/fix_theme_fonts.py`、`scripts/qa_docx.py` 新版、`document-draft-preflight/scripts/{probe_mcp_endpoint.ps1,docx_text.py}`、`document-draft-preflight/references/mcp-tool-discovery-verification.md`、pycache
- 同名不同大小（10）：`scripts/gb_gongwen.py`（**cc=28695 ag=22204**，备份仓是旧版公文脚本）、`qa_docx.py`、`SKILL.md`、`references/errors.md`、`document-draft-preflight/SKILL.md` 等
- 备份仓未跟踪项：`novel-pipeline/.env.bak-venvswitch-20260920-194456`、`novel-pipeline/requirements.txt`、**`officialdocuments-zhangtiao/`（整目录从未 commit）**、`officialdocuments/document-draft-preflight/`

**结论：备份仓停在 2026-08-05，从它恢复任何 skill 都会回退两个多月的修订。同步方向永远= 真相源 → 仓库。**

## 4. cc-switch 结构与 live-state

顶层：`backups/ logs/ skill-backups/ skills/ cc-switch.db`（另有 3 个 `cc-switch.db.bak-*`（20261016））`codex-catalog-history.json live-state.json model-pricing.json settings.json`

`live-state.json`：`version=1`；`apps = {claude:{mode:direct}, codex:{direct}, gemini:{direct}, grokbuild:{direct}}` —— cc-switch 是多客户端 provider 切换器，当前四客户端全部直连模式。

## 5. 方法与判据（可复用命令）

```powershell
# 全库扫链（-Force 必带，-Recurse 深入分类目录内）
Get-ChildItem "$H\skills","$env:USERPROFILE\.claude\skills" -Recurse -Directory -Force |
  Where-Object { $_.LinkType } | ForEach-Object { $ok = Test-Path ($_.Target -join '');
    "[{0}] {1} -> {2}" -f $(if($ok){'OK'}else{'悬空'}), $_.FullName, ($_.Target -join ';') }

# 纯软链目录的特征：-Recurse -File 不跟随链接 → files=0
(Get-ChildItem "$env:USERPROFILE\.claude\skills" -Recurse -File -Force).Count   # 实测 0

# 漂移比对：逐文件「相对路径|长度」拼串取 md5；git 仓剔除 \.git、剔除 .venv/__pycache__ 假差异
```

体积枚举陷阱：对含 junction 的树做 `-Recurse` 统计，跟随行为不确定 —— 本轮 runtime 枚举同时出现 `versions` 533.5 MB 与 `hermes-home` 295.8 MB，后者已部分卷入前者内容，**不可作清理依据**。

## 6. 同轮版本线与健康取证（第 8/9/10 原则的当日复测值）

- `current.json`：runtimeVersion `0.21.0-cn.18` / kernel `0.21.0` / commit `b9f82a21` / installed 2026-09-24 / previous `0.19.0-cn.7`；`versions\` 仅此 1 个（533.5 MB），`downloads\` 空 —— 版本池已收敛，无回收大头
- 真身自报：`Hermes Agent v0.21.0 (2026.8.31)`，Python 3.14.7
- 壳线：`software-update.json` phase=idle / shellVersion=0.9.0；上游 `latest.json` 亦 v0.9.0 —— 两条线均最新
- GitHub releases 前 3：`runtime-v0.21.0-cn.18`（2026-09-21）、`0.20.0-cn.9`、`0.20.0-cn.8`
- doctor：**All checks passed 🎉** 但并存 7 条 SQLite 3.50.4 WAL 警告（state.db 201 MB）+ Nous Portal/Codex/MiniMax/xAI 未登录 + telegram/discord.py 未装 + Skills Hub 无 GITHUB_TOKEN；FTS 表正常（`messages_fts, messages_fts_trigram`）；Memory Provider = holographic active
- CLI/PATH：`%LOCALAPPDATA%\hermes\bin\{hermes.bat,hermes.cmd}` 各 722 B 动态版，PATH 命中正常；`hermes-agent\` 源码树与 venv 已不存在 → PATH 中两行 `hermes-agent\venv\Scripts` 是死条目（无害冗余）；`uv` 命中 `C:\Scoop\shims` 无遮蔽
- 模型路由（实读 config.yaml）：主 `ark-code-latest` / `volcengine-ark-coding` / `https://ark.cn-beijing.volces.com/api/plan/v3`，回退 DeepSeek；`moa.enabled=false`；`reasoning_effort: high`；MCP = novel-doubao / novel-deepseek / context7 / firecrawl

## 7. 当时给用户的处置清单（编号选项，等拍板）

1. 清两条悬空软链（只删链接本身，零风险）
2. 以真相源同步备份仓（清理 .venv / .bak-litecln / 未跟踪杂物入 .gitignore；push 须用户点头）
3. `ai-infra-manual` 二选一：从 git 恢复（HEAD 完整 18 文件）或确认废弃后连同链接一起删
4. 清 PATH 两行死 venv 条目（改环境变量前先给用户看改动点）
5. SQLite WAL bug 维持等上游；可选把 hermes-home 加入 Defender 排除

## 8. 同日二轮深挖：.agents 双重身份、MCP 解释器死链、漂移的方向性

> 触发：用户追问「~/.agents/skills 存的什么文件，是版本比 ~/.cc-switch/skills 老的 skill 吗」。逐 skill 比对 git 提交时间 / 工作区 mtime / 文件哈希后，修正了第 12 原则初版的两个简化结论。

### 8.1 仓库元数据
- 96 commits：首次 `491699d 2026-06-08 init`，HEAD `1c998d9 2026-08-05`（docs(writer) v8.6）；remote：fetch=gitee.com/sandorn/skills（主），push=gitee+github 双远端
- git 跟踪仅 165 文件，**.venv 一个都没跟踪**（工作区 2231 个 site-packages 文件是未跟踪杂物，不是 git 内容）；`git status` 27 条 = 18 D（ai-infra-manual/*）+ 4 M + 5 ??
- .gitignore 排 `__pycache__`、`**/.env`（留 .env.example）、`.writer` 运行时；未排 .venv（.venv 未出现在 status 里，疑有全局 gitignore/info\exclude，未深究）
- 体积：全仓 50.1 MB，novel-pipeline 占 46.1 MB（其中 .venv 46.0 MB）

### 8.2 逐 skill 时间线（git 末提交 / .agents 工作区 / cc-switch）
| skill | git 末提交 | .agents 工作区 | cc-switch | 判定 |
|---|---|---|---|---|
| browser-act | 07-01 | 07-01 | 07-01 | 哈希一致 |
| karpathy-guidelines / neat-freak / pdf / vba-addin-deliver / web-tools / writer | 06-17~08-05 | 与 cc-switch 同日 | — | 哈希一致 |
| officecli | 07-20 | 09-18 | 09-18 | 内容一致但**从未 commit** |
| officialdocuments-zhangtiao | （无提交） | 09-20 | 09-20 | **整目录从未入库** |
| hermes-desktop-plugins | （无提交） | **目录不存在** | 07-29 | **备份仓没有它** |
| novel-pipeline | 07-27 | 09-20 | 07-31 | 双向漂移，见 8.3 |
| officialdocuments | 08-05 | 10-16（内容停 09-14） | 10-16 | .agents **确属更旧**（gb_gongwen.py 22.2KB vs 28.7KB） |

### 8.3 novel-pipeline：双重身份 + 双向漂移（本轮最重要修正）
- **运行时身份**：config.yaml `mcp_servers.novel-doubao / novel-deepseek`（均 `enabled: false`）的 `args` 指向 `~\.agents\skills\novel-pipeline\mcp\{doubao,deepseek}_server.py`；配套 `.venv`（pyvenv.cfg：uv 0.12.17 / CPython 3.13 / 2026-09-20 建）**全机仅此一份**，cc-switch 侧没有
- **解释器死链**：两 MCP 的 `command` 仍写 `C:\…\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe`，实测 `Test-Path=False`（旧源码树已删）→ **即使 enabled 改 true 也起不来**。正确 command = `~\.agents\skills\novel-pipeline\.venv\Scripts\python.exe`（实测存在）。当前无 novel MCP 进程在跑（与 enabled:false 一致）
- **漂移方向**：剔除 .venv 后文件级比对 19 个一致；仅 .agents 有 `requirements.txt`、`.env.bak-venvswitch-20260920-194456`；仅 cc-switch 有 → 无；**内容不同的仅 2 个且都偏 .agents 更新**：`.env`（1206 B @09-20 vs 1188 B @07-10）、`references/env-template.md`（2011 @09-20 vs 1487 @07-10）—— venv 切换时只改了运行时副本
- 结论：**「备份=旧」在 skill 内容层成立，运行时配置文件（.env 类）可能仓库侧更新**；单向同步前逐文件比 mtime，否则覆盖新配置

### 8.4 悬空链的可救性（决定「恢复还是删链」）
- `ai-infra-manual`：HEAD 完整 18 文件 → `git restore ai-infra-manual`（或 checkout）即可救回，Hermes 侧 junction 随之复活
- `novel-pipeline-cc`：HEAD 0 文件，**git 救不回** → 只能删链或重建实体

### 8.5 探针脚本坑（本轮实证）
- BOM-less .ps1 含中文注释 → `ParserError: Unexpected token`（pwsh 按 ANSI/GBK 读源码，整个脚本不执行）。探针正文纯 ASCII；中文数据用 `Get-Content -Encoding UTF8` 读、结果落盘 .txt 再 read_file
