---
name: dotnet-wpf-release-verify
description: Use when 发布/替换 WPF(.NET -windows) 单文件交付件，或处理 CA1416、启动即退。
tags: [dotnet,wpf,publish,ca1416,smoketest]
category: software-development
version: 1.0.0
---

# WPF 桌面交付件发布与替换核验

## 何时使用

要发布或替换 .NET WPF 桌面交付 exe；交付件装上即闪退/启动即退；csproj 关了 `GenerateTargetFrameworkAttribute` 导致 CA1416 刷屏；需要判定既有交付件是自包含还是框架依赖时。


## 发布参数三连（少一个就出废包）

```powershell
dotnet publish .\App.csproj -c Release -r win-x64 --self-contained true `
  -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true -o .\publish
```

- `--self-contained false` 出 11MB 框架依赖包：换到未装对应桌面运行时的机器直接打不开。
- 漏 `IncludeNativeLibrariesForSelfExtract=true`：**WPF 起窗口即崩**，产物小 ~8MB。事件日志特征
  `System.DllNotFoundException` 在 `MS.Internal.WindowsBase.NativeMethodsSetLastError.SetWindowLongPtrWndProc`，
  进程退出码 `0xC0000409` / WER 记 `0xC000041D`。
- 旧交付件用什么形态，别猜文档，**取证**：二进制里扫标记字符串，自包含会内嵌运行集文件名。

```python
data = open(exe,'rb').read()          # 有 wpfgfx / PresentationCore.dll / System.Private.CoreLib → 自包含
```

## 启动即退的三分判定

同机三跑，一次分离「代码问题 / 打包问题 / 环境问题」：
1. 留存的旧 exe（改名副本）—— 活 → 环境与配置没问题；
2. `bin/Release/<tfm>/<rid>/App.exe`（非单文件）—— 活 → 业务代码没问题；
3. 新单文件包 —— 崩 → 纯发布参数问题。本例即此路径，直接指向 `IncludeNativeLibrariesForSelfExtract`。

冒烟判据（别只看退出码，GUI 用 `start` 常假阴性）：

```powershell
$p = Start-Process -FilePath $exe -WorkingDirectory $dir -PassThru
Start-Sleep 15; if (Get-Process -Id $p.Id) { 存活 + WorkingSet64 + MainWindowTitle }
```

窗口标题非空才算真起来了。事后查 WER：`Get-WinEvent Application` 过滤 `Application Error|.NET Runtime`，
**时间戳必须晚于本次启动**，否则读到的是上一轮的旧崩溃（我在此踩过一次假阴性）。

## CA1416 与 GenerateTargetFrameworkAttribute

csproj 里 `<GenerateTargetFrameworkAttribute>false</GenerateTargetFrameworkAttribute>` 会让分析器把程序集
当**平台中立**，`net10.0-windows` 也照样刷 CA1416；此时 `<SupportedPlatform Include="windows" />` 实测不生效。

正解 = 按成员标注，而不是全类标注：

- 真正调 COM/P-Invoke 的方法加 `[SupportedOSPlatform("windows")]`；
- 公开门面（开关、计数、`FlushAll()` 之类）不加，并在入口写 `if (!OperatingSystem.IsWindows()) return;` ——
  守卫与调用同方法内即静默 CA1416，且语义本就正确；
- 否则调用方（ViewModel/Service）会被迫一起背平台契约，改动外溢。

## 替换交付件纪律

- 原件改名留存，跟随该目录既有命名习惯（如 `NetMiner.exe.bak_20261130_103524`），**不删**。
- 交付目录的用户配置（`project.toml` 等）**不覆盖**，只增量同步程序与本应随程序走的资源。
- 替换后三方核对 md5：发布包 ↔ 交付件 ↔ 源码真相源；资源文件逐份比，相同的别动。
- 交付件目录若并存多个 `.bak_*`，说明用户手工管理过版本，沿用其约定而不是另发明一套。
