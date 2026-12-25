# Skills 真相源迁移与 ~/.agents 删除（2026-10-21 执行实录）

> 第 12 原则「迁移部分」的实证底稿。所有命令均在本机实跑验证，结果标注实测值。

## 用户决策链（影响做法的三次拍板）

1. 「cc-switch 定为唯一真实源，hermes-home\skills 与 ~\.claude\skills 为链接，删 ~/.agents」
2. 「如果不保留 git 历史能否简化」→ 简化为六阶段：不搬 .git，历史靠远端（gitee/github sandorn/skills，96 commits）
3. 「能否保留远端历史，本地作为最新版提交覆盖远端」→ **clone → 镜像 → 单个 fast-forward 提交**（绝不 force push），已备好待 push（见 §7）

## 终态

- 唯一真相源：`~\.cc-switch\skills\`（12 个自建 skill 实体 + novel-pipeline\.venv）
- 两侧软链各 12 条全部存活（hermes-home\skills 与 ~\.claude\skills）
- `~\.agents\` 已物理删除（2628 文件 / 50.1 MB）
- 网文 MCP（novel-doubao / novel-deepseek，均 enabled:false）指向 cc-switch venv + mcp server 脚本
- 安全备份：`~\.cc-switch\migration-backup-20261021_1420\`（79 MB）

## 阶段 0：备份三件套（缺一不可）

```powershell
Compress-Archive ...                                  # ⚠️ 实测静默跳过隐藏 .git（2428 项里 .git=0、无报错）→ 只当附带品
robocopy $src $mirror /E /XJ /R:1 /W:1                # ✅ 完整物理镜像 2628 文件，含 .git/.venv（/XJ 不跟链接）
git -C $src bundle create $bk\history.bundle --all    # ✅ 96 提交单文件固化（1.98 MB）
```

另复制 config.yaml 与 cc-switch.db 副本。**备份后必须抽查**：镜像里 `.git\HEAD`、`.venv\Scripts\python.exe` 存在；`git bundle list-heads` 有输出。

## 阶段 1：内容合并（双向择优，不是单向覆盖）

真相源多数更新，但备份仓侧有 3 个**更新**文件需反向带入：novel-pipeline 的 `.env`（09-20 版）、`references\env-template.md`、`requirements.txt`。

- `.env` 内嵌本机绝对路径 → 复制后全文 Replace 旧路径为新路径（不打印内容，密钥不落日志）
- 文档/脚本机器路径统一改写（实测 6 处）；`__pycache__`（.pyc 内嵌旧路径字节）全删自动重建（本轮清了 4 处，含 writer/scripts）
- 终判：对 cc-switch\skills 全树扫 `Administrator\.agents` → 0 命中

## 阶段 2：venv 重建（不能拷贝）

activate 系列、shebang、pyvenv.cfg 全硬编码创建时绝对路径，拷走即坏。

```powershell
uv venv <新>\.venv --python 3.13
uv pip install --python <新>\.venv\Scripts\python.exe -r requirements.txt   # 35 包锁定
```

验证：`import mcp,httpx,httpx2,dotenv,win32com.client,...` OK + `python -m py_compile` 两个 server 脚本 + `uv pip list` 包数对比（37 vs 38 为统计口径差，关键库齐即可）。新 venv 45 MB。

## 阶段 3：引用面改写（四处）

| 位置 | 改法 | 验证 |
|---|---|---|
| Hermes config.yaml `mcp_servers.novel-*` | `hermes config set mcp_servers.<name> '{"enabled":false,"command":"C:/.../python.exe","args":["C:/.../server.py"]}'`（正斜杠避转义） | `hermes config get mcp_servers` —— **按 server 合并**，context7/firecrawl 无损（实测）；先改一个验证 merge 语义再改第二个 |
| cc-switch.db `mcp_servers` 表 | sqlite3 update server_config（json.dumps），先 Copy-Item 备份 | 全库扫 `.agents` = 1（落在 codex 的 settings 项目偏好里，非路径引用，保留不动） |
| `.env` 的 PIPELINE_PYTHON | 阶段 1 已随路径改写 | 打印该行确认 |
| references\*.md 文档 | 阶段 1 已改 | 同全树扫描 |

## 阶段 4：悬空链接清理

`hermes-home\skills\devops\ai-infra-manual`（Junction）与 `~\.claude\skills\novel-pipeline-cc`（Symlink）→ `cmd /c rmdir`（**只删链接本体，绝不 -Recurse**）。删后全库扫 LinkType 验证：Hermes 12/12、Claude 12/12 全活、devops 其余 10 个 skill 无损。

## 阶段 5：验证矩阵（删旧目录之前就要全过）

| 项 | 手段 | 实测 |
|---|---|---|
| skill 计数 | `hermes skills list` 尾行 | 0 hub / 49 builtin / 50 local — 99 enabled 不变 |
| 链接存活 | 全库 LinkType + Test-Path | 12+12 全活、0 死链 |
| venv | import 冒烟 + py_compile | OK |
| **MCP 握手（最硬）** | scripts/mcp_stdio_probe.py 发 initialize | 两 server 均回 serverInfo v1.30.0 caps=[experimental,prompts,resources,tools] |
| 配置健康 | `hermes doctor`（只读） | Config v39、无废弃键、All checks passed（7 条 SQLite WAL ⚠ 为既有无关项） |

## 阶段 6：删除 ~/.agents（顶层锁坑）

- 占用三查全空（psutil CWD / ExecutablePath / CommandLine）→ 顶层 `Rename-Item` 仍 `Access denied`、`cmd /c ren` 也 denied
- **解法：内层 `skills` 改名 → 删内容（2628 文件 Remove-Item 一次成功）→ 顶层锁随内容释放 → 顶层删除成功**
- 删后复跑验证矩阵（尤其 MCP 握手）→ 全绿才算完（本轮实测：删后两 server 握手仍 OK，证明完全独立于旧位置）

## §7 git 历史保留方案（已验证到「暂存 + 审计通过」，push 待用户点头）

```
git clone https://gitee.com/sandorn/skills.git %TEMP%\skills-gitsync   # 96 commits，HEAD 1c998d9 与两远端一致
robocopy 真相源 → 克隆 /MIR /XJ /XD .git .venv      # /XD 用裸名：两侧都跳过 .git 与 .venv
git checkout -- LICENSE .gitignore                   # /MIR 会清掉根下非目录文件，checkout 找回
.gitignore 追加 **/.venv/ 等；git add -A             # 第 97 个提交 = +17 / -18 / M8（含删 ai-infra-manual，历史可恢复）
git push（fast-forward；gitee 主 + github 备双远端）  # ⏸ 等用户明确点头，绝不 force
```

push 完成、用户选「迁回」后：把克隆的 `.git`（+LICENSE/.gitignore）移入 `~\.cc-switch\skills\`，真相源从此可继续提交。

## 密钥审计三件套（push 前必做）

1. `git check-ignore novel-pipeline/.env novel-pipeline/.venv/...` → 两路径必须报 ignored（真 .env 含 DEEPSEEK/DOUBAO 密钥，物理存在但永不入库）
2. `git diff --cached --name-only` 人工过目（本次 43 项：新增 17 / 删除 18 / 修改 8）
3. 暂存内容模式扫描（sk-/fc-/Bearer/长 token + 逐行查 `*_API_KEY=`）；⚠️ 模板占位符（如 `ark-your-key-here`）会命中，读原文定性后再放行。历史面另查：`git log --all --name-only --diff-filter=A` 找 `.env$` —— 本次实测 96 条提交从未提交过任何密钥文件，无需轮换密钥。