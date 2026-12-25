#!/usr/bin/env bash
# ============================================================
# Hermes CLI wrapper (git-bash) — 动态解析 CN 桌面端运行时
#
# 为什么不硬编码路径：桌面端升级后 runtime/versions/ 会换目录，
# 读 current.json 可自动跟随，无需改脚本。
#
# 部署位置：$HOME/bin/hermes.sh（需在 PATH 中且可执行）
# 验证：bash hermes.sh --version  → 应输出真身版本
# ============================================================
set -euo pipefail

RR="${APPDATA:-$HOME/AppData/Roaming}/cn.org.hermesagent.desktop/runtime"
CUR="$RR/current.json"

if [ ! -f "$CUR" ]; then
  echo "[hermes] current.json not found: $CUR" >&2
  exit 1
fi

# 提取 executablePath（JSON 里是 Windows 反斜杠路径，需去 CR）
EXE="$(powershell -NoProfile -Command \
  "(Get-Content -Raw -Encoding UTF8 '$CUR' | ConvertFrom-Json).executablePath" 2>/dev/null | tr -d '\r')"

if [ -z "$EXE" ]; then
  echo "[hermes] cannot resolve runtime executable from $CUR" >&2
  exit 1
fi

# 转换为 git-bash 可识别的 POSIX 路径
if command -v cygpath >/dev/null 2>&1; then
  EXE_POSIX="$(cygpath -u "$EXE")"
else
  EXE_POSIX="$EXE"
fi

if [ ! -f "$EXE_POSIX" ]; then
  echo "[hermes] runtime executable not found: $EXE_POSIX" >&2
  exit 1
fi

exec "$EXE_POSIX" "$@"
