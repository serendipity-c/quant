# -*- coding: utf-8 -*-
"""
模块② 第5步：低波动因子的市值归因检验

目的：
    用户观察到「低波动 ≈ 大盘股」。本脚本检验这个猜想：
      1. 低波动因子与市值（log index_weight）的相关性有多强
      2. 市值中性化后，低波动的 alpha 是否还在
    若中性化后 alpha 大幅缩水 → 低波动很大程度是「规模效应」的伪装。

方法：
    市值中性化 = 每个截面把因子对 log(市值) 回归，取残差（技能树第8项）
    残差 = 因子 - (a + β × log_mv)，即剔除与市值的线性关系。

运行：python backtest/09_size_neutralization.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import backtest_lib as lib
import factor_dsl as dsl

BASE_DIR = Path("data/hs300_2015_2024")
EPS = 1e-8


def load_full_daily():
    old = lib.load_daily(BASE_DIR / "hs300_daily_all_stocks.csv")
    new = lib.load_daily(BASE_DIR / "hs300_daily_2026.csv")
    full = pd.concat([old, new], ignore_index=True)
    return full.drop_duplicates(["stock", "trade_date"]).sort_values(["stock", "trade_date"]).reset_index(drop=True)


def build_membership_with_weight(snapshots, trade_dates):
    """把权重快照展开成每日成员表，保留 index_weight（作为市值代理）。"""
    snap = snapshots.copy()
    snap["trade_date"] = snap["trade_date"].astype(str).str.replace(".0", "", regex=False).str.zfill(8)
    snap["con_code"] = snap["con_code"].astype(str)
    snap_dates = sorted(snap["trade_date"].unique())
    snap_groups = {d: g for d, g in snap.groupby("trade_date")}
    snap_array = np.array(snap_dates)
    rows = []
    for td in trade_dates:
        pos = np.searchsorted(snap_array, td, side="right") - 1
        if pos < 0:
            continue
        sd = snap_array[pos]
        members = snap_groups[sd][["con_code", "weight"]].rename(columns={"con_code": "stock", "weight": "index_weight"}).copy()
        members["trade_date"] = td
        rows.append(members)
    return pd.concat(rows, ignore_index=True)[["trade_date", "stock", "index_weight"]]


def load_full_membership_with_weight():
    old = pd.read_csv(BASE_DIR / "hs300_membership_daily.csv", dtype={"stock": str, "trade_date": str})
    old = old[["trade_date", "stock", "index_weight"]].copy()
    old["trade_date"] = old["trade_date"].astype(str).str.replace(".0", "", regex=False).str.zfill(8)
    new_snap = pd.read_csv(BASE_DIR / "hs300_weight_snapshots_2026.csv", dtype={"con_code": str, "trade_date": str})
    new_daily = pd.read_csv(BASE_DIR / "hs300_daily_2026.csv", usecols=["trade_date"], dtype={"trade_date": str})
    new_dates = sorted(new_daily["trade_date"].astype(str).str.replace(".0", "", regex=False).str.zfill(8).unique())
    new = build_membership_with_weight(new_snap, new_dates)
    full = pd.concat([old, new], ignore_index=True)
    return full.drop_duplicates(["stock", "trade_date"]).sort_values(["trade_date", "stock"]).reset_index(drop=True)


def size_neutralize(df, factor_col, size_col):
    """截面回归取残差：resid = y - (a + b*x)，剔除因子与市值的线性关系。"""
    def _resid(g):
        y = g[factor_col].astype(float)
        x = g[size_col].astype(float)
        out = pd.Series(np.nan, index=g.index)
        valid = y.notna() & x.notna()
        if valid.sum() < 30 or x[valid].std() < 1e-12:
            return out
        b = np.cov(x[valid], y[valid])[0, 1] / np.var(x[valid])
        a = y[valid].mean() - b * x[valid].mean()
        out[valid] = y[valid] - (a + b * x[valid])
        return out
    return df.groupby("trade_date", group_keys=False).apply(_resid, include_groups=False)


def backtest(panel, factor_col, all_dates, rebalance_dates, mkt_ret):
    w = lib.build_rebalance_weights(panel, rebalance_dates, factor_col, beta_neutral=True)
    wm = lib.build_daily_weight_matrix(w, all_dates)
    rm = lib.build_daily_return_matrix(panel, wm.index, wm.columns)
    return lib.evaluate(wm, rm, mkt_ret)


def annual(series):
    s = pd.Series(series.values, index=series.index)
    return (1 + s).groupby(s.index.str[:4]).prod() - 1


def main():
    daily = lib.add_returns_and_beta(load_full_daily())
    daily["_neg_std252"] = -dsl.ts_std(daily, "return", 252)
    daily["LowVol_252D"] = dsl.rank_cs(daily, "_neg_std252")

    membership = load_full_membership_with_weight()
    panel = membership.merge(
        daily[["stock", "trade_date", "future_return1", "beta", "LowVol_252D"]],
        on=["stock", "trade_date"], how="inner", validate="one_to_one",
    )
    panel["log_mv"] = np.log(panel["index_weight"] + EPS)

    # ---- 1. 低波动 与 市值的相关性 ----
    tmp = panel[["trade_date", "LowVol_252D", "log_mv"]].dropna()
    corrs = []
    for date, g in tmp.groupby("trade_date"):
        if len(g) < 30:
            continue
        c, _ = spearmanr(g["LowVol_252D"], g["log_mv"])
        if not np.isnan(c):
            corrs.append(c)
    print("=" * 64)
    print("低波动因子 与 log市值 的横截面 Spearman 相关性")
    print("=" * 64)
    print(f"  平均相关性 = {np.mean(corrs):+.4f}")
    print(f"  （越接近 +1，低波动越像大盘股；A股小盘溢价下，正相关=做多大盘）")

    # ---- 2. 市值中性化 ----
    panel["LowVol_size_neutral"] = size_neutralize(panel, "LowVol_252D", "log_mv")

    # 验证中性化后与市值不再相关
    tmp2 = panel[["trade_date", "LowVol_size_neutral", "log_mv"]].dropna()
    corrs2 = []
    for date, g in tmp2.groupby("trade_date"):
        if len(g) < 30:
            continue
        c, _ = spearmanr(g["LowVol_size_neutral"], g["log_mv"])
        if not np.isnan(c):
            corrs2.append(c)
    print(f"\n  中性化后 与 log市值 的平均相关性 = {np.mean(corrs2):+.4f}  （应≈0）")

    # ---- 3. 回测对比 ----
    all_dates = sorted(panel["trade_date"].unique())
    rebalance_dates = lib.month_end_dates(panel)
    mkt_ret = panel.pivot_table(index="trade_date", columns="stock", values="future_return1").mean(axis=1)

    raw = backtest(panel, "LowVol_252D", all_dates, rebalance_dates, mkt_ret)
    neu = backtest(panel, "LowVol_size_neutral", all_dates, rebalance_dates, mkt_ret)

    print("\n" + "=" * 64)
    print("原始低波动 vs 市值中性化后低波动（均含 beta 中性）")
    print("=" * 64)
    print(f"{'指标':<14}{'原始':>16}{'市值中性化':>16}")
    print("-" * 64)
    for name, key, fmt in [("年化收益", "annual_ret", "{:.2%}"), ("夏普", "sharpe", "{:.2f}"),
                           ("最大回撤", "max_dd", "{:.2%}"), ("实现的β", "realized_beta", "{:.3f}")]:
        print(f"{name:<14}{fmt.format(raw[key]):>16}{fmt.format(neu[key]):>16}")

    # ---- 4. 逐年对比 ----
    print("\n" + "=" * 64)
    print("逐年收益对比（低波动多空，beta中性）")
    print("=" * 64)
    raw_annual = annual(raw["net"])
    neu_annual = annual(neu["net"])
    print(f"{'年份':<8}{'原始':>12}{'市值中性化':>14}")
    print("-" * 64)
    for y in raw_annual.index:
        print(f"{y:<8}{raw_annual[y]:>12.2%}{neu_annual.get(y, np.nan):>14.2%}")
    print("-" * 64)

    # 结论提示
    diff = raw["sharpe"] - neu["sharpe"]
    print(f"\n夏普变化：{raw['sharpe']:.2f} → {neu['sharpe']:.2f}（{'缩水' if diff > 0 else '提升'} {abs(diff):.2f}）")
    if diff > 0.15:
        print("结论：低波动 alpha 很大程度是「规模效应」贡献的，不是纯粹的波动率溢价。")
    else:
        print("结论：低波动 alpha 在剔除规模后依然存在，是相对独立的信号。")


if __name__ == "__main__":
    main()
