@echo off
rem ============================================================
rem Hermes CLI wrapper (Windows cmd) — 动态解析 CN 桌面端运行时
rem
rem 为什么不硬编码路径：桌面端升级后 runtime\versions\ 会换目录，
rem 读 current.json 可自动跟随，无需改脚本。
rem
rem 部署位置：%USERPROFILE%\bin\hermes.cmd（需在 PATH 中）
rem 验证：cmd /c "hermes.cmd --version"  → 应输出真身版本
rem ============================================================
setlocal
set "RR=%APPDATA%\cn.org.hermesagent.desktop\runtime"
set "CUR=%RR%\current.json"

if not exist "%CUR%" (
    echo [hermes] current.json not found: %CUR% 1>&2
    exit /b 1
)

rem 注意：变量必须在 FOR 循环外算好（循环内 %APPDATA% 展开时机不对）
set "EXE="
for /f "usebackq delims=" %%L in (`powershell -NoProfile -Command "$j=Get-Content -Raw -Encoding UTF8 '%CUR%' | ConvertFrom-Json; Write-Output $j.executablePath"`) do set "EXE=%%L"

if not defined EXE (
    echo [hermes] cannot resolve runtime executable from %CUR% 1>&2
    exit /b 1
)
if not exist "%EXE%" (
    echo [hermes] runtime executable not found: %EXE% 1>&2
    exit /b 1
)

"%EXE%" %*
exit /b %ERRORLEVEL%
