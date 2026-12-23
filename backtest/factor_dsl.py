# -*- coding: utf-8 -*-
"""
因子公式 DSL —— 把 QuantaAlpha 公式表里的函数翻译成 pandas 实现。

函数分两类（对应 QuantaAlpha「函数对照表」）：
  截面函数（同一天所有股票之间比较）：RANK / ZSCORE / MEAN / MEDIAN
  时序函数（单只股票时间轴滚动）：TS_MEAN / TS_STD / TS_SUM / TS_PCTCHANGE / ...

约定：
  - 所有函数接收 panel（含 'stock' 和 'trade_date' 列）和列名，返回 Series。
  - 时序函数必须先按 stock 分组（不能跨股票滚动），否则会把不同股票的数据串起来。
  - RANK 返回 0~1 的百分位（1 = 最大），与 QuantaAlpha「值在 0~1，1 最优」一致。
"""
import numpy as np
import pandas as pd


# ---------------- 截面函数 ----------------
def rank_cs(df, col):
    """RANK(x)：同一天内横截面百分位排名，0~1，1=最大。"""
    return df.groupby("trade_date")[col].rank(pct=True)


def zscore_cs(df, col):
    """ZSCORE(x)：(x - 截面均值) / 截面标准差。"""
    return df.groupby("trade_date")[col].transform(lambda s: (s - s.mean()) / s.std(ddof=0))


def mean_cs(df, col):
    """MEAN(x)：截面均值。"""
    return df.groupby("trade_date")[col].transform("mean")


def median_cs(df, col):
    """MEDIAN(x)：截面中位数。"""
    return df.groupby("trade_date")[col].transform("median")


# ---------------- 时序函数 ----------------
def ts_mean(df, col, n):
    return df.groupby("stock")[col].transform(lambda s: s.rolling(n, min_periods=n).mean())


def ts_std(df, col, n, ddof=0):
    return df.groupby("stock")[col].transform(lambda s: s.rolling(n, min_periods=n).std(ddof=ddof))


def ts_median(df, col, n):
    return df.groupby("stock")[col].transform(lambda s: s.rolling(n, min_periods=n).median())


def ts_max(df, col, n):
    return df.groupby("stock")[col].transform(lambda s: s.rolling(n, min_periods=n).max())


def ts_min(df, col, n):
    return df.groupby("stock")[col].transform(lambda s: s.rolling(n, min_periods=n).min())


def ts_rank(df, col, n):
    """TS_RANK(x, N)：过去 N 天内当前值排第几（0~1 百分位）。"""
    return df.groupby("stock")[col].transform(
        lambda s: s.rolling(n, min_periods=n).apply(lambda w: (w <= w[-1]).mean(), raw=True)
    )


def ts_sum(df, col, n):
    return df.groupby("stock")[col].transform(lambda s: s.rolling(n, min_periods=n).sum())


def ts_pctchange(df, col, n):
    return df.groupby("stock")[col].transform(lambda s: s.pct_change(periods=n, fill_method=None))


def ts_zscore(df, col, n):
    """TS_ZSCORE(x, N)：(当前值 - N日均值) / N日标准差。"""
    def f(s):
        m = s.rolling(n, min_periods=n).mean()
        sd = s.rolling(n, min_periods=n).std(ddof=0)
        return (s - m) / sd
    return df.groupby("stock")[col].transform(f)


def delay(df, col, n):
    """DELAY(x, N)：取 N 天前的值。"""
    return df.groupby("stock")[col].shift(n)


def delta(df, col, n):
    """DELTA(x, N)：当前值 - N 天前的值。"""
    return df[col] - df.groupby("stock")[col].shift(n)
