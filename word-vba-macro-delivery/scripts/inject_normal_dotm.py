#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 VBA 源码写入 Word/WPS 的 .dotm/.docm（ThisDocument 模块），副本写入 + 回读 + 哈希回填。

用法:
    uv run --with pywin32 python inject_normal_dotm.py <目标dotm> <源码bas> [--inplace]

默认（推荐）: 写 Temp 副本 -> 回读比对 -> sha256 -> copy2 回填真身
--inplace   : 直接写目标（仅当目标不是 Normal.dotm 这类全局模板时才用）

实测硬约束（勿改）:
  1) 真实 Normal.dotm 直接 Documents.Open 会挂起 300s 无异常；副本则 2.5s 完成。
  2) 工程定位按 FileName 的 basename 忽略大小写比对；未保存文档是虚拟名，匹配不到。
  3) VBE 保存会规范化成员名大小写（Count->count），比对必须 lower()。
  4) app.Quit() 可能挂起，异常路径不要依赖它；跑完检查无窗口 wps.exe 孤儿。
"""
import hashlib
import os
import shutil
import sys
import time

import win32com.client as win32

TMP = os.environ.get("TEMP") or "/tmp"


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def norm(s):
    return s.replace("\r\n", "\n").replace("\r", "\n")


def find_project(app, target):
    base = os.path.basename(target).lower()
    for proj in app.VBE.VBProjects:
        try:
            if os.path.basename(proj.FileName or "").lower() == base:
                return proj
        except Exception:
            continue
    return None


def thisdoc(proj):
    for c in proj.VBComponents:
        if c.Name == "ThisDocument":
            return c
    return None


def write_and_readback(path, expected, payload):
    """独立 app 会话：写入并回读，返回 (写入前行数, 回读行, 实质差异行号, MsgBox 代码行)。"""
    app = win32.gencache.EnsureDispatch("KWPS.Application")
    doc = None
    got = []
    before = -1
    try:
        app.Visible = False
        try:
            app.DisplayAlerts = 0
        except Exception:
            pass

        doc = app.Documents.Open(path, ReadOnly=False, AddToRecentFiles=False)
        proj = find_project(app, path)
        if proj is None:
            return -1, [], ["工程未找到"], []
        cm = thisdoc(proj).CodeModule
        before = cm.CountOfLines
        if before > 0:
            cm.DeleteLines(1, before)
        cm.AddFromString(payload)
        doc.Save()
        doc.Close(SaveChanges=0)
        doc = None

        doc = app.Documents.Open(path, ReadOnly=True, AddToRecentFiles=False)
        proj = find_project(app, path)
        cm = thisdoc(proj).CodeModule
        got = [cm.Lines(i, 1).rstrip() for i in range(1, cm.CountOfLines + 1)]
        doc.Close(SaveChanges=0)
        doc = None
    finally:
        if doc is not None:
            try:
                doc.Close(SaveChanges=0)
            except Exception:
                pass
        try:
            app.Quit()
        except Exception:
            pass

    n = min(len(got), len(expected))
    real = [i + 1 for i in range(n)
            if got[i] != expected[i] and got[i].lower() != expected[i].lower()]
    msgbox = [l for l in got if "msgbox" in l.lower() and not l.lstrip().startswith("'")]
    return before, got, real, msgbox


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(2)
    target = os.path.abspath(sys.argv[1])
    src = os.path.abspath(sys.argv[2])
    inplace = "--inplace" in sys.argv

    if not os.path.isfile(target):
        log("目标不存在:", target)
        sys.exit(2)

    text = norm(open(src, "r", encoding="utf-8", newline="").read())
    expected = [l.rstrip() for l in text.split("\n")]
    while expected and expected[-1] == "":
        expected.pop()
    payload = "\r\n".join(expected) + "\r\n"   # AddFromString 需要 CRLF
    log(f"源码 {len(expected)} 行")

    if inplace:
        work = target
        backup = None
    else:
        work = os.path.join(TMP, "inject_" + os.path.basename(target))
        backup = target + ".before-inject"
        shutil.copy2(target, backup)
        shutil.copy2(target, work)
        log("副本:", work)

    t0 = time.time()
    before, got, real, msgbox = write_and_readback(work, expected, payload)
    log(f"写入 {before} -> {len(got)} 行, 实质差异 {len(real)}, MsgBox {len(msgbox)}, {time.time() - t0:.1f}s")

    if real:
        log("!! 实质差异:", real[:10])
        log("   备份保留在:", backup)
        sys.exit(1)
    if msgbox:
        log("!! MsgBox 未清除:", msgbox[:3])
        log("   备份保留在:", backup)
        sys.exit(1)

    if not inplace:
        h_copy = sha(work)
        shutil.copy2(work, target)
        same = sha(target) == h_copy
        log(f"回填 {os.path.getsize(target)}B, sha256 一致={same}")
        if not same:
            log("!! 回填后哈希不一致")
            sys.exit(1)
        os.remove(backup)
        os.remove(work)

    log("OK 完成")


if __name__ == "__main__":
    main()
