---
name: dotnet-wpf-release-verify
description: Use when 发布/替换 WPF(.NET -windows) 单文件交付件，或处理 CA1416、启动即退。
tags: [dotnet,wpf,publish,ca1416,smoketest]
category: software-development
version: 1.1.0
---

# .NET WPF 发布与交付核验

## 何时使用

要发布或替换 .NET WPF 桌面交付 exe；交付件装上即闪退/启动即退；csproj 关了 `GenerateTargetFrameworkAttribute` 导致 CA1416 刷屏；需要判定旧交付件到底是自包含还是框架依赖时。

## 单文件 WPF 交付的三个必需开关

```bash
dotnet publish ./App.csproj -c Release -r win-x64 \
  --self-contained true -p:PublishSingleFile=true \
  -p:IncludeNativeLibrariesForSelfExtract=true -o ./publish
```

- 漏 `--self-contained true` → 产物约 11MB（框架依赖），目标机没装对应运行时就起不来，且与在用交付件形态不一致。
- 漏 `IncludeNativeLibrariesForSelfExtract` → 产物看着正常（约 136MB vs 正确 144MB），**启动即退**：WPF 原生库（`wpfgfx*`、`PresentationCore`）在单文件包内解析不到，抛 `System.DllNotFoundException`（`MS.Internal.WindowsBase.NativeMethodsSetLastError.SetWindowLongPtrWndProc`），退出码 `0xC0000409`（`-1073740771`，fail-fast）。
- 尺寸是快速判别线索：框架依赖 ~11MB / 自包含缺原生库 ~136MB / 正确 ~144MB。

## 交付件形态判定（不要猜）

用二进制探针看内嵌程序集名，比读 csproj 历史或猜命令可靠：

```python
blob = open(exe, "rb").read()
for k in (b"wpfgfx", b"PresentationCore.dll", b"System.Private.CoreLib.dll"):
    print(k.decode(), blob.count(k))     # 全 0 => 框架依赖
```

**旧交付件能跑、新包崩，先做三跑对照再改代码**（顺序很关键，一步就能排除代码嫌疑）：

1. 留存旧件（同目录副本）—— 起得来 → 环境/运行时/配置无关。
2. `bin/Release/<tfm>/<rid>/App.exe`（非单文件）—— 起得来 → **代码无关**，问题只在打包。
3. 新单文件包 —— 崩 → 纯发布参数问题，直接指向 `IncludeNativeLibrariesForSelfExtract`。

遇到「启动即退」先去查 Windows 事件日志（`Application Error` + `.NET Runtime` 里的异常类型与模块），不要先怀疑新写的业务代码。

## 发布后必须冒烟（未冒烟的交付件不算交付）

判据是「有窗口标题的存活进程」，不是「命令返回 0」：

```powershell
pwsh -NoProfile -File scripts/smoke_exe.ps1 -Exe D:\deploy\App.exe -WorkDir D:\deploy -Wait 15
```

要点：`Start-Process` 拿 PID → 等待 → `Get-Process` 看存活 + `WorkingSet64` + `MainWindowTitle`；窗口标题非空才算真起来了（有进程无窗口 = 卡在初始化，也不算通过）；再 `Stop-Process` 确认无残留。别用 `cmd //c start` 冒烟，只回提示符，是假阴性。

查 WER 事件时 **`StartTime` 必须取本次启动时刻**，否则读到的是上一轮的旧崩溃，会把已经修好的包判成 still broken。

## 替换生产交付件的动作次序

1. 先停进程 → 2. 旧件就地改名留存（`.bak_日期_时间`，不删不移走）→ 3. 覆盖新 exe + 同步随包资源（模板/提示词等）→ 4. 就地冒烟 → 5. 核对 exe md5 与发布包一致、残留进程为 0。

留存文件命名跟随该目录已有约定，不要自创一套。

## CA1416 与平台契约

csproj 里 `GenerateTargetFrameworkAttribute=false` 时，加 `<SupportedPlatform Include="windows" />` **不生效**（属性不生成，分析器仍刷屏）。正确做法：

- 只在真正调 COM/WPF/Win32 的方法上标 `[SupportedOSPlatform("windows")]`；
- 公开门面（静态入口、被到处调用的方法）**不加**平台契约，改为入口 `if (!OperatingSystem.IsWindows()) return;` 守卫；
- 目的是既清告警，又不强迫所有调用方一起平台化。

## 文档同步

发布命令写进 docs 时，把「三个开关都不能省」和漏掉时的症状一起写上，并记实测产物尺寸；只贴命令的文档下次照样踩。
