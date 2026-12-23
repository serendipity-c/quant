# -*- coding: utf-8 -*-
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
import openpyxl

for path, tag in [
    (r"D:\quant_learning\output\word\巨鹿周工作总结及计划表 5(3).xlsx", "NEW-5(3)"),
    (r"D:\quant_learning\backtest\巨鹿周工作总结及计划表3.xlsx", "LAST-表3"),
]:
    print(f"\n{'='*20} {tag}: {path} {'='*20}")
    wb = openpyxl.load_workbook(path, data_only=False)
    print("sheets:", wb.sheetnames)
    for ws in wb.worksheets:
        print(f"\n----- sheet {ws.title!r} dims={ws.dimensions} -----")
        for row in ws.iter_rows():
            for c in row:
                if c.value is not None and str(c.value).strip() != "":
                    v = str(c.value).replace("\n", " ⏎ ")
                    print(f"  {c.coordinate}: {v[:160]}")
