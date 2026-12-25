# VBE CodeModule 注入与 Normal.dotm 部署

本文全部结论均来自本机实测（WPS `KWPS.Application` 12.0，pywin32 经 uv 加载），非文档推断。

---

## 1. 依赖与宿主

```bash
# pywin32 不在基础 python，不要 pip install（PEP668/uv 托管）
uv run --with pywin32 python inject_normal_dotm.py <dotm> <bas>
```

```python
import win32com.client as win32
app = win32.gencache.EnsureDispatch("KWPS.Application")
print(app.Version)   # 12.0
```

`Word.Application` 在无 MS Office 的机器上会被 WPS 接管，部分环境 `ET.Application` 报「未注册类」需换 ProgID 重试；文字端直接用 `KWPS.Application` 最稳。

---

## 2. 定位工程：只能按 FileName 的 basename 比对

```python
def find_project(app, target_path):
    base = os.path.basename(target_path).lower()
    for proj in app.VBE.VBProjects:
        try:
            if os.path.basename(proj.FileName or "").lower() == base:
                return proj
        except Exception:
            continue
    return None
```

要点：

- **必须忽略大小写**：路径大小写在不同入口不一致（`Kingsoft` vs `kingsoft`）。
- `proj.FileName` 可能抛异常或为空，逐个 try。
- 未命中时**不要回退 `ActiveVBProject`**——那个常常是 Normal 工程，会把代码写错地方（本机曾因此污染模板）。正确做法是把所有工程的 `Name` / `FileName` 打出来再判断。

### 未保存文档的工程名是虚拟的

新建未保存文档的工程 `FileName` 形如：

```
C:\Users\...\Kingsoft\WPS Office\12.1.0.29158\office6\文字文稿1
```

不是磁盘路径，按文件名永远匹配不到。此时改用 `app.VBE.ActiveVBProject`（因为是刚新建的活动文档，安全）或按 `VBComponents` 内容识别。

---

## 3. 写入

```python
code = open(src, "r", encoding="utf-8", newline="").read()
code = code.replace("\r\n", "\n").replace("\n", "\r\n")   # AddFromString 需要 CRLF

comp = next(c for c in proj.VBComponents if c.Name == "ThisDocument")
cm = comp.CodeModule
if cm.CountOfLines > 0:
    cm.DeleteLines(1, cm.CountOfLines)
cm.AddFromString(code)
```

- 模块名固定 `ThisDocument`（模板/文档工程都有）。
- `AddFromString` 是**追加**语义，必须先 `DeleteLines` 清空，否则内容叠加。
- `.bas` 导入 `VBComponents.Import(path)` 也行，但会生成「模块1」这类新模块，语义上和写 `ThisDocument` 不同——按交付要求选。

---

## 4. 回读比对：必须 lower()

**VBE 保存时会规范化成员名大小写**：`Count` → `count`、`Text` → `text`、`SubMatches` → `submatches`。VBA 本身不区分大小写，功能等价，但逐行字符串比对会产生大量假差异（本机 998 行源码出现 43 处）。

```python
got = [cm.Lines(i, 1).rstrip() for i in range(1, cm.CountOfLines + 1)]
real = [i + 1 for i in range(min(len(got), len(expected)))
        if got[i] != expected[i] and got[i].lower() != expected[i].lower()]
```

`real` 必须为空。剩下的长度差通常只是尾部空行：源码末尾一个 `\n` 会让 VBE 多算 1~2 行空行（998 行源码 → `CountOfLines` 报 1000），属正常。

---

## 5. 真实 Normal.dotm 直接 Open 会挂起

实测对照：

| 操作对象 | 结果 |
|---|---|
| Temp 副本 `deploy_wps_zhCN.dotm` | `Open` 1.4s，全流程 2.6s ✔ |
| 真实 `.../templates/wps/zh_CN/Normal.dotm` | 挂起 300s 超时，无异常抛出 ✘（复现两次） |

因此固定策略：**副本写入 → 回读通过 → sha256 → copy2 回填 → 再 sha256 复核**。回填后不要再 Open 真身去验；用哈希证明「真身 == 已通过回读的副本」即可。

---

## 6. `app.Quit()` 可能挂起

文档全部 `Close` 之后 `app.Quit()` 仍可能不返回（WPS 虚拟文稿尤其）。

- 不要把关键逻辑放在 `Quit()` 之后。
- `Quit()` 包在 `try/except` 里，且视为「尽力而为」。
- 脚本结束后检查孤儿：`Get-Process wps | Where MainWindowHandle -eq 0 | Stop-Process -Force`。
- 因此验收脚本**用后台跑 + notify**，前台超时会中断且留下孤儿毒化后续调用。

---

## 7. 孤儿进程毒化 COM 的识别

```powershell
Get-Process wps | Select-Object Id, StartTime, MainWindowTitle, MainWindowHandle | Format-List
```

孤儿特征：

- `MainWindowHandle = 0`、`MainWindowTitle` 空 → 无界面自动化实例
- 多个进程 `StartTime` **完全相同** → 同一次 `EnsureDispatch` 拉起的一批

判据组合足够安全：用户自己开的 WPS 一定有窗口句柄。只杀 `MainWindowHandle -eq 0` 的，保留 `wpscloudsvr.exe`（云盘服务，非文档宿主）。

清理后先做**单副本冒烟测试**（每步打时间戳），确认 2~3 秒跑通再全量部署——不要直接又跑全量脚本。

---

## 8. VBScript.RegExp 限制

- **不支持非捕获组** `(?:...)`，必须全部写成捕获组 `(...)`，靠 `SubMatches(1)` 取目标。
- `SubMatches` **0-based**：`(^|[^0-9])([0-9]{1,3}(,[0-9]{3})+)` 中 `SubMatches(0)` 是前置字符、`SubMatches(1)` 是数字本体。
- `.Pattern` 反斜杠在 VBA 源码里写 `\d`（单反斜杠）；写成 `\\d` 是常见事故，会让「第1章」这类阿拉伯数字识别全部失效。

---

## 9. 实测流程骨架

```
copy2 真身 -> /Temp/deploy_<tag>.dotm
  独立 KWPS 会话：
    Open 副本 -> find_project(FileName) -> ThisDocument
    -> DeleteLines -> AddFromString -> Save -> Close
    -> 重新 Open 只读 -> 回读 -> Close
  -> 实质差异=0 且 MsgBox 残留=0 才继续
sha256(副本) == sha256(copy2 回填后的真身)
  主模板 Documents.Add(真身) 实跑宏，计时 + 断言
```

每个目标用**独立 app 会话**（写入、回读完即 Quit），避免三个同名 `Normal.dotm` 工程在同一实例里冲突。
