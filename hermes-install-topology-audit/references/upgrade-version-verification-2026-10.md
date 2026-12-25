# 「hermes update 说不支持」事件原始证据（2026-10-12 实测）

场景：用户在 PowerShell 敲 `hermes update`，得到分支级拦截提示。要求核实「到底是提示对，还是环境坏了」。
本文件是该次**只读核查**的原始证据底稿，第 8 原则的实证来源。

## 1. 用户的原始输入

```
PS D:\> hermes update
This Hermes build is the CN portable desktop runtime, which is updated by the desktop app itself
(Settings → Check for updates). `hermes update` is not supported here.
```

## 2. 本地权威记录（原文摘录）

`runtime\current.json`：

```json
{
  "schemaVersion": 2,
  "runtimeVersion": "0.21.0-cn.18",
  "kernelVersion": "0.21.0",
  "runtimeFlavor": "cn",
  "runtimeRevision": 18,
  "platform": "win32",
  "arch": "x64",
  "path": "…\\runtime\\versions\\0.21.0-cn.18",
  "executablePath": "…\\versions\\0.21.0-cn.18\\hermes-agent-cn-runtime-win32-x64.exe",
  "source": "bundled",
  "installedAt": "2026-09-24T03:19:15Z",
  "sourceRepo": "Eynzof/Hermes-CN-Core",
  "sourceCommit": "b9f82a21fd9268bd499051e23b614ecb06d5b888",
  "artifactSha256": "a337f83bfc1ac866eb7400e45621c75d015293dc62d95367b1995c2e18a9b561",
  "previousRuntimeVersion": "0.19.0-cn.7"
}
```

`runtime\software-update.json`（**「已最新」的直接证据**）：

```json
{"state":{"phase":"idle","currentVersion":"0.9.0","channel":"stable",
 "customSource":false,"development":false,"checkedAt":1791767919387,
 "targets":[],"progress":null,"downloadedBytes":0,"totalBytes":null,
 "currentComponent":null,"error":null,"warnings":[],"activities":[],
 "activityError":null,"downloadSource":null,"reloadRequired":false,
 "completedAt":null},
 "fingerprint":"bc90a506…","shell":null,"runtime":null,"ui":null,
 "prepared":[],"awaitingUi":false,"previousUi":null}
```

判读要点：`phase: "idle"`（无进行中更新）、`currentVersion: "0.9.0"`（**壳**版本）、`targets: []`（无待更新目标）、
`checkedAt: 1791767919387` = 2026-10-12（当天已自检）。

`runtime\update-config.json`（渠道与校验策略）：

```json
{
  "schemaVersion": 2,
  "channel": "stable",
  "deviceId": "installation-79252fb69b32e9f8c681bb9570759471",
  "shellUpdaterEndpoint": "https://hot-update.hermesagent.org.cn/v1/check/{{channel}}/{{target}}/{{arch}}/{{current_version}}",
  "releaseManifestUrl": "https://desktop.hermesagent.org.cn/latest.json",
  "runtimeBaseUrl": "https://desktop.hermesagent.org.cn/runtime",
  "runtimeManifestUrl": "",
  "runtimePublicKeyPem": "",
  "timeoutSeconds": 10,
  "verifySha256": true,
  "verifySignature": true,
  "mirrors": []
}
```

`runtime\desktop-owner.json`（桌面端在跑的权威记录）：

```json
{
  "schemaVersion": 1,
  "runId": "16012-1791508887886",
  "desktopPid": 16012,
  "dashboardPid": 21208,
  "apiBaseUrl": "http://127.0.0.1:9120",
  "hermesHome": "…\\cn.org.hermesagent.desktop\\runtime\\hermes-home",
  "runtimeRoot": "…\\cn.org.hermesagent.desktop\\runtime",
  "gatewayRuntimeDir": "…\\runtime\\gateway-runtime",
  "gatewayLockDir": "C:\\Users\\Administrator\\.local/state\\hermes/gateway-locks",
  "startedAtMs": 1791508887886,
  "runtimeVersion": "0.21.0-cn.18",
  "claimedPorts": [9120, 8644, 8645]
}
```

运行时 `manifest.json`（自带下载地址与签名，用于「换目录即升级」）：

```json
{
  "channel": "stable",
  "runtimeVersion": "0.21.0-cn.18",
  "kernelVersion": "0.21.0",
  "artifactUrl": "https://hot-update-download.hermesagent.org.cn/runtime-v0.21.0-cn.18/hermes-agent-cn-runtime-win32-x64.zip",
  "sha256": "a337f83bfc1ac866eb7400e45621c75d015293dc62d95367b1995c2e18a9b561",
  "signature": "/2OcGMPsiqYCRjmPA0+qglsKWop7ysHyFSrfoXKj8y18tXApwP7FAJggfAXFqBe3lWgVn42HijL7WhM41No7CA==",
  "sourceRepo": "Eynzof/Hermes-CN-Core",
  "sourceCommit": "b9f82a21fd9268bd499051e23b614ecb06d5b888",
  "createdAt": "2026-09-20T13:13:48Z"
}
```

## 3. 上游端点实测返回

| 端点 | 结果 | 判读 |
|---|---|---|
| `https://desktop.hermesagent.org.cn/latest.json` | **HTTP 200**，`version: "v0.9.0"`，`publishedAt: 2026-09-21T03:42:07Z`，含 windows/portable/macos/linux 全套 asset + `sha256` | 壳最新稳定版 = 本机壳版本 → 已最新 |
| `https://hot-update.hermesagent.org.cn/v1/check/stable/win32/x64/0.9.0` | `{"error":"unauthorized"}` | **正常**：需 `deviceId` 等鉴权头，仅桌面端内部可调 |
| `https://desktop.hermesagent.org.cn/runtime/latest.json` | `Unknown component update` + HTTP 404 | 该路径不是清单入口，别当失败 |
| GitHub API `Eynzof/Hermes-CN-Core/releases` | 最新 tag `runtime-v0.21.0-cn.18`（2026-09-21T00:37:38Z），其后为 `runtime-v0.20.0-cn.9/.8/.7/.5` | 运行时上游最新 = 已装版本 → 已最新 |
| release asset `stable-win32-x64.json` | 与本地 manifest.json 字段一致（artifactUrl/sha256/signature） | 可用作升级前比对 sha256 |
| GitHub API `Eynzof/Hermes-CN-Desktop/releases` | `v0.9.1-prototype.nightly.20260921.1`（2026-09-21T04:54:27Z）在 `v0.9.0` 之上 | **nightly，不算稳定渠道** |

## 4. 本地真身自报版本（最硬证据）

```
$ "…\versions\0.21.0-cn.18\hermes-agent-cn-runtime-win32-x64.exe" --version
Hermes Agent v0.21.0 (2026.8.31)
Install directory: …\versions\0.21.0-cn.18\_internal
Install method: unknown          ← 自包含整包，无 pip 安装元数据，正常
Python: 3.14.7
OpenAI SDK: Not installed        ← 与「非 pip 安装」一致，不是故障
```

## 5. 双版本线比对结论

| 线 | 本机 | 上游 stable | 一致? |
|---|---|---|---|
| 桌面壳 | `0.9.0` | `v0.9.0` | ✅ |
| 运行时 | `0.21.0-cn.18`（内核 `0.21.0`） | `runtime-v0.21.0-cn.18` | ✅ |

→ 结论：**提示正确，已是最新，无需更新。**

## 6. 顺手盘出的可回收物（未执行，仅报告）

| 路径 | 体积 | 建议 |
|---|---|---|
| `runtime\versions\0.19.0-cn.7\` | 273 MB | 上一版运行时，是唯一回滚依据 → **默认保留** |
| `runtime\downloads\0.21.0-cn.18.zip` | 241 MB | 已解压的安装包缓存，可清，但不清也无害 |

## 7. 本次真正踩到的坑（已回写 SKILL.md Pitfalls）

1. `tasklist //FI "IMAGENAME eq hermes-agent-cn-desktop.exe"` 返回空，但桌面端确实在跑
   → 判「在不在跑、跑哪版」读 `desktop-owner.json`。
2. 从 git-bash 用 `cmd //c "…\desktop-bin\hermes.cmd" --version` 只回显 cmd banner，脚本体没跑
   → 取版本直接调 `current.json` 的 `executablePath`（实测 `Hermes Agent v0.21.0 (2026.8.31)`）。
3. `Get-CimInstance Win32_Process -Filter "ParentProcessId=$pid"` 在 bash 里 `$pid` 被外层 shell 吞掉
   → PS 片段里的 `$` 变量包单引号。
4. `logs\update.log` 里 2026-09-09 / 09-20 各有一条 `✗ ZIP update failed: HTTP Error 500`（伴随
   `Saved: …\backups\pre-update-*.zip`），属旧 PyPI 自更新路径，**与本次结论无关**，别误报为升级失败。
