# -*- coding: utf-8 -*-
"""数据读取与解析：把 Wind 宽表导出的期货日行情转成规整的 DataFrame。

原始文件结构（工作表「期货日行情」，144 列 = 12 个块 x 12 列/块）：
  行1  开始日期 | 2015-03-20            （查询参数）
  行2  截止日期 | 当前日期
  行3  证券代码 | TL00.CFE | ...        （每块第 2 列是序列代码）
  行4  证券简称（空）
  行5  中文字段名
  行6  英文字段名（Date/trade_hiscode/close/settle/...）
  行7+ 数据，按日期降序

每个块是一个「连续合约序列」：00=当日最活跃合约，01=次活跃，02=第三活跃，
trade_hiscode 列给出当日实际对应的具体月份合约。价格未做换月调整。
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

# 每个数据块固定 12 列，块内英文字段顺序（来自行6）
BLOCK_FIELDS = [
    "date", "trade_hiscode", "close", "settle", "volume", "oi",
    "pre_settle", "open", "high", "low", "amt", "ctd",
]
NUMERIC_FIELDS = ["close", "settle", "volume", "oi", "pre_settle", "open", "high", "low", "amt"]

# 行号约定（0 基，read_excel header=None 后的 iloc 位置）
ROW_CODES = 2      # 行3：证券代码
ROW_HEADER_EN = 5  # 行6：英文字段名
ROW_DATA_START = 6  # 行7：数据起始


def parse_wind_daily(xlsx_path: str | Path, sheet: str = "期货日行情") -> dict[str, pd.DataFrame]:
    """解析宽表，返回 {序列代码: DataFrame}。

    DataFrame 按日期升序，索引为 DatetimeIndex，列见 BLOCK_FIELDS（date 列转索引）。
    只做结构解析与类型统一，不做任何清洗删除：缺失保持 NaN，重复保留并交给质检层报告。
    """
    path = Path(xlsx_path)
    if not path.exists():
        raise FileNotFoundError(f"找不到原始数据文件: {path}")
    raw = pd.read_excel(path, sheet_name=sheet, header=None, engine="openpyxl")
    n_blocks = raw.shape[1] // len(BLOCK_FIELDS)
    if raw.shape[1] % len(BLOCK_FIELDS) != 0:
        raise ValueError(f"列数 {raw.shape[1]} 不是 {len(BLOCK_FIELDS)} 的整数倍，与已知的 Wind 宽表结构不符")

    out: dict[str, pd.DataFrame] = {}
    for b in range(n_blocks):
        c0 = b * len(BLOCK_FIELDS)
        code = raw.iat[ROW_CODES, c0 + 1]
        if pd.isna(code) or str(code).strip() == "":
            raise ValueError(f"第 {b} 块的证券代码为空，无法识别序列")
        code = str(code).strip()

        sub = raw.iloc[ROW_DATA_START:, c0:c0 + len(BLOCK_FIELDS)].copy()
        sub.columns = BLOCK_FIELDS
        sub = sub.dropna(how="all")

        # 日期统一、升序
        sub["date"] = pd.to_datetime(sub["date"], errors="coerce")
        # 合约代码去空格，保持字符串；空值保留 NaN
        sub["trade_hiscode"] = sub["trade_hiscode"].apply(
            lambda v: str(v).strip() if pd.notna(v) and str(v).strip() != "" else None
        )
        for f in NUMERIC_FIELDS:
            sub[f] = pd.to_numeric(sub[f], errors="coerce")

        sub = sub.set_index("date").sort_index()
        out[code] = sub
    return out


def active_span(df: pd.DataFrame) -> pd.Series:
    """返回序列首个/末个非空收盘价的日期及有效天数（品种上市前后会有整段 NaN）。"""
    valid = df["close"].dropna()
    return pd.Series(
        {
            "首日": valid.index.min(),
            "末 日": valid.index.max(),
            "有效交易日数": int(valid.shape[0]),
        }
    )
