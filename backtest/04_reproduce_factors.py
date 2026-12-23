# -*- coding: utf-8 -*-
"""
模块① 第5课：复现 QuantaAlpha 因子库中的 5 个因子

目的：
    1. 用 factor_dsl 把公式翻译成 pandas，复现 5 个 OHLCV 因子；
    2. 校验我算的 Rank IC 与库报告值是否一致（方向 + 量级）；
    3. 跑 beta 中性多空回测，看每个因子的纯 alpha。

方向处理（重要）：
    库报告的 IC 有正有负。IC 为正 → 做多因子值最高组；IC 为负 → 做多因子值最低组。
    复现时按因子的经济含义确定方向，不能无脑「做多最高组」。

运行：python backtest/04_reproduce_factors.py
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

# (因子名, 库报告IC, 库报告ICIR, 方向) —— 方向 +1=做多高因子值, -1=做多低因子值
FACTORS = [
    ("ReturnStability_Minus_VolumeSpike", 0.0388, 0.2214, +1),
    ("JumpIntensity_5D_Rank", -0.0446, 0.2186, -1),
    ("OvernightIntraday_Divergence", 0.0295, 0.1714, +1),
    ("LowVol_252D_Rank", 0.0441, 0.1701, +1),
    ("Amihud_Illiquidity_Ratio_10D", -0.0315, 0.1573, -1),
]

SAVE_PATH = Path("backtest/reproduced_factors.csv")


# ---------------- 1. 原始字段 ----------------
def build_raw(daily):
    daily = daily.copy()
    daily["return"] = daily.groupby("stock")["close"].pct_change(fill_method=None)
    daily["overnight_return"] = daily["open"] / daily.groupby("stock")["close"].shift(1) - 1
    daily["intraday_return"] = daily["close"] / daily["open"] - 1
    return daily


# ---------------- 2. 计算 5 个因子 ----------------
def compute_factors(daily):
    df = daily.copy()

    # ① ReturnStability_Minus_VolumeSpike
    #    -RANK(TS_STD(ret,20)) - RANK(vol/TS_MEAN(vol,60))
    df["_std20"] = dsl.ts_std(df, "return", 20)
    df["_vol_over_mean60"] = df["vol"] / (dsl.ts_mean(df, "vol", 60) + EPS)
    df["f_retstab_minus_volspike"] = -dsl.rank_cs(df, "_std20") - dsl.rank_cs(df, "_vol_over_mean60")

    # ② JumpIntensity_5D_Rank
    #    RANK(TS_MEAN(MAX(high/open-1, 1-low/open) * ABS(intraday_return), 5))
    df["_jump"] = np.maximum(df["high"] / df["open"] - 1, 1 - df["low"] / df["open"]) * np.abs(df["intraday_return"])
    df["_jump_mean5"] = dsl.ts_mean(df, "_jump", 5)
    df["f_jumpintensity_5d"] = dsl.rank_cs(df, "_jump_mean5")

    # ③ OvernightIntraday_Divergence
    #    RANK(TS_MEAN(overnight,10)) - RANK(TS_STD(intraday,10))
    df["_ov_mean10"] = dsl.ts_mean(df, "overnight_return", 10)
    df["_iv_std10"] = dsl.ts_std(df, "intraday_return", 10)
    df["f_ov_iv_div"] = dsl.rank_cs(df, "_ov_mean10") - dsl.rank_cs(df, "_iv_std10")

    # ④ LowVol_252D_Rank
    #    RANK(-TS_STD(ret,252))：对「负的252日波动率」排名，即低波动排前面
    df["_neg_std252"] = -dsl.ts_std(df, "return", 252)
    df["f_lowvol_252d"] = dsl.rank_cs(df, "_neg_std252")

    # ⑤ Amihud_Illiquidity_Ratio_10D
    #    RANK(TS_MEAN(ABS(intraday)/vol, 10))
    df["_amihud"] = np.abs(df["intraday_return"]) / (df["vol"] + EPS)
    df["_amihud_mean10"] = dsl.ts_mean(df, "_amihud", 10)
    df["f_amihud_10d"] = dsl.rank_cs(df, "_amihud_mean10")

    return df


# ---------------- 3. 校验 IC ----------------
def rank_ic(panel, factor):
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


# ---------------- 主流程 ----------------
def main():
    daily = build_raw(lib.load_daily(DAILY_PATH))
    daily = compute_factors(daily)

    # 在完整历史上算 beta（PIT），再合并成员表
    daily = lib.add_returns_and_beta(daily)
    membership = lib.load_membership(MEMBERSHIP_PATH)
    base = membership.merge(
        daily[["stock", "trade_date", "return", "future_return1", "beta"]],
        on=["stock", "trade_date"],
        how="inner",
        validate="one_to_one",
    )

    all_dates = sorted(base["trade_date"].unique())
    rebalance_dates = lib.month_end_dates(base)
    mkt_ret = base.pivot_table(index="trade_date", columns="stock", values="future_return1").mean(axis=1)

    factor_cols = {
        "ReturnStability_Minus_VolumeSpike": "f_retstab_minus_volspike",
        "JumpIntensity_5D_Rank": "f_jumpintensity_5d",
        "OvernightIntraday_Divergence": "f_ov_iv_div",
        "LowVol_252D_Rank": "f_lowvol_252d",
        "Amihud_Illiquidity_Ratio_10D": "f_amihud_10d",
    }

    rows = []
    for name, lib_ic, lib_icir, direction in FACTORS:
        fcol = factor_cols[name]
        # 因子列合并进面板
        panel = base.merge(
            daily[["stock", "trade_date", fcol]],
            on=["stock", "trade_date"],
            how="inner",
            validate="one_to_one",
        ).rename(columns={fcol: "factor"})

        # 校验 IC
        my_ic = rank_ic(panel, "factor")

        # 按方向定向：方向为 -1 时取反，使「高因子值 = 好」
        panel["factor_oriented"] = direction * panel["factor"]

        # 回测
        weight_df = lib.build_rebalance_weights(panel, rebalance_dates, "factor_oriented", beta_neutral=True)
        weight_mat = lib.build_daily_weight_matrix(weight_df, all_dates)
        return_mat = lib.build_daily_return_matrix(base, weight_mat.index, weight_mat.columns)
        m = lib.evaluate(weight_mat, return_mat, mkt_ret)

        rows.append(
            {
                "factor": name,
                "library_ic": lib_ic,
                "my_ic": my_ic,
                "direction": direction,
                "annual_ret": m["annual_ret"],
                "sharpe": m["sharpe"],
                "max_dd": m["max_dd"],
                "realized_beta": m["realized_beta"],
                "annualized_turnover": m["annualized_turnover"],
            }
        )

    results = pd.DataFrame(rows)

    # ---- 打印 ----
    print("=" * 96)
    print("QuantaAlpha 5 因子复现：IC 校验 + beta 中性多空 纯 alpha")
    print("=" * 96)
    print(
        f"{'因子':<32}{'库IC':>8}{'我的IC':>8}{'方向':>5}"
        f"{'年化收益':>10}{'夏普':>7}{'最大回撤':>10}{'实现的β':>9}"
    )
    print("-" * 96)
    for _, r in results.iterrows():
        arrow = "多" if r["direction"] == 1 else "空"
        print(
            f"{r['factor']:<32}{r['library_ic']:>8.4f}{r['my_ic']:>8.4f}{arrow:>5}"
            f"{r['annual_ret']:>10.2%}{r['sharpe']:>7.2f}{r['max_dd']:>10.2%}"
            f"{r['realized_beta']:>9.3f}"
        )
    print("-" * 96)
    print("读表：")
    print("  - 我的IC 与 库IC 同号 → 复现方向正确；量级接近 → 复现成功")
    print("  - 方向列 = 该因子「做多高值」还是「做空高值」")
    print("  - 实现的β 接近 0 → beta 中性化生效")

    results.to_csv(SAVE_PATH, index=False, encoding="utf-8-sig")
    print(f"\n结果已保存：{SAVE_PATH}")


if __name__ == "__main__":
    main()
