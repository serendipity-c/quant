# -*- coding: utf-8 -*-
"""
模块① 第4课：三个十年因子的纯 alpha 对比（beta 中性多空）

目的：
    用统一的回测流水线，对三个现成的十年因子各跑一次 beta 中性多空，
    得到「各因子纯 alpha 对比表」，回答「哪个因子的纯选股能力更强」。

数据现实：
    - return_stability / extreme_return_reversal / volume_return_rank_divergence
      三个因子已建在 2015-2024 十年动态 HS300 面板上，可直接对比。
    - momentum / volatility / turnover 目前只有 2023-2024 两年数据，
      需先重算到十年，本课暂不纳入（下一步补）。

每个因子都做 beta 中性化，所以「实现的 beta」应接近 0，
剩下的收益/夏普才是剥离市场涨跌后的纯 alpha。

运行：python backtest/03_factor_comparison.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import backtest_lib as lib

DAILY_PATH = Path("data/hs300_2015_2024/hs300_daily_all_stocks.csv")
MEMBERSHIP_PATH = Path("data/hs300_2015_2024/hs300_membership_daily.csv")

# 因子名 -> (因子文件, 因子列名)
FACTORS = {
    "return_stability": ("factor_library/return_stability_factor_10y.csv", "return_stability_factor"),
    "extreme_return_reversal": ("factor_library/extreme_return_reversal_rank_10y.csv", "extreme_return_reversal_rank"),
    "volume_return_rank_divergence": ("factor_library/volume_return_rank_divergence_20d_10y.csv", "volume_return_rank_divergence_20d"),
}

SAVE_PATH = Path("backtest/factor_comparison.csv")


def rank_ic(panel, factor):
    """每日 Spearman Rank IC（因子 vs future_return1），返回均值，用于方向 sanity check。"""
    tmp = panel[["trade_date", factor, "future_return1"]].dropna()
    ics = []
    for date, g in tmp.groupby("trade_date"):
        if len(g) < lib.MIN_STOCK_NUM:
            continue
        if g[factor].nunique() < 2 or g["future_return1"].nunique() < 2:
            continue
        ic, _ = spearmanr(g[factor], g["future_return1"])
        if pd.isna(ic):
            continue
        ics.append(ic)
    return float(np.mean(ics)) if ics else np.nan


def load_factor(path, col):
    """读取因子文件，统一格式，返回 [stock, trade_date, factor]。"""
    f = pd.read_csv(path, dtype={"stock": str, "trade_date": str})
    f["trade_date"] = f["trade_date"].astype(str).str.replace(".0", "", regex=False).str.zfill(8)
    f["stock"] = f["stock"].astype(str)
    f = f.drop_duplicates(["stock", "trade_date"]).dropna(subset=[col])
    return f[["stock", "trade_date", col]].rename(columns={col: "factor"})


def main():
    # ---- 1. 建统一基础面板（成员过滤 + return/future_return1/beta）----
    daily = lib.add_returns_and_beta(lib.load_daily(DAILY_PATH))
    membership = lib.load_membership(MEMBERSHIP_PATH)
    base = membership.merge(
        daily[["stock", "trade_date", "return", "future_return1", "beta"]],
        on=["stock", "trade_date"],
        how="inner",
        validate="one_to_one",
    )

    all_dates = sorted(base["trade_date"].unique())
    rebalance_dates = lib.month_end_dates(base)

    # 市场收益（等权 HS300 成员，用于事后验证实现的 beta）
    mkt_ret = base.pivot_table(index="trade_date", columns="stock", values="future_return1").mean(axis=1)

    # ---- 2. 逐个因子跑 beta 中性多空 ----
    results = []
    for name, (fpath, fcol) in FACTORS.items():
        panel = base.merge(
            load_factor(fpath, fcol),
            on=["stock", "trade_date"],
            how="inner",
            validate="one_to_one",
        )

        weight_df = lib.build_rebalance_weights(panel, rebalance_dates, "factor", beta_neutral=True)
        weight_mat = lib.build_daily_weight_matrix(weight_df, all_dates)
        return_mat = lib.build_daily_return_matrix(base, weight_mat.index, weight_mat.columns)
        m = lib.evaluate(weight_mat, return_mat, mkt_ret)

        results.append(
            {
                "factor": name,
                "mean_rank_ic": rank_ic(panel, "factor"),
                "annual_ret": m["annual_ret"],
                "annual_vol": m["annual_vol"],
                "sharpe": m["sharpe"],
                "max_dd": m["max_dd"],
                "realized_beta": m["realized_beta"],
                "annualized_turnover": m["annualized_turnover"],
            }
        )

    results_df = pd.DataFrame(results)

    # ---- 3. 打印对比表 ----
    print("=" * 88)
    print("三个十年因子：beta 中性多空 纯 alpha 对比")
    print("=" * 88)
    print(
        f"{'因子':<28}{'日均IC':>9}{'年化收益':>10}{'夏普':>7}"
        f"{'最大回撤':>10}{'实现的β':>9}{'年化换手':>9}"
    )
    print("-" * 88)
    for _, r in results_df.iterrows():
        print(
            f"{r['factor']:<28}{r['mean_rank_ic']:>9.4f}{r['annual_ret']:>10.2%}"
            f"{r['sharpe']:>7.2f}{r['max_dd']:>10.2%}{r['realized_beta']:>9.3f}"
            f"{r['annualized_turnover']:>9.2f}"
        )
    print("-" * 88)
    print("读表：")
    print("  - 日均IC 为正 = 因子方向正确（做多高因子值）")
    print("  - 实现的β 接近 0 = beta 中性化生效")
    print("  - 夏普 = 剥离市场后，每承担一单位风险的纯 alpha")
    print("  - 年化换手 = 因子的交易成本负担（越大越吃亏）")

    results_df.to_csv(SAVE_PATH, index=False, encoding="utf-8-sig")
    print(f"\n结果已保存：{SAVE_PATH}")


if __name__ == "__main__":
    main()
