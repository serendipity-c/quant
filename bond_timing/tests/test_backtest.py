# -*- coding: utf-8 -*-
"""回测引擎测试：信号滞后、换仓日两段核算、成本、净值。全部用手工例子对账。"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.backtest import performance, run_backtest


def _mk(price, opens, signal) -> pd.DataFrame:
    idx = pd.bdate_range("2020-01-01", periods=len(price))
    return run_backtest(
        pd.Series(signal, index=idx),
        pd.Series(price, index=idx),
        pd.Series(opens, index=idx),
        cost_one_way=0.0,
    )


def test_signal_lag() -> None:
    """t 日信号只能从 t+1 日起生效：holding(t) == signal(t-1)。"""
    signal = [1, 1, -1, -1, 0, 1]
    bt = _mk([100, 100, 100, 100, 100, 100], [100] * 6, signal)
    expected = [np.nan] + signal[:-1]
    for got, exp in zip(bt["holding"], expected):
        assert (pd.isna(got) and pd.isna(exp)) or got == exp


def test_no_same_bar_execution() -> None:
    """t 日信号不得按 t 日价格成交：改 t 日开盘价不影响 t 日之前收益，且建仓日收益从开盘起算。"""
    sig = [0, 1, 1]  # 第2日收盘出多头信号
    bt1 = _mk([100, 100, 110], [100, 100, 100], sig)
    bt2 = _mk([100, 100, 110], [100, 100, 105], sig)  # 第3日开盘价不同
    # 第1、2日不受影响
    assert (bt1["ret_gross"].iloc[:2] == 0).all()
    # 第3日（建仓日）收益 = close/open - 1，用开盘而非昨收
    assert abs(bt2["ret_gross"].iloc[2] - (110 / 105 - 1)) < 1e-12
    assert abs(bt1["ret_gross"].iloc[2] - (110 / 100 - 1)) < 1e-12


def test_trade_day_two_segment_accounting() -> None:
    """换仓日收益 = 旧仓(昨收→今开) + 新仓(今开→今收)，手工对账。"""
    # close: 100, 110, 105, 108; open: 100, 111, 104, 107
    # signal: +1,+1,-1,-1 → holding: NaN,+1,+1,-1
    # day1: 建多 trade=1, ret = 110/111-1
    # day2: 无调仓, ret = 105/110-1
    # day3: 多翻空 trade=2, ret = (107/105-1) - (108/107-1)
    bt = _mk([100, 110, 105, 108], [100, 111, 104, 107], [1, 1, -1, -1])
    assert abs(bt["ret_gross"].iloc[0] - 0.0) < 1e-12
    assert abs(bt["ret_gross"].iloc[1] - (110 / 111 - 1)) < 1e-12
    assert abs(bt["ret_gross"].iloc[2] - (105 / 110 - 1)) < 1e-12
    two_seg = (107 / 105 - 1) - (108 / 107 - 1)
    assert abs(bt["ret_gross"].iloc[3] - two_seg) < 1e-12
    assert list(bt["trade"]) == [0, 1, 0, 2]


def test_cost_accounting() -> None:
    """成本按仓位变化绝对值计入：多翻空 = 2 个单位成本。"""
    idx = pd.bdate_range("2020-01-01", periods=4)
    bt = run_backtest(
        pd.Series([1, 1, -1, -1], index=idx),
        pd.Series([100.0, 100, 100, 100], index=idx),
        pd.Series([100.0, 100, 100, 100], index=idx),
        cost_one_way=0.001,
    )
    assert list(bt["cost"]) == [0.0, 0.001, 0.0, 0.002]
    assert abs(bt["ret_net"].iloc[3] - (0.0 - 0.002)) < 1e-12


def test_nav_is_cumprod() -> None:
    """净值 = (1+日收益)累乘，成本后净值同时扣成本。"""
    bt = _mk([100, 110, 105, 108], [100, 111, 104, 107], [1, 1, -1, -1])
    assert np.allclose(bt["nav_gross"], (1 + bt["ret_gross"]).cumprod())
    assert bt["nav_gross"].iloc[0] == 1.0


def test_flat_has_zero_return() -> None:
    """空仓日收益必须严格为 0。"""
    bt = _mk([100, 110, 90, 120], [100, 100, 100, 100], [0, 0, 0, 0])
    assert (bt["ret_gross"] == 0).all()
    assert (bt["trade"] == 0).all()


def test_position_cap_enforced() -> None:
    """仓位绝对值超过 1 必须报错（防杠杆）。"""
    idx = pd.bdate_range("2020-01-01", periods=3)
    try:
        run_backtest(
            pd.Series([2.0, 2.0, 2.0], index=idx),
            pd.Series([100.0, 100, 100], index=idx),
            pd.Series([100.0, 100, 100], index=idx),
        )
    except ValueError:
        return
    raise AssertionError("仓位超限未报错")


def test_performance_metrics() -> None:
    """绩效指标口径：年化=净值^(252/n)-1，回撤=净值/峰值-1。

    信号滞后一天：首日无持仓收益为 0，故 n 日样本只有 n-1 个有效收益日，
    期末净值 = (1+daily)^(n-1)。
    """
    n = 252
    idx = pd.bdate_range("2020-01-01", periods=n)
    daily = 0.001
    bt = _mk([100 * (1 + daily) ** i for i in range(n)], [100] * n, [1] * n)
    m = performance(bt["nav_gross"], bt["ret_gross"], bt["trade"])
    assert abs(m["年化收益率"] - ((1 + daily) ** (n - 1) - 1)) < 1e-6
    assert abs(m["最大回撤"]) < 1e-9  # 单调上涨无回撤
