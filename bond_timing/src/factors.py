# -*- coding: utf-8 -*-
"""因子构建：动量、反转、波动率。

全部基于比例后复权价格（adj_close）——它等价于「始终持有当期主力合约」的可得收益口径，
因此因子值就是真实可交易的收益动量/反转/波动，不掺换月跳价。

无未来数据原则：所有因子在 t 日的值只允许使用 ≤t 的行情。
- 动量   MOM_k(t) = P(t)/P(t-k) - 1
- 反转   REV_k(t) = -[P(t)/P(t-k) - 1]（同周期下恰为动量相反数，非独立信息源）
- 波动率 VOL_k(t) = rolling_std(r, k)，r 为复权日收益
"""
from __future__ import annotations

import pandas as pd


def daily_returns(price: pd.Series) -> pd.Series:
    """复权日收益：r(t) = P(t)/P(t-1) - 1。"""
    return price.pct_change()


def momentum(price: pd.Series, k: int) -> pd.Series:
    """动量因子 MOM_k(t) = P(t)/P(t-k) - 1，过去 k 日涨幅。"""
    if k <= 0:
        raise ValueError(f"动量周期必须为正整数，收到 {k}")
    return price / price.shift(k) - 1


def reversal(price: pd.Series, k: int) -> pd.Series:
    """反转因子 REV_k(t) = -[P(t)/P(t-k) - 1]。注意 REV_k = -MOM_k。"""
    return -momentum(price, k)


def volatility(price: pd.Series, k: int) -> pd.Series:
    """波动率因子 VOL_k(t) = 过去 k 日复权日收益的样本标准差。"""
    if k <= 1:
        raise ValueError(f"波动率窗口必须 ≥2，收到 {k}")
    return daily_returns(price).rolling(k).std()


def build_all_factors(price: pd.Series) -> pd.DataFrame:
    """按 config 周期构建全部因子，返回按列拼接的 DataFrame（索引=日期）。

    列命名：MOM_5 / REV_3 / VOL_20 等。
    """
    from config import MOMENTUM_WINDOWS, REVERSAL_WINDOWS, VOL_WINDOWS

    out: dict[str, pd.Series] = {}
    for k in MOMENTUM_WINDOWS:
        out[f"MOM_{k}"] = momentum(price, k)
    for k in REVERSAL_WINDOWS:
        out[f"REV_{k}"] = reversal(price, k)
    for k in VOL_WINDOWS:
        out[f"VOL_{k}"] = volatility(price, k)
    return pd.DataFrame(out)


def forward_returns(price: pd.Series, horizons: list[int]) -> pd.DataFrame:
    """未来收益：fwd_h(t) = P(t+h)/P(t) - 1。

    注意 shift(-h) 只用于构造检验目标，严禁参与因子计算或策略信号；
    因子明细表导出时会保留 NaN 尾部并在参数配置页注明。
    """
    out = {f"fwd_{h}": price.shift(-h) / price - 1 for h in horizons}
    return pd.DataFrame(out)
