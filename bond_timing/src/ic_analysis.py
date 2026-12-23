# -*- coding: utf-8 -*-
"""单因子预测能力检验：IC / Rank IC / 稳定性 / 分组测试。

口径说明（重要）：
  单资产择时没有横截面，这里的 IC 是**时间序列 IC**——全样本内
  corr(因子(t), 未来h日收益(t))。这与股票多因子的「每日横截面 IC 均值」不同：
  - h=1 时样本无重叠，t 统计量可直接用普通标准误；
  - h>1 时相邻样本共享收益（自相关），普通 t 值会高估显著性，
    因此用 Newey-West（HAC，滞后阶数=h）修正标准误。
  「IC 正值占比」= 因子与未来收益同号的样本占比（事后统计口径）。
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats


def newey_west_t(y: pd.Series, x: pd.Series, lags: int) -> float:
    """一元回归 y = a + b*x 的 HAC（Newey-West）t 统计量，用于重叠样本推断。"""
    ok = x.notna() & y.notna()
    xv, yv = x[ok].values.astype(float), y[ok].values.astype(float)
    n = len(xv)
    if n < 20:
        return np.nan
    X = np.column_stack([np.ones(n), xv])
    XtX_inv = np.linalg.inv(X.T @ X)
    beta = XtX_inv @ X.T @ yv
    resid = yv - X @ beta
    # HAC 协方差（Bartlett 核）
    S = np.zeros((2, 2))
    for l in range(lags + 1):
        w = 1.0 - l / (lags + 1)
        G = np.zeros((2, 2))
        for i in range(l, n):
            G += np.outer(X[i] * resid[i], X[i - l] * resid[i - l])
        S += w * G
    cov = XtX_inv @ S @ XtX_inv
    se = np.sqrt(max(cov[1, 1], 0.0))
    return float(beta[1] / se) if se > 0 else np.nan


def ic_one_factor(
    factor: pd.Series, fwd: pd.Series, horizon: int
) -> dict[str, float]:
    """单个 (因子, 预测期限) 的 IC 指标。"""
    ok = factor.notna() & fwd.notna()
    f, r = factor[ok], fwd[ok]
    n = len(f)
    if n < 30:
        return {"样本数": n}
    pearson = stats.pearsonr(f, r)
    spearman = stats.spearmanr(f, r)
    same_sign = (np.sign(f) == np.sign(r)).mean()
    t_hac = newey_west_t(r, f, lags=horizon)
    return {
        "样本数": int(n),
        "IC": float(pearson[0]),
        "IC_p值": float(pearson[1]),
        "RankIC": float(spearman[0]),
        "RankIC_p值": float(spearman[1]),
        "IC_t值(NW)": t_hac,
        "同号占比": float(same_sign),
    }


def ic_table(factors: pd.DataFrame, fwd: pd.DataFrame) -> pd.DataFrame:
    """全部因子 x 全部预测期限的 IC 汇总表。"""
    rows = []
    for fcol in factors.columns:
        for hcol in fwd.columns:
            h = int(hcol.split("_")[1])
            m = ic_one_factor(factors[fcol], fwd[hcol], h)
            rows.append({"因子": fcol, "预测期限(日)": h, **m})
    return pd.DataFrame(rows)


def ic_by_year(factor: pd.Series, fwd: pd.Series) -> pd.Series:
    """分年 IC（Pearson），用于稳定性分析。"""
    ok = factor.notna() & fwd.notna()
    df = pd.DataFrame({"f": factor[ok], "r": fwd[ok]})
    return df.groupby(df.index.year).apply(lambda g: g["f"].corr(g["r"]) if len(g) >= 20 else np.nan)


def group_test(factor: pd.Series, fwd: pd.Series, name: str) -> pd.DataFrame:
    """按全样本三分位分组（事后统计口径，非可交易规则）。

    返回各组未来收益均值、标准差、同号占比，以及 高-低 组间差异。
    """
    ok = factor.notna() & fwd.notna()
    f, r = factor[ok], fwd[ok]
    q1, q2 = f.quantile([1 / 3, 2 / 3])
    grp = pd.cut(f, bins=[-np.inf, q1, q2, np.inf], labels=["低", "中", "高"])
    rows = []
    for g in ["低", "中", "高"]:
        m = grp == g
        rows.append(
            {
                "因子": name,
                "分组": g,
                "样本数": int(m.sum()),
                "未来收益均值(bp)": float(r[m].mean() * 1e4),
                "未来收益标准差(bp)": float(r[m].std() * 1e4),
                "同号占比": float((np.sign(f[m]) == np.sign(r[m])).mean()),
            }
        )
    hi, lo = r[grp == "高"].mean(), r[grp == "低"].mean()
    rows.append(
        {
            "因子": name,
            "分组": "高-低差异",
            "样本数": int((grp == "高").sum() + (grp == "低").sum()),
            "未来收益均值(bp)": float((hi - lo) * 1e4),
            "未来收益标准差(bp)": np.nan,
            "同号占比": np.nan,
        }
    )
    return pd.DataFrame(rows)


def vol_state_analysis(
    vol: pd.Series,
    fwd_1d: pd.Series,
    strategy_ret: pd.Series,
    nav_col: str = "ret_net",
) -> pd.DataFrame:
    """波动率状态分组：高/中/低波动状态下的未来收益、波动、回撤与方向性策略表现。"""
    ok = vol.notna() & fwd_1d.notna()
    v = vol[ok]
    q1, q2 = v.quantile([1 / 3, 2 / 3])
    state = pd.cut(v, bins=[-np.inf, q1, q2, np.inf], labels=["低波动", "中波动", "高波动"])
    rows = []
    for s in ["低波动", "中波动", "高波动"]:
        m = (state == s).reindex(fwd_1d.index, fill_value=False).astype(bool)
        m &= fwd_1d.notna()
        ret_state = strategy_ret.reindex(fwd_1d.index)[m]
        nav = (1 + ret_state).cumprod()
        dd = (nav / nav.cummax() - 1).min() if len(nav) else np.nan
        rows.append(
            {
                "波动状态": s,
                "样本天数": int(m.sum()),
                "未来1日收益均值(bp)": float(fwd_1d[m].mean() * 1e4),
                "未来1日收益标准差(bp)": float(fwd_1d[m].std() * 1e4),
                "策略日收益均值(bp)": float(ret_state.mean() * 1e4) if len(ret_state) else np.nan,
                "策略分段最大回撤": float(dd) if pd.notna(dd) else np.nan,
            }
        )
    return pd.DataFrame(rows)
