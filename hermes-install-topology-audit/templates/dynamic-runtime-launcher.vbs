# 动态解析 Hermes CN 运行时的 VBScript 启动器（零依赖）

## 用途

Hermes CN 桌面端的运行时版本目录会随升级变化（`runtime\versions\<版本号>\`）。
硬编码路径的启动脚本（启动文件夹里的 `*_Gateway.vbs` 等）会在升级后**静默失效**。

本模板从 `current.json` **动态读取** `executablePath`，**升级后自动跟随**，无需任何维护。

## 为什么用 VBScript 手写 JSON 解析

启动文件夹里的脚本**不能依赖 jq / PowerShell 模块 / 任何外部工具** —— 开机早期环境不完整。
VBScript 是 Windows 自带、零依赖、可在 `WScript.Shell` 里静默运行的唯一稳妥选择。

**只用字符串查找取值**，不需要完整 JSON 解析器 —— 目标字段是扁平字符串，够用且健壮。

## 完整脚本

```vbscript
' ================================================================
' Hermes Gateway autostart — silent, 30s delay
' 动态解析 CN Desktop 当前激活运行时（current.json → executablePath）
' ================================================================
WScript.Sleep 30000

Dim ws, fso, cur, raw, exe, rr, txt, pos, sub2, p1, p2
Set ws  = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

ws.CurrentDirectory = "C:\Users\<user>\AppData\Local\hermes"
ws.Environment("Process")("HERMES_HOME") = "C:\Users\<user>\AppData\Local\hermes"
ws.Environment("Process")("PYTHONIOENCODING") = "utf-8"
ws.Environment("Process")("HERMES_GATEWAY_DETACHED") = "1"

' 定位 current.json
rr  = ws.ExpandEnvironmentStrings("%APPDATA%") & "\cn.org.hermesagent.desktop\runtime"
cur = rr & "\current.json"

If Not fso.FileExists(cur) Then WScript.Quit 1

' 读全文
exe = ""
On Error Resume Next
Set raw = fso.OpenTextFile(cur, 1)
txt = raw.ReadAll
raw.Close
On Error Goto 0

' 定位 "executablePath" 后，取其后第一个冒号后的第一个引号对
pos = InStr(txt, """executablePath""")
If pos > 0 Then
    sub2 = Mid(txt, pos)
    p1 = InStr(sub2, ":")                    ' 字段名后的冒号
    p1 = InStr(p1 + 1, sub2, """")           ' 值的起始引号
    p2 = InStr(p1 + 1, sub2, """")           ' 值的结束引号
    If p1 > 0 And p2 > p1 Then exe = Mid(sub2, p1 + 1, p2 - p1 - 1)
End If

' JSON 里是双反斜杠，还原为单反斜杠
exe = Replace(exe, "\\", "\")

If exe = "" Then WScript.Quit 1
If Not fso.FileExists(exe) Then WScript.Quit 1

ws.Run """" & exe & """ gateway run", 0, False
```

## 关键点

| 要点 | 说明 |
|---|---|
| `InStr(sub2, ":")` 先找冒号 | 防止字段名本身含引号导致偏移 |
| `p1 + 1` 起再找引号 | 跳过起始引号本身，否则取到空串 |
| `Replace(exe, "\\", "\")` | **不可省**。JSON 转义后是 `C:\\Users\\...`，直接用路径不存在 |
| `fso.FileExists(exe)` 兜底 | 路径漂移/运行时装坏时直接退出，不产生僵尸进程 |
| `ws.Run(cmd, 0, False)` | `0` = 隐藏窗口；`False` = 不等待（后台守护） |

## 必须先做脱离宿主验证

**不要直接放进启动文件夹等重启验证。** 用 `cscript` 单独跑解析逻辑，与 PowerShell 独立解析结果对照：

```powershell
# 把解析部分抽出来做成 echo 版，用 cscript 执行
& cscript //nologo "$env:TEMP\_vbstest.vbs"

# 对照基准（PowerShell 独立解析）
$j = Get-Content "$env:APPDATA\cn.org.hermesagent.desktop\runtime\current.json" -Raw -Encoding UTF8 | ConvertFrom-Json
"$($j.executablePath)  存在: $(Test-Path $j.executablePath)"
```

**两者的 `unescaped exe` 必须完全一致，且 `FileExists = True`** 才算通过。

实测通过输出：

```
pos of executablePath: 296
raw exe:        C:\\Users\\...\\versions\\0.19.0-cn.7\\hermes-agent-cn-runtime-win32-x64.exe
unescaped exe:  C:\Users\...\versions\0.19.0-cn.7\hermes-agent-cn-runtime-win32-x64.exe
exe exists: True
```

> 抽测试版时注意：`Set-Content -Encoding ASCII` 写 `.vbs`（含中文注释时用 UTF-8 需带 BOM，ASCII 版跑测试最省事）。

## 相关

- 使用场景与时机见 `SKILL.md` 的「第 3.5 原则」与「第 4 原则」
- CLI 侧对应物见 `templates/hermes-cli-wrapper/`（`hermes.cmd` + `hermes.sh`）
