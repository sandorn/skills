"""公式缓存体检：解 OOXML 数「公式格」与「带缓存值 <v> 的公式格」，不依赖任何表格库。

用法:  python cache_stat.py <a.xlsx> [<b.xlsx> ...]
典型三份对照: 原始母本 / ClosedXML 存盘后 / 本机引擎补算存盘后
判读:  公式格总数不变但含缓存值跳 0  => 就是这个 bug（公式文本全在、缓存全没）
      补算后应回到 100%，且 definedName / 图表部件 / 合并单元格 与原件一致
"""
import re
import sys
import zipfile

CELL = re.compile(r"<c\b[^>]*?(?:/>|>.*?</c>)", re.S)


def audit(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        sheets = [n for n in names if re.match(r"^xl/worksheets/sheet\d+\.xml$", n)]
        total = cached = shared = merged = 0
        for n in sheets:
            xml = z.read(n).decode("utf-8", "ignore")
            merged += len(re.findall(r"<mergeCell\b", xml))
            for cell in CELL.findall(xml):
                if "<f" not in cell:
                    continue
                total += 1
                if "<v" in cell:
                    cached += 1
                if 't="shared"' in cell:
                    shared += 1
        wb = z.read("xl/workbook.xml").decode("utf-8", "ignore") if "xl/workbook.xml" in names else ""
        defined = len(re.findall(r"<definedName\b", wb))
    charts = len([n for n in names if re.match(r"^xl/charts/chart\d+\.xml$", n)])
    pct = (100.0 * cached / total) if total else 100.0
    print(path)
    print(f"  sheets={len(sheets)}  公式格={total}  含缓存值={cached}  缓存保留率={pct:.1f}%")
    print(f"  共享公式={shared}  definedName={defined}  图表部件={charts}  合并单元格={merged}  "
          f"calcChain={'有' if 'xl/calcChain.xml' in names else '无'}")
    if total and pct < 99.5:
        print("  ！缓存大面积丢失：读公式格会成片拿空值，需用本机表格引擎重算并保存")
    return pct, total


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__.strip())
        sys.exit(2)
    for p in sys.argv[1:]:
        try:
            audit(p)
        except Exception as e:                                    # noqa: BLE001
            print(f"{p}  读取失败: {type(e).__name__}: {e}")
            sys.exit(1)
