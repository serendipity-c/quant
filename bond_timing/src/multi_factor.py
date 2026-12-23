# -*- coding: utf-8 -*-
"""多因子组合：标准化 → 相关性去重 → 等权 → 三态信号 →（可选）波动率目标化。

无未来数据原则：
  - z 分数用**滚动窗口**（默认 504 日，min_periods 252）标准化，t 日只用到 ≤t 的统计量；
  - 因子去重与波动率目标只使用**训练期**（≤ TRAIN_END）数据估计；
  - 样本外不做任何参数重估，规则冻结。
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def rolling_zscore(x: pd.Series, window: int = 504, min_periods: int = 252) -> pd.Series:
    """滚动 z 分数：(x - rolling_mean) / rolling_std，只用历史窗口。"""
    mu = x.rolling(window, min_periods=min_periods).mean()
    sd = x.rolling(window, min_periods=min_periods).std()
    return (x - mu) / sd


def train_corr_matrix(factors: pd.DataFrame, train_end: str, threshold: float = 0.9,
                      ic_abs: pd.Series | None = None) -> tuple[list[str], pd.DataFrame]:
    """训练期内做因子相关性去重。

    |相关| > threshold 的因子对中，保留训练期 |IC| 更高者（ic_abs 为训练期各因子
    |时序IC| 序列；缺省时保留先出现者）。返回 (入选因子列表, 训练期相关矩阵)。
    """
    tr = factors.loc[:train_end]
    corr = tr.corr()
    cols = list(factors.columns)
    drop: set[str] = set()
    for i in range(len(cols)):
        a = cols[i]
        if a in drop:
            continue
        for j in range(i + 1, len(cols)):
            b = cols[j]
            if b in drop:
                continue
            if abs(corr.loc[a, b]) > threshold:
                # 相关性过高：丢弃训练期 |IC| 较低的一方（无 IC 时丢弃后者）
                if ic_abs is not None and ic_abs.get(b, 0) > ic_abs.get(a, 0):
                    drop.add(a)
                    break  # a 已被丢弃，继续外层循环
                drop.add(b)
    keep = [c for c in cols if c not in drop]
    return keep, corr


def equal_weight_combo(z_factors: pd.DataFrame) -> pd.Series:
    """等权组合：入选因子 z 分数的均值。"""
    return z_factors.mean(axis=1)


def three_state_signal(combo_z: pd.Series, threshold: float = 0.5) -> pd.Series:
    """组合 z → 三态信号：z>+θ 多，z<-θ 空，否则空仓。"""
    sig = pd.Series(0.0, index=combo_z.index)
    sig[combo_z > threshold] = 1.0
    sig[combo_z < -threshold] = -1.0
    return sig


def vol_targeted_position(signal: pd.Series, realized_vol: pd.Series,
                          target_vol_annual: float, cap: float = 1.0,
                          band: float = 0.1) -> pd.Series:
    """波动率目标化仓位：pos = signal × min(cap, target_vol / rolling_vol)。

    realized_vol 为日频已实现波动（年化），t 日只用 ≤t 数据；
    target_vol_annual 来自训练期，样本外不重估。
    band 为调仓带宽：目标仓位与当前仓位之差 < band 时不调仓，
    避免逐日跟随波动目标造成的高换手被成本吞噬。
    """
    scale = (target_vol_annual / realized_vol).clip(upper=cap)
    raw = (signal * scale).clip(lower=-cap, upper=cap)
    pos = pd.Series(np.nan, index=raw.index)
    cur = 0.0
    for t, v in raw.items():
        if pd.isna(v):
            pos.loc[t] = np.nan
            continue
        if abs(v - cur) >= band:
            cur = float(v)
        pos.loc[t] = cur
    return pos


def apply_trade_band(target: pd.Series, band: float = 0.1) -> pd.Series:
    """通用调仓带宽：目标仓位变化 < band 时维持原仓位。"""
    pos = pd.Series(np.nan, index=target.index)
    cur = 0.0
    for t, v in target.items():
        if pd.isna(v):
            pos.loc[t] = np.nan
            continue
        if abs(v - cur) >= band:
            cur = float(v)
        pos.loc[t] = cur
    return pos


def annualized_vol(daily_ret: pd.Series, annualization: int = 252) -> float:
    """日收益序列的年化波动（样本标准差 × sqrt(252)）。"""
    return float(daily_ret.std() * np.sqrt(annualization))
