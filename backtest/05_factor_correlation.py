# -*- coding: utf-8 -*-
"""
模块② 第1步：因子相关性分析

目的：
    多因子合成前，必须先看因子之间「信号是否重复」。
    若两个因子高度相关，合成时等于给同一信号重复加权，没有新增信息。

两种相关性：
    ① 因子值相关性（横截面）：每天两因子在所有股票上的 Spearman 相关，再对天数取平均
        -> 衡量「排序像不像」，是合成去重的主要依据。
    ② IC 序列相关性（时间序列）：两因子的日 IC 时间序列之间的相关
        -> 衡量「是否在相同时间有效」。

前提：先统一方向，把所有因子转成「值越大越好」（按各自 IC 符号取反），
      否则反向表达的同一因子会算出负相关，误导判断。

运行：python backtest/05_factor_correlation.py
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

SAVE_CORR_PATH = Path("backtest/factor_value_corr.csv")
SAVE_IC_CORR_PATH = Path("backtest/factor_ic_corr.csv")


def build_raw(daily):
    daily = daily.copy()
    daily["return"] = daily.groupby("stock")["close"].pct_change(fill_method=None)
    daily["overnight_return"] = daily["open"] / daily.groupby("stock")["close"].shift(1) - 1
    daily["intraday_return"] = daily["close"] / daily["open"] - 1
    return daily


def compute_factors(daily):
    """计算 5 个新复现的因子（原始方向，未统一）。"""
    df = daily.copy()

    # ReturnStability_Minus_VolumeSpike
    df["_std20"] = dsl.ts_std(df, "return", 20)
    df["_vol_over_mean60"] = df["vol"] / (dsl.ts_mean(df, "vol", 60) + EPS)
    df["f_retstab_minus_volspike"] = -dsl.rank_cs(df, "_std20") - dsl.rank_cs(df, "_vol_over_mean60")

    # JumpIntensity_5D_Rank
    df["_jump"] = np.maximum(df["high"] / df["open"] - 1, 1 - df["low"] / df["open"]) * np.abs(df["intraday_return"])
    df["_jump_mean5"] = dsl.ts_mean(df, "_jump", 5)
    df["f_jumpintensity_5d"] = dsl.rank_cs(df, "_jump_mean5")

    # OvernightIntraday_Divergence
    df["_ov_mean10"] = dsl.ts_mean(df, "overnight_return", 10)
    df["_iv_std10"] = dsl.ts_std(df, "intraday_return", 10)
    df["f_ov_iv_div"] = dsl.rank_cs(df, "_ov_mean10") - dsl.rank_cs(df, "_iv_std10")

    # LowVol_252D_Rank
    df["_neg_std252"] = -dsl.ts_std(df, "return", 252)
    df["f_lowvol_252d"] = dsl.rank_cs(df, "_neg_std252")

    # Amihud_Illiquidity_Ratio_10D
    df["_amihud"] = np.abs(df["intraday_return"]) / (df["vol"] + EPS)
    df["_amihud_mean10"] = dsl.ts_mean(df, "_amihud", 10)
    df["f_amihud_10d"] = dsl.rank_cs(df, "_amihud_mean10")

    return df


def load_factor(path, col, name):
    """读取 factor_library 里的既有因子，返回 [stock, trade_date, name]。"""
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
        if pd.isna(ic):
            continue
        ics.append((date, ic))
    return ics  # [(date, ic), ...]


def main():
    # ---- 1. 构造统一面板 ----
    daily = lib.add_returns_and_beta(build_raw(lib.load_daily(DAILY_PATH)))
    daily = compute_factors(daily)
    membership = lib.load_membership(MEMBERSHIP_PATH)

    base = membership.merge(
        daily[["stock", "trade_date", "future_return1"]],
        on=["stock", "trade_date"],
        how="inner",
        validate="one_to_one",
    )

    # 5 个新因子
    new_cols = {
        "ReturnStability_Minus_VolSpike": "f_retstab_minus_volspike",
        "JumpIntensity_5D": "f_jumpintensity_5d",
        "OvernightIntraday_Div": "f_ov_iv_div",
        "LowVol_252D": "f_lowvol_252d",
        "Amihud_10D": "f_amihud_10d",
    }
    for name, col in new_cols.items():
        base = base.merge(
            daily[["stock", "trade_date", col]],
            on=["stock", "trade_date"],
            how="inner",
            validate="one_to_one",
        ).rename(columns={col: name})

    # 3 个既有十年因子
    existing = [
        ("factor_library/return_stability_factor_10y.csv", "return_stability_factor", "ReturnStability_20D"),
        ("factor_library/extreme_return_reversal_rank_10y.csv", "extreme_return_reversal_rank", "ExtremeReversal"),
        ("factor_library/volume_return_rank_divergence_20d_10y.csv", "volume_return_rank_divergence_20d", "VolRetDivergence_20D"),
    ]
    for path, col, name in existing:
        base = base.merge(load_factor(path, col, name), on=["stock", "trade_date"], how="inner", validate="one_to_one")

    factor_names = list(new_cols.keys()) + [e[2] for e in existing]

    # ---- 2. 方向统一：按 IC 符号，把「值越大越差」的因子取反 ----
    print("=" * 90)
    print("各因子日均 IC（用于确定方向）")
    print("=" * 90)
    ic_by_factor = {}
    oriented = {}
    for name in factor_names:
        ics = rank_ic(base, name)
        mean_ic = np.mean([ic for _, ic in ics])
        ic_by_factor[name] = ics
        sign = 1 if mean_ic >= 0 else -1
        oriented[name] = base[name] * sign
        print(f"  {name:<28} 日均IC={mean_ic:+.4f}  方向={'多高值' if sign==1 else '空高值(已取反)'}")

    # ---- 3. 因子值相关性矩阵（横截面，方向统一后）----
    print()
    print("=" * 90)
    print("① 因子值相关性矩阵（横截面 Spearman 平均）—— 值越接近1，信号越重复")
    print("=" * 90)
    n = len(factor_names)
    corr = pd.DataFrame(np.eye(n), index=factor_names, columns=factor_names)

    for i in range(n):
        for j in range(i + 1, n):
            a, b = factor_names[i], factor_names[j]
            tmp = pd.DataFrame(
                {"a": oriented[a], "b": oriented[b], "date": base["trade_date"]}
            ).dropna()
            daily_corrs = []
            for date, g in tmp.groupby("date"):
                if len(g) < lib.MIN_STOCK_NUM or g["a"].nunique() < 2 or g["b"].nunique() < 2:
                    continue
                c, _ = spearmanr(g["a"], g["b"])
                if not pd.isna(c):
                    daily_corrs.append(c)
            corr.loc[a, b] = corr.loc[b, a] = np.mean(daily_corrs) if daily_corrs else np.nan

    print(corr.round(3).to_string())
    corr.to_csv(SAVE_CORR_PATH, index=True, encoding="utf-8-sig")

    # ---- 4. IC 序列相关性矩阵 ----
    print()
    print("=" * 90)
    print("② IC 序列相关性矩阵 —— 值越接近1，两因子在同一时间有效")
    print("=" * 90)
    ic_df = pd.DataFrame({name: pd.Series(dict(ics)) for name, ics in ic_by_factor.items()})
    ic_corr = ic_df.corr()
    print(ic_corr.round(3).to_string())
    ic_corr.to_csv(SAVE_IC_CORR_PATH, index=True, encoding="utf-8-sig")

    print()
    print("读表：")
    print("  - ① 中绝对值 > 0.7 的因子对 = 信号重复，合成时保留一个即可（或用正交化）")
    print("  - ① 中绝对值 < 0.3 的因子对 = 信号互补，适合合成")
    print("  - ② 负相关 = 两因子在不同市场环境有效，合成可平滑收益")
    print(f"\n结果已保存：{SAVE_CORR_PATH} 和 {SAVE_IC_CORR_PATH}")


if __name__ == "__main__":
    main()
