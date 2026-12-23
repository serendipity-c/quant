# -*- coding: utf-8 -*-
"""第一阶段·数据结构普查：只读原始 Excel，输出工作表/字段/类型/缺失/分布概况。

用法（隔离模式，路径作为参数传入，不依赖当前目录）:
    python -I scripts/inspect_data.py <xlsx绝对路径>
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

pd.set_option("display.max_columns", 60)
pd.set_option("display.width", 240)


def dump_sheet(xl: pd.ExcelFile, name: str) -> pd.DataFrame:
    """打印单个工作表的结构概况，返回解析后的 DataFrame。"""
    df = xl.parse(name)
    print(f"\n{'='*70}\n工作表 [{name}]  shape = {df.shape[0]} 行 x {df.shape[1]} 列")
    print(f"列名: {list(df.columns)}")
    print("\n各列类型:")
    print(df.dtypes.to_string())
    print("\n前5行:")
    print(df.head().to_string())
    print("\n后5行:")
    print(df.tail().to_string())
    print("\n缺失值统计（仅缺失>0 的列）:")
    miss = df.isna().sum()
    print(miss[miss > 0].to_string() if (miss > 0).any() else "  无缺失")
    print("\n数值列描述统计:")
    print(df.describe(include=[np.number]).T.to_string())
    # 对疑似合约代码/文本的列打印唯一值（封顶50个）
    for col in df.columns:
        if df[col].dtype == object:
            uniq = df[col].dropna().astype(str).unique()
            if len(uniq) <= 50:
                print(f"\n文本列 [{col}] 唯一值({len(uniq)}): {sorted(uniq)}")
    return df


def find_date_candidates(df: pd.DataFrame) -> None:
    """识别日期列：datetime 类型或可解析为日期的文本列。"""
    for col in df.columns:
        s = df[col].dropna()
        if s.empty:
            continue
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            print(f"  日期列[{col}]: datetime 类型, 范围 {df[col].min()} ~ {df[col].max()}")
        elif s.dtype == object:
            parsed = pd.to_datetime(s.head(300).astype(str), errors="coerce")
            if parsed.notna().mean() > 0.9:
                full = pd.to_datetime(s.astype(str), errors="coerce")
                print(f"  疑似日期列[{col}]: 文本可解析, 范围 {full.min()} ~ {full.max()}, 解析失败 {full.isna().sum()} 条")


def main(xlsx_path: str) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = Path(xlsx_path)
    if not p.exists():
        raise FileNotFoundError(f"找不到文件: {p}")
    print(f"文件: {p}")
    print(f"大小: {p.stat().st_size / 1e6:.2f} MB")
    xl = pd.ExcelFile(p, engine="openpyxl")
    print(f"工作表数量: {len(xl.sheet_names)}  名称: {xl.sheet_names}")
    for name in xl.sheet_names:
        df = dump_sheet(xl, name)
        print("\n日期列识别:")
        find_date_candidates(df)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("用法: python -I inspect_data.py <xlsx绝对路径>")
    main(sys.argv[1])
