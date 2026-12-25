# 桌面模型下拉窗取证配方（2026-10-23 实测，runtime 0.21.0-cn.18）

用户报「对话框选模型的下拉窗与配置不一致」时的完整排查路径。本机结论先记住：**配置正确、实际调用正确，差异只存在于展示层**。

## 三步核实“实际生效”（先做这三步，多数情况到此为止）
1. **config.yaml**：`model.default/provider/base_url` ＋ `providers.<p>.models` 声明（`C:/Users/Administrator/AppData/Local/hermes/config.yaml`）。
2. **CLI 只读探针**：`$LOCALAPPDATA/hermes/bin/hermes.cmd model < /dev/null`。该 cmd 已是动态解析版（内部读 `%APPDATA%/cn.org.hermesagent.desktop/runtime/current.json` 的 `executablePath`，2026-10-23 cat 验证），免疫版本升级；等效做法是直调 current.json 里的 exe。看输出里 `(●) N. xxx ← currently active` 即当前生效。
3. **实际调用审计**：`grep -a "API call #" $LOCALAPPDATA/hermes/logs/agent.log | tail -20` —— 每行的 `model=... provider=...` 是铁证，还带缓存命中率。

三条一致 ⇒ 配置层没问题，继续往下查展示层。

## 桌面下拉的数据链（为什么“看着乱”）
- 前端：ChatPage 模型选择器 `getModelOptions()` → `GET http://127.0.0.1:9120/api/model/options?include_unconfigured=1&refresh=1`；Dashboard ModelsPage 的 Set Main Model / Auxiliary / MoA 选模型也走同一接口。
- `include_unconfigured=1` 是前端硬编码 → 下拉**故意**混入未配置条目，共四类来源：
  1. 39 个内置 provider 目录行（配置层不可删，只能 provider_order 调序）；
  2. 已配置 provider（`providers:` / `custom_providers:`，provider_order 控序）；
  3. **在线模型缓存** `C:/Users/Administrator/AppData/Local/hermes/provider_models_cache.json`（结构 `{provider: {fp, at, models[]}}`；桌面每次启动对带 key 的 provider 实时拉取。本机 2026-10-23 缓存：deepseek 3 个、alibaba-cn 140+ 条、opencode-free 等）；
  4. **历史已保存模型** `C:/Users/Administrator/AppData/Local/hermes/models.json`（结构 `[{id,name,provider,model,baseUrl,createdAt}]`。本机残留 4 条：`deepseek-v4-flsh`（**名字拼错**）、`doubao-seed-2-0-lite-260428`（baseUrl 指向**按量端点** `/api/v3`）、custom `deepseek-v4-flash`、`deepseek-v4-pro`）。
- **CLI 选择器 ≠ 桌面下拉**：CLI 只显示内置目录＋已配置组；第 3、4 类只在桌面下拉出现（依据 include_unconfigured=1 的链路；最终每条是否渲染待现场确认，但缓存/收藏文件确凿存在且当日刷新）。

## 清理选项（均须用户点头，不动主模型）
- models.json 历史条目：备份后删条目或清空（纯 UI 收藏数据，不归 config.yaml 管，直接编辑文件，桌面重启生效）。
- 内置目录行删不掉（产品设计）；providers/custom_providers 走 `config set/unset`。
- 改前 `cp config.yaml config.yaml.bak-<ts>`，cp models.json 同理。

## :9120 Dashboard API 的鉴权边界（想直接拉下拉数据时）
- `/api/health` 免鉴权（回 `{"ok":true,"version":...}`）；其余 `/api/*` 一律 401。
- 鉴权头 `X-Hermes-Session-Token`，值由 Electron 注入 `window.__HERMES_SESSION_TOKEN__`，**本地不落盘**（hermes-desktop 的 Local Storage leveldb 里只有无关键名）→ 外部 curl 读不到 model/options。
- 要真实下拉数据：让用户在已登录的 Dashboard 浏览器页 F12 console 跑 `fetch('/api/model/options?include_unconfigured=1').then(r=>r.json()).then(console.log)`。
- 端点清单取证：`grep -oE "/api/[a-z0-9/_-]+"` 打 `.../Hermes Agent CN Desktop/dashboard/web_dist/assets/api-*.js`（chunk 名随版本变，先 ls assets 找 api- 开头的 js）。鉴权头名也在同文件 grep `X-Hermes-Session-Token`。

## 别走的死路（实测扑空处）
- **CDP 9222**：打包版 Electron 桌面**必关**（dev-cdp.ts 打包构建无 override）；本机 netstat 看到的 8588/8590 LISTENING 是系统 HiviewService，不是调试口。绝不重启用户桌面进程去开 CDP。
- **后端源码**：PyInstaller onedir 运行时（`.../runtime/versions/<ver>/_internal/hermes_cli/`）只有 data/observability/web_dist，**无 .py 源码**——想 grep 服务端 model/options 组装逻辑会扑空，改从前端 chunk 逆推。
- logs/gui.log 只记 cron scheduler 启动行，无模型信息；模型证据在 agent.log。

## 进程拓扑速查
- `hermes-agent-cn-desktop.exe` = Electron 主程序（PID 见 desktop-owner.json 的 desktopPid）。
- `hermes-agent-cn-runtime-win32-x64.exe` = 同一 exe 双角色：dashboard 监听 :9120（desktopPid/dashboardPid 记在 desktop-owner.json），也是 CLI 本体。
- `C:/Users/Administrator/AppData/Roaming/cn.org.hermesagent.desktop/runtime/` 下：current.json（版本/executablePath）、desktop-owner.json（apiBaseUrl/claimedPorts/hermesHome）、desktop-control.json（managed 模式期望状态）。
