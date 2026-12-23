# -*- coding: utf-8 -*-
"""
模块③ 第5课：我的因子 vs 风格因子的关系

目的：
    看 3 个 alpha 因子（及其合成）各暴露在哪些风格因子上。
    相关性越接近 ±1，说明该 alpha 因子越「像」某个风格。

运行：python backtest/13_factor_style_relationship.py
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
        m = snap_groups[sd][["con_code", "weight"]].rename(columns={"con_code": "stock", "weight": "index_weight"}).copy()
        m["trade_date"] = td
        rows.append(m)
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


def main():
    daily = lib.add_returns_and_beta(load_full_daily())

    # ---- 5 个风格暴露 ----
    daily["mom20"] = dsl.ts_pctchange(daily, "close", 20)
    daily["vol20"] = dsl.ts_std(daily, "return", 20)
    daily["ret_over_amount"] = daily["return"].abs() / (daily["amount"] + EPS)
    daily["amihud20"] = dsl.ts_mean(daily, "ret_over_amount", 20)

    # ---- 3 个 alpha 因子 ----
    daily["_neg_std252"] = -dsl.ts_std(daily, "return", 252)
    daily["LowVol_252D"] = dsl.rank_cs(daily, "_neg_std252")
    daily["_vol_mean20"] = dsl.ts_mean(daily, "vol", 20)
    daily["_close_ret20"] = dsl.ts_pctchange(daily, "close", 20)
    daily["VolRetDiv"] = dsl.rank_cs(daily, "_vol_mean20") - dsl.rank_cs(daily, "_close_ret20")
    daily["ExtremeRev"] = 1 - 2 * dsl.rank_cs(daily, "return")

    panel = load_full_membership_with_weight().merge(
        daily[["stock", "trade_date", "return", "beta", "mom20", "vol20", "amihud20",
               "LowVol_252D", "VolRetDiv", "ExtremeRev"]],
        on=["stock", "trade_date"], how="inner", validate="one_to_one",
    )
    panel["size"] = np.log(panel["index_weight"] + EPS)

    # 3 个 alpha 因子标准化后等权合成
    for f in ["LowVol_252D", "VolRetDiv", "ExtremeRev"]:
        panel[f"{f}_z"] = dsl.zscore_cs(panel, f)
    panel["合成score"] = (panel["LowVol_252D_z"] + panel["VolRetDiv_z"] + panel["ExtremeRev_z"]) / 3

    alpha_cols = ["LowVol_252D", "VolRetDiv", "ExtremeRev", "合成score"]
    style_cols = ["beta", "size", "mom20", "vol20", "amihud20"]
    style_names = ["市场beta", "规模", "动量", "波动率", "流动性"]

    # ---- 平均横截面 Spearman 相关 ----
    corr = pd.DataFrame(index=alpha_cols, columns=style_names, dtype=float)
    for a in alpha_cols:
        for s, sn in zip(style_cols, style_names):
            tmp = panel[["trade_date", a, s]].dropna()
            daily_corrs = []
            for date, g in tmp.groupby("trade_date"):
                if len(g) < 30 or g[a].nunique() < 2 or g[s].nunique() < 2:
                    continue
                c, _ = spearmanr(g[a], g[s])
                if not np.isnan(c):
                    daily_corrs.append(c)
            corr.loc[a, sn] = np.mean(daily_corrs) if daily_corrs else np.nan

    print("=" * 72)
    print("我的因子 vs 风格因子（平均横截面 Spearman 相关）")
    print("=" * 72)
    print(corr.round(3).to_string())
    print("-" * 72)
    print("读表：")
    print("  - 绝对值 > 0.5 = 该 alpha 因子强烈押注在这个风格上")
    print("  - 正号 = 押注「高值」，负号 = 押注「低值」")
    print("  - 例：LowVol_252D 对「波动率」≈ -0.9 = 它在押「低波动」")


if __name__ == "__main__":
    main()
