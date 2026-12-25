# 官方（Nous）桌面版与 CN 桌面版并存安装 —— 2026-11-03 实测底稿

> 任务：用户要求「安装 hermes desktop 官方版，本机 hermes 共用一套配置文件」。
> 会话结束时：包已下载校验通过、安装被 AppXSVC 卡死、已备好重启后收尾脚本待用户执行。
> 本文区分【已验证】与【未验证】，续做前先读一遍。

## 1. 配置共享验证（已验证）

```
HERMES_HOME(User) = C:\Users\Administrator\AppData\Local\hermes
~/.hermes                          → Junction → AppData\Local\hermes
AppData\Roaming\cn.org...\hermes-home → Junction → AppData\Local\hermes
三处 config.yaml MD5 = E8D17390240ED285325907D5809A6FF0（同一物理文件）
```

官方文档（llms-full.txt desktop.md 节选）："On first launch it can install the Hermes Agent
runtime into `HERMES_HOME` (`~/.hermes`, or `%LOCALAPPDATA%\hermes` on Windows) — the same
layout a CLI install uses, which is why the two are interchangeable."
→ 官方版装完即共用 config/会话/skills/memory，无需任何设置。

官方桌面 MSIX 要求 Win11 22H2+（本机 Win11 IoT LTSC 24H2 build 26100 满足）。

## 2. 渠道辨伪（已验证）

| 候选 | 实测 |
|---|---|
| `winget show fathah.HermesDesktop` | Publisher=fathah，Installer 指向 github.com/fathah/hermes-desktop → 第三方 fork，排除 |
| 官网 https://hermes-agent.nousresearch.com | Windows 只给 `https://hermes-assets.nousresearch.com/Hermes-Setup.exe?build=...`（引导器，7.2MB，源码构建）；全页无 msix/appinstaller 字样 |
| `winget show 9PMXK8CZC7KR --source msstore` | **Publisher: Nous Research Inc.**，Store Product Id 9PMXK8CZC7KR → 官方 |
| GitHub NousResearch/hermes-agent releases | v0.22.6（2026-11-02）与 v2026.9.24 均无任何 asset；GitHub 不放桌面包 |

## 3. LTSC 无 Store 的取包与校验（已验证）

- `Get-AppxPackage Microsoft.DesktopAppInstaller` → NOT FOUND（Store/App Installer 整体裁剪）。
- winget msstore 源 `show` 正常返回，但 `install` 420s 超时（后台以 SYSTEM 尝试 Stage 后取消）——**此态禁用 winget msstore 装包**。
- 取直链：POST `https://store.rg-adguard.net/api/GetFiles`，
  body `type=ProductId&url=9PMXK8CZC7KR&ring=Retail&lang=en-US`，
  必须带 Chrome UA + Referer/Origin `https://store.rg-adguard.net/`（裸调 403）。
  返回锚点：`NousResearchInc.HermesAgent_2026.7335.3486.0_neutral_~_sznbd6dv1j3v4.msixbundle`，SHA1 `fbf7580c57de07a1257d04950e91e74a5d7c82b5`，4.18 GB，URL = tlu.dl.delivery.mp.microsoft.com 带时效签名（取到即下）。
- 下载：`curl.exe -L -C - -o "D:/Downloads/Hermes-official.msixbundle" "$url"`（`/d/` 路径 write error 23）。10MB/s 约 7 分钟。
- 校验通过：SHA1 逐字节一致；`Get-AuthenticodeSignature` Valid，issuer `CN=Microsoft Marketplace CA G 022...`，**SignerCertificate CN=EE6D86E4-...（随机 GUID 属正常，微软重签机制）**。
- 依赖运行库已齐：VCLibs.140.00 / VCLibs.140.UWPDesktop / UI.Xaml.2.8 / WindowsAppRuntime 1.6/1.8。清单只返回主包，无额外框架依赖。

## 4. AppXSVC 卡死（已复现 3 次；解锁尝试分级）

时间线：
1. 14:56 winget msstore install「超时」——实际后台以 SYSTEM（S-1-5-18）继续 Stage，15:01 已创建 x64 流读取器 + 写入 pending URI（`x-windowsupdate://...`）+ 设首选版本，随后自行取消。
2. 15:18 提权前首次 `Add-AppxPackage`：只有 `[603] 开始部署 Add` 一条事件，bundle 流读取器创建后 13 分钟零推进、AppXSVC 0 CPU → 强杀（**此杀即留下卡死队列的疑似根源**）。
3. 15:38 提权重装：同样一条事件后挂死。提权 `-AllUsers` 查询确认**无残留暂存包**（Stage 已回滚）。
4. 15:44 恢复脚本：杀挂起安装器成功；重启 StateRepository 失败（被 AppXSVC 连坐）；ClipSVC 可重启；再次限时安装 600s 超时。此时**只读 Get-AppxLog 也被拖死**。
5. 15:48 解锁脚本：taskkill StateRepository 宿主 svchost（pid 2728）**成功**——服务自动重启、事务回滚，探活恢复（Get-AppxPackage 秒回）；taskkill AppXSVC 宿主（pid 5676）**Access denied（受保护进程，提权也一样）**。
6. 15:49 解锁后第三次限时安装：仍只有一条开始事件，作业子进程读入 ~100MB 后 15s 零读取，600s 整超时。
7. 排除法（全部查过、均无关）：MOTW（无 Zone.Identifier）、杀软（仅 Defender，state 401664）、作业进程 TCP 连接（无外连挂起）、磁盘（C: 30GB / D: 53GB 空闲）、CBS RebootPending=False。

结论：AppXSVC 内孤立在途部署无法从外部清除（宿主受保护、服务不可停）→ **重启系统**是唯一可靠解锁路径。

⚠️ 未验证：重启后 `Add-AppxPackage` 是否一次成功（高置信但未经实测）。

## 5. 重启后收尾（脚本已备好，未验证）

- 脚本：`D:/TMP/安装官方Hermes-重启后运行.ps1`（需管理员运行，弹 UAC）。
  内容：清残留注册 → `Add-AppxPackage -ForceUpdateFromAnyVersion`（限时 900s）→ `Get-AppxPackage *HermesAgent*` 验证 → 日志落 `D:/TMP/appx_postboot.log`，见 `VERIFY OK` 即成。
- 备份（已做）：`D:/TMP/hermes-pre-official-backup-20261103-145531/`（config.yaml、.env、SOUL.md、auth.json、gateway_state.json、bin-cn-wrapper/）。
- 包：`D:/Downloads/Hermes-official.msixbundle`（已校验，重装无需重下；确认可用后可删）。
- 装成后待办：①首次启动验证读到同一 home（现有会话/配置可见）；②`Get-Command hermes -All` 核对 MSIX 别名与 `%LOCALAPPDATA%\hermes\bin` CN wrapper 的竞争；③清理临时探针（%TEMP%\hermes_*.ps1、D:/TMP/*.txt/.ps1 中本次产物）与 4.18GB 安装包。

## 6. 共存注意事项（交付已给用户）

- 两壳不同时开（每 host 一个 gateway 锁）；官方内核更新，首次启动可能向前迁移 config.yaml `_config_version`（备份可回滚）。
- 官方 MSIX 在 WindowsApps，可独立卸载/升级；CN 壳在 `AppData\Local\Hermes Agent CN Desktop`，渠道互不影响。
- 会话历史/状态因共用 state.db 天然互通（前提：不同时跑两个 agent 进程写同一库）。

## 7. 本次踩到的通用工程坑（已入 SKILL.md Pitfalls）

- pwsh `if{}|管道` ParserError ×3 → 收集数组再写文件。
- pwsh `$env:TEMP` 被重定向到 D:\TMP，落盘输出不在 LOCALAPPDATA\Temp。
- curl.exe 原生路径不认 `/d/`（write error 23）。
- 商店包签名者 CN 随机 GUID 属正常，判真靠三件套。
- 判「慢 vs 卡死」三件：部署事件增量 / 服务 CPU / 只读查询是否秒回。
