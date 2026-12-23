# -*- coding: utf-8 -*-
"""
模块② 第2步：多因子合成（等权 vs IC 加权）

目的：
    把 3 个低相关、代表不同信号的因子合成一个组合，
    看合成后能否超过单因子最强（LowVol_252D 夏普 0.69）。

原理（三步）：
    1. 统一方向（三个因子 IC 都为正，已「值越大越好」）
    2. 标准化：每个因子截面 Z-score，使不同量纲可比
    3. 加权求和：score = Σ w_i * z_i，再按 score 做 beta 中性多空

两种权重：
    - 等权   ：w = [1/3, 1/3, 1/3]
    - IC 加权：w_i ∝ 因子 i 的日均 IC（预测力强的给更大权重）

运行：python backtest/06_factor_synthesis.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import backtest_lib as lib
import factor_dsl as dsl

DAILY_PATH = Path("data/hs300_2015_2024/hs300_daily_all_stocks.csv")
MEMBERSHIP_PATH = Path("data/hs300_2015_2024/hs300_membership_daily.csv")

EPS = 1e-8

SAVE_PATH = Path("backtest/synthesis_compare.csv")


def build_raw(daily):
    daily = daily.copy()
    daily["return"] = daily.groupby("stock")["close"].pct_change(fill_method=None)
    return daily


def load_factor(path, col, name):
    f = pd.read_csv(path, dtype={"stock": str, "trade_date": str})
    f["trade_date"] = f["trade_date"].astype(str).str.replace(".0", "", regex=False).str.zfill(8)
    f["stock"] = f["stock"].astype(str)
    f = f.drop_duplicates(["stock", "trade_date"]).dropna(subset=[col])
    return f[["stock", "trade_date", col]].rename(columns={col: name})


def rank_ic(panel, factor):
    tmp = panel[["trade_date", factor, "future_return1"]].dropna()
    ics = []
    for date, g in tmp.groupby("trade_date"):
        if len(g) < lib.MIN_STOCK_NUM:
            continue
        if g[factor].nunique() < 2 or g["future_return1"].nunique() < 2:
            continue
        ic, _ = spearmanr(g[factor], g["future_return1"])
        if not pd.isna(ic):
            ics.append(ic)
    return float(np.mean(ics)) if ics else np.nan


def backtest_factor(panel, factor_col, all_dates, rebalance_dates, mkt_ret):
    weight_df = lib.build_rebalance_weights(panel, rebalance_dates, factor_col, beta_neutral=True)
    weight_mat = lib.build_daily_weight_matrix(weight_df, all_dates)
    return_mat = lib.build_daily_return_matrix(panel, weight_mat.index, weight_mat.columns)
    return lib.evaluate(weight_mat, return_mat, mkt_ret)


def main():
    # ---- 1. 构造面板：3 个因子 ----
    daily = lib.add_returns_and_beta(build_raw(lib.load_daily(DAILY_PATH)))
    # LowVol_252D：RANK(-TS_STD(return,252))
    daily["_neg_std252"] = -dsl.ts_std(daily, "return", 252)
    daily["LowVol_252D"] = dsl.rank_cs(daily, "_neg_std252")

    membership = lib.load_membership(MEMBERSHIP_PATH)
    base = membership.merge(
        daily[["stock", "trade_date", "future_return1", "beta", "LowVol_252D"]],
        on=["stock", "trade_date"],
        how="inner",
        validate="one_to_one",
    )

    base = base.merge(
        load_factor("factor_library/volume_return_rank_divergence_20d_10y.csv", "volume_return_rank_divergence_20d", "VolRetDivergence_20D"),
        on=["stock", "trade_date"], how="inner", validate="one_to_one",
    )
    base = base.merge(
        load_factor("factor_library/extreme_return_reversal_rank_10y.csv", "extreme_return_reversal_rank", "ExtremeReversal"),
        on=["stock", "trade_date"], how="inner", validate="one_to_one",
    )

    factors = ["LowVol_252D", "VolRetDivergence_20D", "ExtremeReversal"]
    all_dates = sorted(base["trade_date"].unique())
    rebalance_dates = lib.month_end_dates(base)
    mkt_ret = base.pivot_table(index="trade_date", columns="stock", values="future_return1").mean(axis=1)

    # ---- 2. 各因子 IC 与权重 ----
    ics = {f: rank_ic(base, f) for f in factors}
    print("=" * 80)
    print("各因子日均 IC（用于 IC 加权）")
    print("=" * 80)
    for f in factors:
        print(f"  {f:<22} IC = {ics[f]:+.4f}")

    ic_sum = sum(ics.values())
    weights_equal = {f: 1 / len(factors) for f in factors}
    weights_ic = {f: ics[f] / ic_sum for f in factors}
    print(f"\n等权  权重：{ {f: round(w,3) for f,w in weights_equal.items()} }")
    print(f"IC加权权重：{ {f: round(w,3) for f,w in weights_ic.items()} }")

    # ---- 3. 标准化 + 合成 ----
    # 截面 Z-score（使三个因子可比）
    for f in factors:
        base[f"{f}_z"] = dsl.zscore_cs(base, f)

    base["score_equal"] = sum(base[f"{f}_z"] * weights_equal[f] for f in factors)
    base["score_ic"] = sum(base[f"{f}_z"] * weights_ic[f] for f in factors)

    # ---- 4. 回测对比 ----
    print()
    print("=" * 80)
    print("合成结果对比：单因子 vs 等权合成 vs IC加权合成")
    print("=" * 80)
    header = f"{'组合':<22}{'年化收益':>10}{'夏普':>7}{'最大回撤':>10}{'实现的β':>9}{'年化换手':>9}"
    print(header)
    print("-" * 80)

    results = []
    # 单因子基准（最强）
    for f in factors:
        m = backtest_factor(base, f, all_dates, rebalance_dates, mkt_ret)
        results.append({"name": f + "（单因子）", **{k: m[k] for k in ["annual_ret", "sharpe", "max_dd", "realized_beta", "annualized_turnover"]}})
    # 合成
    for name, col in [("等权合成", "score_equal"), ("IC加权合成", "score_ic")]:
        m = backtest_factor(base, col, all_dates, rebalance_dates, mkt_ret)
        results.append({"name": name, **{k: m[k] for k in ["annual_ret", "sharpe", "max_dd", "realized_beta", "annualized_turnover"]}})

    for r in results:
        print(
            f"{r['name']:<22}{r['annual_ret']:>10.2%}{r['sharpe']:>7.2f}{r['max_dd']:>10.2%}"
            f"{r['realized_beta']:>9.3f}{r['annualized_turnover']:>9.2f}"
        )
    print("-" * 80)

    pd.DataFrame(results).to_csv(SAVE_PATH, index=False, encoding="utf-8-sig")
    print(f"结果已保存：{SAVE_PATH}")


if __name__ == "__main__":
    main()
