# -*- coding: utf-8 -*-
"""P1: 时序动量 TSMOM（Moskowitz-Ooi-Pedersen 2012, JFE）与 DM 动态版。

文献构造（原文核实）：
  MOP §2.4/§4.1:
    信号 = sign(过去 12 个月累计收益)；仓位 = 40% / σ_{t-1}；
    σ 用指数加权日平方收益（质心 60 交易日，等价简单 GARCH），且**用 t-1 的估计配 t 的收益**。
  Daniel-Moskowitz 2016（Table 3 + §5.4）:
    熊市指标 I_B = 1 若过去两年累计收益为负；恐慌态动量预期收益 ≈ 0（α_B ≈ -α_0）；
    最优动态权重使条件波动 ∝ 条件夏普，即 w ∝ E_t[r]/σ_t²。

本实现的口径适配（均在参数配置页注明）：
  - 年化用 252（MOP 用 261，差异只影响常数倍）；
  - 目标波动取训练期主力年化波动（保持与一期"不加杠杆"口径一致，仓位上限 1）；
  - 信号与仓位均**月度冻结**（月末快照、次月持有）——MOP 即月度换仓，换手极低；
  - 动态版 w ∝ m_state/σ²（m_state 为熊市乘数），归一化常数在训练期校准，
    使训练期平均 |仓位| 与静态版一致（可比性），仅含 DM 的两个杠杆：
    ① 熊市预期归零；② 波动按平方反比（而非一次反比）定标。

无未来数据：σ_t 只用 ≤t-1 的收益；信号月末收盘算出、次月才持有；
熊市指标与校准常数只用训练期。
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def ewma_vol(
    returns: pd.Series, com: int = 60, annualization: int = 252
) -> pd.Series:
    """MOP 式(1)的指数加权年化波动，质心 com 个交易日。

    σ²_t = com 加权过去日平方收益均值 × 年化因子；返回序列已 shift(1)——
    t 日的值只含 ≤t-1 的收益（MOP 明确要求"用 t-1 的波动估计配 t 的收益"）。
    注：MOP 对均值同样指数加权，日频下 (均值/标准差)² ≈ 0.03%，忽略（注释备案）。
    """
    var = returns.pow(2).ewm(com=com, adjust=False).mean()
    vol = np.sqrt(var * annualization)
    return vol.shift(1)


def monthly_freeze(x: pd.Series) -> pd.Series:
    """月末快照、次月起持有：把日频序列在每月最后交易日取值后向前填充。

    保证月内任何一天持有的都是**上一个**月末已知的值（无前视、月内不换仓）。
    """
    idx = x.index
    eom = pd.Series(idx, index=idx).groupby([idx.year, idx.month]).max()  # 每月最后交易日
    snap = x.reindex(eom.values)  # 月末快照（预热期为 NaN）
    return snap.reindex(idx).ffill()


def tsmom_signal(price: pd.Series, lookback: int, skip: int = 0) -> pd.Series:
    """TSMOM 信号：sign(P(t-skip)/P(t-skip-lookback) - 1)，月度冻结。

    skip=0 为 MOP 口径；skip=21 为 AMP 2013 的 MOM2-12 式跳月口径
    （跳过最近约 1 个月，规避短端反转/微结构污染）。
    """
    mom = price.shift(skip) / price.shift(skip + lookback) - 1.0
    sig = np.sign(mom)
    return monthly_freeze(sig)


def tsmom_position(
    price: pd.Series,
    lookback: int,
    target_vol_annual: float,
    cap: float = 1.0,
    com: int = 60,
    skip: int = 0,
) -> pd.Series:
    """静态 TSMOM 仓位：sign × min(cap, target_vol/σ_EWMA)，月度冻结。"""
    sig = tsmom_signal(price, lookback, skip)
    vol = ewma_vol(price.pct_change(), com)
    scale = (target_vol_annual / vol).clip(upper=cap)
    pos = (sig * scale).clip(lower=-cap, upper=cap)
    return monthly_freeze(pos)


def bear_indicator(price: pd.Series, window: int = 504) -> pd.Series:
    """DM 熊市指标：过去 window 日累计收益 < 0 → 1，否则 0（月度冻结）。"""
    cum = price / price.shift(window) - 1.0
    ib = pd.Series(0.0, index=price.index)
    ib[cum < 0] = 1.0
    ib[cum.isna()] = np.nan
    return monthly_freeze(ib)


def dm_dynamic_position(
    price: pd.Series,
    lookback: int,
    train_end: str,
    cap: float = 1.0,
    com: int = 60,
    bear_window: int = 504,
    bear_mean_mult: float = 0.0,
    static_pos: pd.Series | None = None,
) -> pd.Series:
    """DM 动态 TSMOM 仓位：w = sign × m_state × C/σ²_EWMA，月度冻结。

    m_state = 1 正常态、bear_mean_mult 熊市态（DM 估计恐慌态预期≈0）；
    C 在训练期校准，使训练期平均|仓位|与静态 TSMOM 一致（剔除杠杆倍数干扰，
    让对比只反映"熊市截断 + 平方反比定标"两个 DM 杠杆）。
    """
    sig = tsmom_signal(price, lookback)
    vol = ewma_vol(price.pct_change(), com)
    state_mult = 1.0 - bear_indicator(price, bear_window) * (1.0 - bear_mean_mult)
    raw = sig * state_mult / vol.pow(2)
    if static_pos is None:
        tv = float(vol.quantile(0.5))  # 仅作静态参考的兜底；正式调用都传入 static_pos
        static_pos = sig * np.minimum(1.0, tv / vol)
    tr = slice(None, train_end)
    denom = raw.loc[tr].abs().mean()
    c = static_pos.loc[tr].abs().mean() / denom if denom > 0 else 0.0
    pos = (raw * c).clip(lower=-cap, upper=cap)
    return monthly_freeze(pos)
