# MsgBox 静默化：分类处置

「去掉 MsgBox」不是全文删除。按语义分三类，误删会丢掉必要的错误可观测性。

---

## 分类对照

| 类型 | 典型原文 | 处置 | 理由 |
|---|---|---|---|
| 完成提示 | `MsgBox "已完成普通公文格式化", vbInformation` | **删除** | `Application.StatusBar` 已在用，弹窗纯打断 |
| 前置校验 | `MsgBox "文档中没有表格！", vbExclamation` | 改 `Exit Sub` 静默退出 | 空对象直接返回，无需人确认 |
| 异常处理 | `MsgBox "表格格式化出错！" & Err.Number` | `Debug.Print` + `StatusBar` | 批量流程中间弹窗会中断整批；错误仍可事后查 |

---

## 写法

### 前置校验 → 静默退出

```vba
' 前
If totalCount = 0 Then
    MsgBox "文档中没有表格！", vbExclamation
    Exit Sub
End If

' 后
If totalCount = 0 Then Exit Sub   ' 无表格则静默退出，不弹窗打断
```

### 异常处理 → 立即窗口 + 状态栏

```vba
ErrHandler:
    ' 不弹窗打断批量流程；错误写入立即窗口与状态栏，便于事后排查
    Debug.Print "表格格式化出错 错误号:" & Err.Number & " 描述:" & Err.Description
    Application.StatusBar = "表格格式化出错（" & Err.Number & "），详见立即窗口。"
End Sub
```

`Debug.Print` 输出到 VBE 立即窗口（`Ctrl+G` 查看），用户随时可查，且不阻塞。

---

## 顺带必须处理的三个隐患

去掉弹窗后，宏进入「无人值守可链式调用」状态，以下问题会暴露出来：

1. **UndoRecord 悬挂**：异常跳转到 `Cleanup` 而没 `EndCustomRecord`，留下悬挂撤销记录。用模块级 `mUndoStarted` 标志兜底：

   ```vba
   Cleanup:
       If mUndoStarted Then
           On Error Resume Next
           undo.EndCustomRecord
           mUndoStarted = False
           On Error GoTo 0
       End If
   ```

2. **收尾顺序**：删掉完成弹窗后，确保收尾顺序是 `StatusBar = False` → `DisplayAlerts = True` → `ScreenUpdating = True`。

3. **字面量样式名**：`MsgBox` 之外最容易被静默异常吞掉的是 `"Normal"` / `"正文"` 这类字符串样式名。中文版 WPS 下 `"Normal"` 可能不存在。改内置常量：

   ```vba
   .Style = wdStyleNormal
   .Range.Style = wdStyleNormal
   ```

   若确实需要中文名兜底，用「常量优先 + 中文名 fallback」的 `SetParaStyle` 模式，两个都失败则跳过，不要让异常终止整个流程。

---

## 验证「真的没弹窗」

同步 COM 调用遇到 `MsgBox` 会**阻塞到脚本超时**。所以：

```python
t0 = time.time()
app.Run("自动格式化文档")
print(f"{time.time() - t0:.2f}s")   # 本机实测 0.05~0.1s
```

能在 0.1 秒内返回，就是无弹窗的强证据。若挂住 → 还有 MsgBox 漏网，回去全文搜。

注意校验脚本本身不要被注释骗过：版本头注释里写「去除全部阻塞式 MsgBox」会让 `assert "MsgBox" not in text` 误报，需按行过滤 `not l.lstrip().startswith("'")`。
