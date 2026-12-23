# -*- coding: utf-8 -*-
"""回测引擎：把「t 收盘信号 → t+1 开盘调仓」的规则算成净值与绩效。

执行与核算口径（无未来函数的逐日对账）：
  holding(t) = signal(t-1)                # t 日开盘按昨日收盘信号调仓到位
  换仓日     （holding(t) != holding(t-1)）: 当日收益 = holding × [close(t)/open(t) - 1]
                                        # 从开盘持有到收盘
  非换仓日:              当日收益 = holding × [close(t)/close(t-1) - 1]
  成本:     |holding(t) - holding(t-1)| × cost_one_way，换仓日按开盘成交计入
  净值:     cumprod(1 + ret_gross) 与 cumprod(1 + ret_gross - cost) 两套

价格一律用复权序列（adj_close / adj_open，同一调整系数，收益口径一致）。
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def run_backtest(
    signal: pd.Series,
    adj_close: pd.Series,
    adj_open: pd.Series,
    cost_one_way: float = 0.0,
) -> pd.DataFrame:
    """执行目标仓位序列的回测，返回逐日核算表（净值、成本、调仓明细）。

    参数
    ----
    signal   : t 日收盘产生的目标仓位，三态策略取 -1/0/+1，
               波动率目标化策略可为 [-1,1] 内的连续值
    adj_close/adj_open : 复权收盘/开盘价
    cost_one_way : 单边成本（仓位每变动 1 单位计一次）
    """
    sig_vals = signal.dropna()
    if len(sig_vals) and (sig_vals.abs().max() > 1.0 + 1e-9):
        raise ValueError(f"仓位绝对值不得超过 1（不做杠杆），实际最大 {sig_vals.abs().max()}")

    idx = adj_close.index
    sig = signal.reindex(idx)
    # t 日持仓由 t-1 日信号决定；首个有效信号次日开盘生效
    holding = sig.shift(1)

    df = pd.DataFrame(
        {
            "signal": sig,
            "holding": holding,
            "adj_close": adj_close,
            "adj_open": adj_open,
        }
    )
    # 建仓前的空档按空仓(0)处理，使首次建仓也被计为一次调仓并计成本
    df["prev_holding"] = df["holding"].shift(1).fillna(0.0)
    df["trade"] = (df["holding"] - df["prev_holding"]).fillna(0.0).abs()

    prev_close = adj_close.shift(1)
    # 非换仓日：持仓全天 close-to-close
    ret = df["holding"] * (df["adj_close"] / prev_close - 1)
    # 换仓日拆两段：旧仓位吃「昨收→今开」，新仓位吃「今开→今收」
    is_trade = (df["trade"] > 0) & df["holding"].notna()
    ret[is_trade] = (
        df.loc[is_trade, "prev_holding"]
        * (df.loc[is_trade, "adj_open"] / prev_close[is_trade] - 1)
        + df.loc[is_trade, "holding"]
        * (df.loc[is_trade, "adj_close"] / df.loc[is_trade, "adj_open"] - 1)
    )
    # 持仓为 0 / 尚未建仓的日子收益为 0
    ret = ret.fillna(0.0)

    cost = df["trade"] * cost_one_way
    df["ret_gross"] = ret
    df["cost"] = cost
    df["ret_net"] = ret - cost
    df["nav_gross"] = (1 + df["ret_gross"]).cumprod()
    df["nav_net"] = (1 + df["ret_net"]).cumprod()
    return df


def performance(
    nav: pd.Series,
    ret: pd.Series,
    trade: pd.Series,
    annualization: int = 252,
    rf_annual: float = 0.0,
) -> dict[str, float]:
    """净值与日收益 → 绩效指标字典。夏普 = (年化收益 - rf) / 年化波动。"""
    ret = ret.dropna()
    n_years = len(ret) / annualization
    ann_ret = nav.iloc[-1] ** (1 / n_years) - 1 if n_years > 0 else np.nan
    ann_vol = ret.std() * np.sqrt(annualization)
    sharpe = (ann_ret - rf_annual) / ann_vol if ann_vol > 0 else np.nan
    dd = nav / nav.cummax() - 1
    win = (ret > 0).mean()
    n_trades = int((trade > 0).sum())
    return {
        "累计净值": float(nav.iloc[-1]),
        "年化收益率": float(ann_ret),
        "年化波动率": float(ann_vol),
        "夏普比率": float(sharpe) if pd.notna(sharpe) else np.nan,
        "最大回撤": float(dd.min()),
        "日胜率": float(win),
        "交易次数(调仓)": n_trades,
        "年化换手率(次/年)": n_trades / n_years if n_years > 0 else np.nan,
        "交易日数": int(len(ret)),
    }


def slice_metrics(
    bt: pd.DataFrame, start: str | None = None, end: str | None = None,
    annualization: int = 252, rf_annual: float = 0.0, net: bool = True,
) -> dict[str, float]:
    """按区间切绩效（用于样本外/分年度），nav 从区间首日重置为 1。"""
    part = bt.loc[start:end]
    if part.empty:
        raise ValueError(f"区间 {start}~{end} 无数据")
    col_ret = "ret_net" if net else "ret_gross"
    nav = (1 + part[col_ret]).cumprod()
    return performance(nav, part[col_ret], part["trade"], annualization, rf_annual)


def yearly_table(bt: pd.DataFrame, net: bool = True) -> pd.DataFrame:
    """分年度收益/波动/回撤/夏普。"""
    col_ret = "ret_net" if net else "ret_gross"
    rows = []
    for year, g in bt.groupby(bt.index.year):
        nav = (1 + g[col_ret]).cumprod()
        m = performance(nav, g[col_ret], g["trade"])
        rows.append(
            {
                "年份": year,
                "收益率": nav.iloc[-1] - 1,
                "年化波动率": m["年化波动率"],
                "最大回撤": m["最大回撤"],
                "夏普比率": m["夏普比率"],
                "日胜率": m["日胜率"],
                "调仓次数": m["交易次数(调仓)"],
            }
        )
    return pd.DataFrame(rows)
