---
name: closedxml-formula-cache-recalc
description: Use when ClosedXML/EPPlus 存盘后公式格读为空或 0，需本机表格引擎补算。
tags: [closedxml,xlsx,com,wps,recalc]
category: productivity
version: 1.0.0
---

# ClosedXML 公式缓存丢失与 COM 补算

## 何时使用

用 ClosedXML/EPPlus 写过 .xlsx 之后还要再读公式格取数；排查「存盘后取到空值/0、AI 提示词里数字凭空消失」；或要给写盘链路加补算与读失败告警时。


## 核心事实（本机 2026-11-30 实测，10 月经营母本）

- `wb.SaveAs()` **一个格都不改**也会丢掉全部公式缓存值：1208 个公式格的 `<v>` 1208 → 0，
  614 个共享公式被展平，definedName 丢失，多出 calcChain.xml。图表/样式/合并单元格无损。
- 后果：同一次运行里「先写盘 → 再打开读公式格」成片拿空值；若被 `catch` 归零，静默进下游（如 AI 提示词）。
- ClosedXML 自带求值引擎救不回来：全簿 1915 个公式格仅 100 个可求值，其余 1815 个抛
  `NotImplementedException: 3D references are not yet implemented`（`SUM(A:B!D2)` 跨表三维、`INDIRECT`、
  `INDEX(...,MATCH(...))` 全废）。
- 正解：**存盘后用本机真实表格引擎重算并保存**。实测 WPS 12 `KET.Application` 补算后缓存 100% 复原，单簿约 3.7s。

## C# 后期绑定要点

```csharp
// ProgID：WPS 表格 = KET.Application（不是 ET.Application，后者常未注册）；回退 Excel.Application
[SupportedOSPlatform("windows")]
private static bool DoRecalc(string full, Type server, string progId)
{
    dynamic app = Activator.CreateInstance(server)!;   // 必须 dynamic
    int openBefore = (int)app.Workbooks.Count;         // 接管基线
    app.Visible = false; app.DisplayAlerts = false;
    dynamic book = app.Workbooks.Open(full, 0, false); // UpdateLinks=0 防「更新链接」模态框挂死 COM
    string actual = (string)book.FullName;             // 只给文件名会落到默认文档目录，必须回读核对
    book.CalculateFullRebuild();                       // 失败降级 app.CalculateFull() → app.Calculate()
    book.Save(); book.Close(false);
    if ((int)app.Workbooks.Count == 0 && openBefore == 0) app.Quit();  // 否则绝不 Quit
}
```

- **不要用 `Type.InvokeMember` 反射**取 COM 属性：加上 `BindingFlags.IgnoreReturn` 会**丢弃返回值**，
  `Workbooks` 恒为 null，且不抛异常，只表现为「拿不到集合」。用 `dynamic` 一次性解决。
- .NET 10 的 `Marshal` **没有** `GetActiveObject`（.NET Framework 才有）。判断「是否复用用户实例」改用
  接管时的 `Workbooks.Count` 基线，比扫进程名（et/wps/ket/excel）准确。
- STA 派生线程执行（写盘常在 Task.Run/MTA），`t.Join(TimeoutMs)` 超时只告警不阻塞业务。
- 文件已被该引擎实例打开时：就地重算 + Save，**不要 Close**（会关掉用户编辑会话）。
- WPS 12 不支持工作簿级 `CalculateFullRebuild`，靠降级链兜住 —— 降级必须写，不能只调一个。

## 验证方法（生产代码优先）

1. 建 harness 工程 `ProjectReference` 指向真实 csproj，**别复制源码逻辑**，否则验的是探针不是产品。
2. 按 OOXML 直接统计缓存保留率（不依赖任何库）：解包 `xl/worksheets/sheetN.xml`，数含 `<f>` 的 `<c>` 中
   同时含 `<v>` 的比例 —— 见 `scripts/cache_stat.py`。
3. 三段对照：磁盘原件 → ClosedXML 存盘后 → COM 补算后；逐区域数 null 数 + 抽几个关键派生格看原值。
4. 别把探针残留写回母本的结论格当真，比对前先确认母本未被自己污染。

## 静默失败显式化

读值 `catch` 不要只 `return 0`。记台账 `Sheet:异常类型 -> 数量/首个坐标(RxCy)`，阶段末汇总输出，
并写明处置建议（「确认存盘后重算是否生效 / 模板是否新增跨表三维引用」）。本例靠它一次就定位了
345 格取数失败，修复后归 0。
