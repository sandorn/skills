---
name: closedxml-formula-cache-recalc
description: Use when ClosedXML 存盘后公式格读为空或 0，需本机表格引擎（WPS/Excel COM）补算。
tags: [closedxml,xlsx,com,wps,recalc]
category: productivity
version: 1.1.0
---

# ClosedXML 公式缓存丢失与本机 COM 补算

## 何时使用

用 ClosedXML 写过 .xlsx 之后还要再读公式格取数；排查「存盘后取到空值/0、下游数字凭空消失」；或要给写盘链路加补算与读失败告警时。

实测范围只有 ClosedXML 0.105。换 EPPlus/openpyxl 等其它写库时不要照搬本文数字，先跑一遍缓存体检确认症状是否相同。

## 动手前先保住真实母本

- 验证写盘链路一律用母本**副本**。原件先在同目录改名/加时间戳留存（沿用该目录已有的 `.bak_*` 约定，不删不移走），确认副本上能复现问题再动原件。
- 探针与试验脚本会把测试值写进真实母本的结论格。每轮体检前先核对工作件与留存件 md5，别拿被自己污染过的文件当基准。

## 核心事实（样本：单簿 1208 公式格 / 全簿 1915 公式格）

1. **ClosedXML 打开→原样另存（一个格都不改）就丢全部公式缓存值**：磁盘母本 1208/1208 含 `<v>`，存盘后 1208/0；共享公式被展平、definedName 丢失，另存出 `calcChain.xml`。
   图表部件、图表引用、图表缓存点、合并单元格、单元格样式 **无损** —— 只有公式缓存值会没。
2. ClosedXML 自己的求值器救不回来：跨表/三维引用（`SUM(北京中言:君康经纪!D2:D12)`）、`INDIRECT` 拼接跨表引用全部抛
   `NotImplementedException: 3D references are not yet implemented`。样本里 1915 个公式格只能算出 100 个。
3. 结论：**想要正确值必须用真实表格引擎重算**。库内求值器不可信；`ReadCell/ReadRange` 拿到的是缓存值，缓存没了就返回空。
4. 症状静默：读空后被上层 `catch → return 0` 吞掉，报表/AI 提示词里数字凭空消失或归零，无任何报错——所以修复必须配「读失败台账」（见下）。

## 补算做法（本机 COM，无需 Interop NuGet 包）

写盘后（或下次打开前）用真实引擎重算并保存：

```csharp
dynamic app = Activator.CreateInstance(server);   // server = Type.GetTypeFromProgID("KET.Application") ?? ("Excel.Application")
app.Visible = false; app.DisplayAlerts = false;
dynamic books = app.Workbooks;
int before = books.Count;                          // 接管基线
var wb = books.Open(path, UpdateLinks: 0);
wb.FullName ...                                     // 回读核对，见下条 pitfall
wb.CalculateFullRebuild(); wb.Save(); wb.Close(false);
if (before == 0 && app.Workbooks.Count == 0) app.Quit();   // 只有「接管时 0 簿且用完仍 0 簿」才 Quit
```

已验证的坑（每条都会导致「以为补算了其实没有」）：

- **不要用 `Type.InvokeMember` + `BindingFlags.IgnoreReturn` 取值**——该 flag 丢弃返回值，`Workbooks` 恒为 null，报「无法取得 Workbooks 集合」。COM 后期绑定一律用 `dynamic`。
- **.NET 10 的 `Marshal` 没有 `GetActiveObject`**（编译期 CS0117）。别指望拿运行中实例，直接 `Activator.CreateInstance` 新建进程，靠 Workbooks.Count 基线决定是否 `Quit`，就不会杀掉用户正在编辑的实例。
- **必须传绝对路径，且回读 `wb.FullName` 核对**。只给文件名时引擎会落到自己的默认文档目录，你以为保存的是工作路径，实际在别处留了副本。
- **WPS 12 不支持工作簿级 `CalculateFullRebuild`**：降级链 `CalculateFullRebuild → CalculateFull → Calculate`，逐级 try，命中即记录实际用的是哪一级（别假定一定成功）。
- **文件已被引擎打开时不要 Close**，就地重算保存即可，避免把用户窗口关掉。
- 时序上「写盘后」和「下次读前」两端都要 flush（`FlushPending` / `FlushAll`），只挂一端会在中途中断时漏补算。
- 补算完必须验：日志报 `成功=N 失败=0` 不等于磁盘真有缓存，回到下面「验证方法」实测。

## 验证方法（别用被验证的库自证）

1. 用 **PowerShell/COM 独立补算一份**，再用 zip/XML 层面数缓存，证明机制成立后才接进产品代码——与产品代码共用同一库或同一封装做对照属循环论证，看不出 COM 层的问题。
2. 按 OOXML 直接统计缓存保留率（不依赖任何库）：解包 `xl/worksheets/sheetN.xml`，数含 `<f>` 的 `<c>` 中同时含 `<v>` 的比例——见 `scripts/cache_stat.py`，一次传「原件 / 存盘后 / 补算后」三份横向对比。补算后应回到 100%（1208/1208）且共享公式复原，同时图表部件数与合并单元格数与原件一致。
3. 端到端验收看「读值失败数」是否归 0，而不是看流程跑完。

## 读失败必须显式化（与补算同批上）

读值 `catch` 不要只 `return 0`。记台账 `Sheet:异常类型 -> 数量/首个坐标(RxCy)`，阶段末汇总输出，并写明处置建议（「确认存盘后重算是否生效 / 模板是否新增跨表三维引用」）。没有台账时这类缺陷表现为成片静默空值，跑几百个格也看不出是哪一步坏的；有台账则一次就报出全部失败点与补算开关的关系。

## 配置默认值

给补算加开关（如 `recalc_after_save=true` / `recalc_timeout_ms=60000`）时，**默认开**——关掉的修复等于没修；同时保留关闭通道给没装任何表格引擎的机器，并在跳过时打一行日志说明原因（静默跳过最容易被当成已经补算）。
