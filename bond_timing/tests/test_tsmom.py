# -*- coding: utf-8 -*-
"""TSMOM 模块测试：EWMA 无前视、月度冻结无前视、仓位上限、熊市指标、DM 校准。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd

from src.tsmom import bear_indicator, dm_dynamic_position, ewma_vol, monthly_freeze, tsmom_position, tsmom_signal


def _idx(n: int = 800) -> pd.DatetimeIndex:
    # 连续工作日索引（无跳月问题，只验证逻辑）
    return pd.bdate_range("2015-01-01", periods=n)


def test_ewma_vol_no_lookahead():
    """扰动第 k 日收益，只允许影响 ≥k+1 日的波动估计（σ_t 只用 ≤t-1 收益）。"""
    idx = _idx()
    rng = np.random.RandomState(7)
    r = pd.Series(rng.normal(0, 0.01, len(idx)), index=idx)
    v1 = ewma_vol(r, com=60)
    k = 300
    r2 = r.copy()
    r2.iloc[k] = 0.5  # 扰动第 k 日
    v2 = ewma_vol(r2, com=60)
    assert np.allclose(v1.iloc[1 : k + 1], v2.iloc[1 : k + 1]), "ewma_vol 出现前视"
    assert not np.isclose(v1.iloc[k + 1], v2.iloc[k + 1]), "扰动日次日的波动应改变"


def test_ewma_vol_matches_center_of_mass():
    """质心=60 → δ=60/61；手工加权平方收益核对（含 pandas adjust=False 的 x0 初始化项）。"""
    idx = _idx(200)
    r = pd.Series(np.linspace(-0.02, 0.02, 200), index=idx)
    v = ewma_vol(r, com=60)
    rr = r.pow(2).values
    delta = 60.0 / 61.0
    alpha = 1.0 - delta
    # pandas ewm(adjust=False): y_t = Σ_{i=0}^{t-1} αδ^i x_{t-i} + δ^t x_0（权重和恰为 1）
    w_hist = np.array([alpha * delta ** i for i in range(150)])
    expect = np.sqrt((np.dot(w_hist, rr[149::-1]) + delta ** 150 * rr[0]) * 252)
    assert abs(v.iloc[150] - expect) < 1e-12


def test_monthly_freeze_uses_month_end_snapshot():
    """每天的值 = 最近一个 ≤t 的月末快照；之前无月末 → NaN。

    月末当日持有当日快照不算前视：信号在当日收盘算出，经回测引擎
    holding=signal.shift(1) 于次日生效。
    """
    idx = _idx(120)
    x = pd.Series(np.arange(len(idx), dtype=float), index=idx)  # 每日递增
    f = monthly_freeze(x)
    eoms = set(pd.Series(idx, index=idx).groupby([idx.year, idx.month]).max().values)
    for t in idx:
        prior_eoms = [d for d in eoms if d <= t]
        if not prior_eoms:
            assert pd.isna(f.loc[t]), f"{t} 首个月末前不应有值"
        else:
            last = max(prior_eoms)
            assert f.loc[t] == x.loc[last], f"{t} 应持有最近月末 {last} 的快照"


def test_tsmom_signal_warmup_and_sign():
    """前 lookback 日为 NaN；此后单调上涨 → 信号 +1；月度冻结。"""
    idx = _idx(800)
    price = pd.Series(np.exp(np.linspace(0, 0.5, len(idx))), index=idx)  # 单调涨
    sig = tsmom_signal(price, 252)
    assert sig.first_valid_index() > idx[252]  # 需 252 日历史
    v = sig.dropna()
    assert (v == 1.0).all(), "单调上涨应恒为 +1"
    # 月度冻结：一个月内信号值唯一
    g = v.groupby([v.index.year, v.index.month]).nunique()
    assert (g == 1).all()


def test_tsmom_position_cap_and_scale():
    """仓位绝对值 ≤ cap；波动放大时仓位缩小（反比定标）。"""
    idx = _idx(900)
    rng = np.random.RandomState(3)
    r = np.concatenate([rng.normal(0, 0.002, 450), rng.normal(0, 0.02, 450)])
    price = pd.Series(np.exp(np.cumsum(r)), index=idx)
    pos = tsmom_position(price, 252, target_vol_annual=0.04, cap=1.0, com=60)
    assert pos.abs().max() <= 1.0 + 1e-12
    tail = pos.loc[idx[700]:].abs().mean()  # 高波动段
    head = pos.loc[idx[450]:idx[650]].abs().mean()  # 低波动段
    assert tail < head, "高波动段平均仓位应更小"


def test_bear_indicator():
    """过去 504 日累计收益<0 → 1；单调度列验证。"""
    idx = _idx(1200)
    price = pd.Series(np.exp(np.linspace(0, 0.3, 1200)), index=idx)
    ib = bear_indicator(price, 504)
    assert (ib.dropna() == 0.0).all(), "持续上涨不应触发熊市"
    price2 = pd.Series(np.exp(-np.linspace(0, 0.3, 1200)), index=idx)
    ib2 = bear_indicator(price2, 504)
    assert (ib2.dropna() == 1.0).all(), "持续下跌应触发熊市"


def test_dm_dynamic_zero_in_bear():
    """熊市乘数=0 时，熊市月份动态仓位应为 0。"""
    idx = _idx(1200)
    # 前 600 日涨、之后跌 600 日 → 后段 504 日累计为负 → 熊市
    path = np.concatenate([np.linspace(0, 0.4, 600), np.linspace(0.4, 0.1, 600)])
    price = pd.Series(100 * np.exp(path), index=idx)
    train_end = str(idx[-1].date())
    static = tsmom_position(price, 252, 0.04, 1.0, 60)
    pos = dm_dynamic_position(
        price, 252, train_end, cap=1.0, com=60,
        bear_window=504, bear_mean_mult=0.0, static_pos=static,
    )
    ib = bear_indicator(price, 504)
    bear_days = ib[ib == 1.0].index
    bear_days = bear_days[bear_days >= pos.first_valid_index()]
    assert len(bear_days) > 30, "测试数据应产生足够长的熊市段"
    assert (pos.loc[bear_days].abs() < 1e-12).all(), "熊市态仓位应为 0"
