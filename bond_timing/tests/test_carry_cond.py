# -*- coding: utf-8 -*-
"""carry 与条件反转模块测试：到期解析、近/次近月选取与递补、roll 公式、
门控阈值只用训练期、波动加权上限。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd

from src.carry import build_carry_factor, carry_signal, contract_expiry
from src.liquidity_rev import gated_rev_signal, vol_weighted_rev_signal


def test_contract_expiry():
    assert contract_expiry("T1509.CFE") == pd.Timestamp(2015, 9, 15)
    assert contract_expiry("T2612.CFE") == pd.Timestamp(2026, 12, 15)
    assert contract_expiry("TF2403.CFE") == pd.Timestamp(2024, 3, 15)
    try:
        contract_expiry("bad_code")
        assert False, "应抛 ValueError"
    except ValueError:
        pass


def _mk_union(rows: list[tuple]) -> pd.DataFrame:
    """构造 (date, code) 长表：rows = [(date, code, close, oi)]。"""
    df = pd.DataFrame(rows, columns=["date", "code", "close", "oi"])
    return df.set_index(["date", "code"]).sort_index()


def test_carry_near_next_selection_and_roll():
    """近月/次近月按到期排序选取；死合约(无价/无仓)被跳过后递补；roll 公式正确。"""
    d = pd.Timestamp(2024, 3, 20)
    # T2406 有价无仓(死价) → 应跳过，用 T2409 递补
    u = _mk_union([
        (d, "T2403.CFE", 102.0, 500),   # 近月：价 102，持仓 500
        (d, "T2406.CFE", 103.0, 0),     # 死价：oi=0 → 跳过
        (d, "T2409.CFE", 100.0, 20000), # 递补次近月
    ])
    c = build_carry_factor(u, min_oi=100)
    assert len(c) == 1
    row = c.iloc[0]
    assert row["near_code"] == "T2403.CFE" and row["next_code"] == "T2409.CFE"
    # spread = 100/102-1 <0（远月贴水）；roll = 102/100-1 >0（正持有收益）
    assert row["spread_pct"] < 0
    days = (pd.Timestamp(2024, 9, 15) - pd.Timestamp(2024, 3, 15)).days
    expect_roll = (102.0 / 100.0 - 1) * 365.0 / days
    assert abs(row["roll_yield_ann"] - expect_roll) < 1e-12
    assert abs(row["days_apart"] - days) < 1e-9


def test_carry_skips_days_without_two_live_contracts():
    """只有一个活合约的日子不出因子值（宁缺毋假）。"""
    d1 = pd.Timestamp(2024, 3, 20)
    d2 = pd.Timestamp(2024, 3, 21)
    u = _mk_union([
        (d1, "T2403.CFE", 102.0, 500),
        (d1, "T2406.CFE", 100.0, 20000),
        (d2, "T2403.CFE", np.nan, 500),  # 近月无价
        (d2, "T2406.CFE", 100.5, 20000),
    ])
    c = build_carry_factor(u, min_oi=100)
    assert list(c.index) == [d1]


def test_carry_signal_sign():
    """roll_yield>0(远月贴水,正持有收益)→做多；<0(远月升水)→做空；=0→空仓。"""
    s = carry_signal(pd.Series([-0.02, 0.01, 0.0]))
    assert s.iloc[0] == -1.0
    assert s.iloc[1] == 1.0
    assert pd.isna(s.iloc[2])


def test_gated_signal_uses_train_quantile_only():
    """门控阈值只由训练期波动决定：扰动样本外波动不改变训练期内的门控结果。"""
    idx = pd.bdate_range("2018-01-01", periods=600)
    vp = pd.Series(np.linspace(0.02, 0.08, 600), index=idx)
    rev = pd.Series(np.where(np.arange(600) % 2 == 0, 1.0, -1.0), index=idx)
    train_end = "2019-12-31"
    g1 = gated_rev_signal(rev, vp, train_end, 0.7)
    vp2 = vp.copy()
    vp2.loc["2020-01-01":] = 10.0  # 样本外波动剧烈变化
    g2 = gated_rev_signal(rev, vp2, train_end, 0.7)
    tr = slice(None, train_end)
    assert np.allclose(g1.loc[tr].fillna(-99), g2.loc[tr].fillna(-99)), "训练期门控不应受样本外影响"
    # 高波动样本外日应被打开（gate=1）
    assert (g2.loc["2020-01-02":] != 0).all()


def test_vol_weighted_cap():
    """波动加权：权重 = min(cap, vol/训练期均值)；低于均值的波动按比例缩仓。"""
    idx = pd.bdate_range("2018-01-01", periods=400)
    vp = pd.Series(0.03, index=idx)          # 训练期基准波动
    vp.loc["2018-11-01":] = 0.30             # 高波动段（10×均值 → 被 cap）
    vp.loc["2019-04-01":] = 0.015            # 低波动段（0.5×均值 → 权重 0.5）
    rev = pd.Series(1.0, index=idx)
    train_end = "2018-10-31"
    w = vol_weighted_rev_signal(rev, vp, train_end, cap=1.0)
    tr_part = w.loc[:train_end]
    assert np.allclose(tr_part, 1.0), "训练期波动=均值 → 权重 1"
    hi = w.loc["2018-12-01":"2019-03-31"]
    assert np.allclose(hi, 1.0), "高波动被 cap 截断在 1.0"
    lo = w.loc["2019-04-01":]
    assert np.allclose(lo, 0.5), "低波动段权重应为 0.5"
    assert w.abs().max() <= 1.0 + 1e-12
