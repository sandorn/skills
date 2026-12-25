# 软链扇出拓扑：审计与重链手册（单一真相源模式）

适用：skill 库收敛为「一个实体目录 + N 个客户端软链」后的一切维护——换真相源、删旧根、重链、实体副本转软链。

## 本机拓扑基线（2026-10-21 定型）
- 真相源：`~/.cc-switch/skills`（本身是 git 仓，push 一次同时推 gitee+github）。
- 客户端扇出（均 SymbolicLink → 真相源同名目录）：

| 客户端 | skills 目录 |
|---|---|
| Hermes | `%LOCALAPPDATA%\hermes\skills`（即 hermes-home/skills） |
| Claude Code | `~/.claude/skills` |
| VS Code | `%APPDATA%\Code\User\skills` |
| Copilot | `~/.copilot/skills` |

- hermes-home/skills 下的分类实体目录（creative/devops/document…）是内建/hub 结构，不是自建 skill，审计时视为正常 ENTITY。

## 铁律（踩过的坑）
1. **删任何旧 skills 根之前，先扫全部客户端目录**。旧根一删，指它的链接全部**静默死亡**（客户端无报错，只是 skill 消失）。本机曾漏掉 VS Code/Copilot 两处，9+2 条死链留了两天才被发现。扫描用 `scripts/audit-skill-links.ps1`。
2. **改 skill 实体只在真相源**：`skill_manage` 认不到软链；用 `write_file`/`patch` 直接写 `~/.cc-switch/skills/...`，改完 git 提交双推。
3. **删链接只删链接**：对链接本身用 `cmd /c rmdir "<link>"`；不要对链接路径跑 `Remove-Item -Recurse`。真相源实体永远不动。
4. **实体副本→软链的门槛**：文件清单数一致 + 逐文件 SHA256（`Get-FileHash -Algorithm SHA256`）与真相源相同，才允许删副本建链；不一致先报告用户、diff 漂移内容。
5. patch/write_file 正文里「反斜杠+小写字母」会按转义解释（`\runtime` → 回车+`untime`，断行）。Windows 路径一律写正斜杠，写完回读关键行。

## 重链流程（PowerShell）
```powershell
$t = "$env:USERPROFILE\.cc-switch\skills\<名>"              # 1. 断言 Test-Path "$t\SKILL.md"
cmd /c rmdir "<客户端skills目录>\<名>"                       # 2. 只删旧链接（死链/旧指向）
New-Item -ItemType SymbolicLink -Path "<link>" -Target $t    # 3. 建链；权限不足回退: cmd /c mklink /J
Test-Path "<link>\SKILL.md"                                  # 4. 活性验证
(Get-Item "<link>" -Force).Target                            # 5. 指向验证 -like '*\.cc-switch\skills\*'
```

## 真相源 git 仓维护
- 日常：`git add -A && git commit -m ... && git push`（一次双推）。提交前 guard：`git status --porcelain | Select-String '\.env$|\.venv'` 有命中即中止（密钥/虚拟环境永不入库）。
- 「保留远端历史、本地覆盖为最新」：临时 `git clone`（完整历史）→ robocopy 镜像本地内容进克隆工作树（`/MIR`，`/XD` 按目录名排除 `.git`、`.venv`）→ 克隆内 commit → `git push <显式URL> main`（克隆的 origin 只有一个 fetch 地址，双推必须用显式 URL）。
- 环境变量 `GIT_TERMINAL_PROMPT=0` 防凭据缺失时挂起；本机对 github 的 git 协议（ls-remote）可能超时——推送成功的核验改走 REST：`(Invoke-RestMethod https://api.github.com/repos/<owner>/<repo>/branches/main).object.sha` 与本地 HEAD 比对。
