# -*- coding: utf-8 -*-
"""因子计算测试：公式正确性 + 无未来数据。"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.factors import build_all_factors, daily_returns, forward_returns, momentum, reversal, volatility


def test_momentum_formula() -> None:
    """动量定义 MOM_k(t) = P(t)/P(t-k) - 1，用手工序列验证。"""
    p = pd.Series([100.0, 101.0, 103.0, 102.0, 105.0, 110.0])
    m2 = momentum(p, 2)
    assert abs(m2.iloc[2] - (103.0 / 100.0 - 1)) < 1e-12
    assert np.isnan(m2.iloc[0]) and np.isnan(m2.iloc[1])


def test_reversal_is_negative_momentum() -> None:
    """同周期反转因子必须严格等于动量的相反数。"""
    p = pd.Series(100 + np.random.RandomState(0).standard_normal(60).cumsum())
    assert (reversal(p, 5) + momentum(p, 5)).abs().max() < 1e-12


def test_volatility_formula() -> None:
    """波动率 = 日收益滚动标准差（ddof=1）。"""
    p = pd.Series([100.0, 101.0, 103.0, 102.0, 105.0, 110.0, 108.0])
    r = daily_returns(p)
    v3 = volatility(p, 3)
    assert abs(v3.iloc[3] - r.iloc[1:4].std()) < 1e-12


def test_no_lookahead() -> None:
    """未来数据不得影响历史因子值：篡改 t 之后的价格，≤t 的因子值必须不变。"""
    idx = pd.bdate_range("2020-01-01", periods=60)
    rng = np.random.RandomState(42)
    p = pd.Series(100 + rng.standard_normal(60).cumsum(), index=idx)
    fac1 = build_all_factors(p)
    t = idx[40]
    p2 = p.copy()
    p2.iloc[45:] += 50.0  # 篡改 t 之后的行情
    fac2 = build_all_factors(p2)
    for col in fac1.columns:
        a, b = fac1[col].loc[:t], fac2[col].loc[:t]
        mask = a.notna()
        assert (a[mask] - b[mask]).abs().max() < 1e-12, f"{col} 在 {t} 及之前发生了变化→存在未来数据"


def test_forward_return_alignment() -> None:
    """fwd_1(t) 必须等于 P(t+1)/P(t)-1，且最后一行为 NaN。"""
    p = pd.Series([100.0, 102.0, 101.0, 105.0])
    f = forward_returns(p, [1])
    assert abs(f["fwd_1"].iloc[0] - 0.02) < 1e-12
    assert np.isnan(f["fwd_1"].iloc[-1])
