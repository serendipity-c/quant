# -*- coding: utf-8 -*-
"""dump 原始单元格网格，不做表头推断——用于看宽表真实布局。"""
import sys
from pathlib import Path

from openpyxl import load_workbook


def dump_rows(ws, r0: int, r1: int) -> None:
    for i, row in enumerate(ws.iter_rows(min_row=r0, max_row=r1, values_only=True), start=r0):
        vals = ["" if v is None else str(v) for v in row]
        print(f"行{i:>3}: " + " | ".join(vals))


def main(xlsx: str) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    wb = load_workbook(xlsx, read_only=True, data_only=True)
    for name in wb.sheetnames:
        ws = wb[name]
        print(f"\n{'#'*70}\n工作表 [{name}]  尺寸: {ws.max_row} 行 x {ws.max_column} 列")
        if name == "期货日行情":
            print("--- 前 8 行原始网格 ---")
            dump_rows(ws, 1, 8)
            print("--- 中间 3 行（第1400-1402行）---")
            dump_rows(ws, 1400, 1402)
            print("--- 末尾 3 行 ---")
            dump_rows(ws, ws.max_row - 2, ws.max_row)
        else:
            print("--- 前 12 行原始网格 ---")
            dump_rows(ws, 1, 12)
            print("--- 末尾 3 行 ---")
            dump_rows(ws, ws.max_row - 2, ws.max_row)


if __name__ == "__main__":
    main(sys.argv[1])
