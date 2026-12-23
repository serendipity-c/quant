# -*- coding: utf-8 -*-
"""P2: 条件反转（Nagel 2012, RFS "Evaporating Liquidity"）。

论文核心（原文核实）：
  短反转收益 = 流动性提供溢价，强时变；Table 2 把日反转策略收益对**滞后 VIX**
  回归（NW 20 阶），斜率显著为正、日频 adj-R² 0.07-0.09；σ 与条件夏普 θ 都随
  波动状态上升。=> 无条件满仓的反转把溢价摊薄在全样本上，正是我们一期 REV_1
  的做法。

本实现（单品种无 VIX，用自身波动做状态代理）：
  - 波动代理 = EWMA 实现波动（同 MOP σ，质心 60 日，滞后 1 日）；
  - Nagel 回归：日反转策略收益(bp) ~ 滞后波动代理(%)，NW t 值；
  - 条件夏普表：按**训练期**波动三分位分组，输出各状态的年化夏普；
  - 两个可交易规则（阈值/权重全部只用训练期校准）：
      门控版   ：滞后波动 > 训练期 70% 分位才持有反转仓位；
      波动加权版：仓位 = sign(REV) × min(cap, 滞后波动/训练期均值)，
                  对应 Nagel 的 E[r] 随 VIX 线性上升 → 权重随状态线性放大。
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.ic_analysis import newey_west_t
from src.tsmom import ewma_vol


def vol_proxy(price: pd.Series, com: int = 60, lag: int = 1) -> pd.Series:
    """波动状态代理：EWMA 年化波动，再滞后 lag 日（t 日值只用 ≤t-1 收益）。"""
    v = ewma_vol(price.pct_change(), com)
    return v.shift(lag - 1) if lag <= 1 else v.shift(lag)


def nagel_regression(
    strat_ret: pd.Series, vproxy: pd.Series, lags: int = 20
) -> dict[str, float]:
    """复刻 Nagel Table 2 设计：策略日收益(小数) 对 滞后波动代理(小数) 回归。

    返回斜率（每 1 单位年化波动的日收益，bp）、截距、NW t、R²。
    """
    df = pd.concat([strat_ret, vproxy], axis=1, keys=["y", "x"]).dropna()
    if len(df) < 60:
        return {"样本数": float(len(df))}
    beta, alpha = np.polyfit(df["x"], df["y"], 1)
    fitted = alpha + beta * df["x"]
    ss_res = float(((df["y"] - fitted) ** 2).sum())
    ss_tot = float(((df["y"] - df["y"].mean()) ** 2).sum())
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else np.nan
    t = newey_west_t(df["y"], df["x"], lags=lags)
    return {
        "样本数": float(len(df)),
        "斜率bp/单位波动": float(beta * 1e4),
        "截距bp": float(alpha * 1e4),
        "斜率NW_t值": float(t),
        "R2": float(r2),
    }


def conditional_sharpe_table(
    strat_ret: pd.Series, vproxy: pd.Series, train_end: str,
    sample: pd.Series | slice | None = None,
) -> pd.DataFrame:
    """按**训练期**波动代理三分位分组，输出各状态的日均值/波动/年化夏普。

    vproxy 须包含训练期数据（阈值冻结自训练期，无前视）；sample 限定统计的
    样本区间（布尔 mask 或切片，None = 全样本），样本外沿用训练期阈值。
    """
    q1, q2 = vproxy.loc[:train_end].quantile([1 / 3, 2 / 3])
    state = pd.cut(
        vproxy, bins=[-np.inf, q1, q2, np.inf], labels=["低波动", "中波动", "高波动"]
    )
    df = pd.DataFrame({"r": strat_ret, "s": state}).dropna()
    if isinstance(sample, pd.Series):  # 布尔 mask：对齐到 dropna 后的索引
        df = df[sample.reindex(df.index).fillna(False).astype(bool)]
    elif sample is not None:
        df = df.loc[sample]
    rows = []
    for name, g in df.groupby("s", observed=True):
        ann_ret = g["r"].mean() * 252
        ann_vol = g["r"].std() * np.sqrt(252)
        rows.append(
            {
                "波动状态": str(name),
                "样本天数": int(len(g)),
                "日收益均值(bp)": float(g["r"].mean() * 1e4),
                "日收益标准差(bp)": float(g["r"].std() * 1e4),
                "年化收益": float(ann_ret),
                "年化波动": float(ann_vol),
                "年化夏普": float(ann_ret / ann_vol) if ann_vol > 0 else np.nan,
            }
        )
    return pd.DataFrame(rows)


def gated_rev_signal(
    rev_sign: pd.Series, vproxy: pd.Series, train_end: str,
    gate_quantile: float = 0.7,
) -> pd.Series:
    """门控版：滞后波动 > 训练期 gate_quantile 分位时才持有反转仓位。"""
    thr = vproxy.loc[:train_end].quantile(gate_quantile)
    gate = (vproxy > thr).astype(float)
    gate[vproxy.isna()] = np.nan
    return rev_sign * gate


def vol_weighted_rev_signal(
    rev_sign: pd.Series, vproxy: pd.Series, train_end: str,
    cap: float = 1.0,
) -> pd.Series:
    """波动加权版：仓位 = sign(REV) × min(cap, 滞后波动/训练期均值)。"""
    scale = (vproxy / vproxy.loc[:train_end].mean()).clip(upper=cap)
    return rev_sign * scale
