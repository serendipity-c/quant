# -*- coding: utf-8 -*-
"""
模块④ 准备：复现 30 个 OHLCV 因子（来自 QuantaAlpha 库，跨 6 个家族）

目的：
    为 ML 因子准备更多特征。从库里挑 30 个「只用 OHLCV 能算、跨不同家族」的因子，
    用 factor_dsl 复现，算 Rank IC 做校验，保存成面板供 ML 使用。

运行：python backtest/14_reproduce_30_factors.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

import backtest_lib as lib
import factor_dsl as dsl

BASE_DIR = Path("data/hs300_2015_2024")
EPS = 1e-8
SAVE_PATH = Path("factor_library/ml_feature_panel.csv")


def load_full_daily():
    old = lib.load_daily(BASE_DIR / "hs300_daily_all_stocks.csv")
    new = lib.load_daily(BASE_DIR / "hs300_daily_2026.csv")
    full = pd.concat([old, new], ignore_index=True)
    return full.drop_duplicates(["stock", "trade_date"]).sort_values(["stock", "trade_date"]).reset_index(drop=True)


def build_membership(snapshots, trade_dates):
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
        m = snap_groups[sd][["con_code"]].rename(columns={"con_code": "stock"}).copy()
        m["trade_date"] = td
        rows.append(m)
    return pd.concat(rows, ignore_index=True)[["trade_date", "stock"]]


def load_full_membership():
    old = lib.load_membership(BASE_DIR / "hs300_membership_daily.csv")
    new_snap = pd.read_csv(BASE_DIR / "hs300_weight_snapshots_2026.csv", dtype={"con_code": str, "trade_date": str})
    new_daily = pd.read_csv(BASE_DIR / "hs300_daily_2026.csv", usecols=["trade_date"], dtype={"trade_date": str})
    new_dates = sorted(new_daily["trade_date"].astype(str).str.replace(".0", "", regex=False).str.zfill(8).unique())
    new = build_membership(new_snap, new_dates)
    full = pd.concat([old, new], ignore_index=True)
    return full.drop_duplicates(["stock", "trade_date"]).sort_values(["trade_date", "stock"]).reset_index(drop=True)


def rank_ic_fast(df, factor, ret="future_return1"):
    tmp = df[["trade_date", factor, ret]].dropna().copy()
    tmp["fr"] = tmp.groupby("trade_date")[factor].rank(pct=True)
    tmp["rr"] = tmp.groupby("trade_date")[ret].rank(pct=True)
    tmp["fr_d"] = tmp["fr"] - tmp.groupby("trade_date")["fr"].transform("mean")
    tmp["rr_d"] = tmp["rr"] - tmp.groupby("trade_date")["rr"].transform("mean")
    num = (tmp["fr_d"] * tmp["rr_d"]).groupby(tmp["trade_date"]).sum()
    den = np.sqrt((tmp["fr_d"] ** 2).groupby(tmp["trade_date"]).sum() * (tmp["rr_d"] ** 2).groupby(tmp["trade_date"]).sum())
    return float((num / den).mean())


def main():
    d = load_full_daily()
    d["return"] = d.groupby("stock")["close"].pct_change(fill_method=None)
    d["overnight_return"] = d["open"] / d.groupby("stock")["close"].shift(1) - 1
    d["intraday_return"] = d["close"] / d["open"] - 1
    d["future_return1"] = d.groupby("stock")["return"].shift(-1)

    c, r, v = d["close"], d["return"], d["vol"]
    ov, iv = d["overnight_return"], d["intraday_return"]
    hi, lo, op = d["high"], d["low"], d["open"]

    # ---- 中间量 ----
    d["ret_std20"] = dsl.ts_std(d, "return", 20)
    d["ret_std60"] = dsl.ts_std(d, "return", 60)
    d["ret_std252"] = dsl.ts_std(d, "return", 252)
    d["ret_mean10"] = dsl.ts_mean(d, "return", 10)
    d["ret_mean20"] = dsl.ts_mean(d, "return", 20)
    d["ret_mean40"] = dsl.ts_mean(d, "return", 40)
    d["ret_mean60"] = dsl.ts_mean(d, "return", 60)
    d["ret_mean252"] = dsl.ts_mean(d, "return", 252)
    d["ret_med20"] = dsl.ts_median(d, "return", 20)
    d["ret_med60"] = dsl.ts_median(d, "return", 60)
    d["ret_sum63"] = dsl.ts_sum(d, "return", 63)
    d["ret_sum126"] = dsl.ts_sum(d, "return", 126)
    d["ret_sum252"] = dsl.ts_sum(d, "return", 252)
    d["close_ret5"] = dsl.ts_pctchange(d, "close", 5)
    d["close_ret20"] = dsl.ts_pctchange(d, "close", 20)
    d["close_ret252"] = dsl.ts_pctchange(d, "close", 252)
    d["vol_mean5"] = dsl.ts_mean(d, "vol", 5)
    d["vol_mean10"] = dsl.ts_mean(d, "vol", 10)
    d["vol_mean20"] = dsl.ts_mean(d, "vol", 20)
    d["vol_mean60"] = dsl.ts_mean(d, "vol", 60)
    d["vol_med20"] = dsl.ts_median(d, "vol", 20)
    d["vol_ret20"] = dsl.ts_pctchange(d, "vol", 20)
    d["vol_ret60"] = dsl.ts_pctchange(d, "vol", 60)
    d["vol_z20"] = dsl.ts_zscore(d, "vol", 20)
    d["ov_sum20"] = dsl.ts_sum(d, "overnight_return", 20)
    d["ov_sum60"] = dsl.ts_sum(d, "overnight_return", 60)
    d["ov_sum126"] = dsl.ts_sum(d, "overnight_return", 126)
    d["ov_std252"] = dsl.ts_std(d, "overnight_return", 252)
    d["iv_sum20"] = dsl.ts_sum(d, "intraday_return", 20)
    d["iv_std60"] = dsl.ts_std(d, "intraday_return", 60)
    d["ret_max20"] = dsl.ts_max(d, "return", 20)
    d["ret_min20"] = dsl.ts_min(d, "return", 20)
    d["close_d60"] = dsl.delay(d, "close", 60)
    d["close_d252"] = dsl.delay(d, "close", 252)
    d["close_delta1"] = dsl.delta(d, "close", 1)
    d["abs_close_delta1"] = np.abs(d["close_delta1"])
    d["hl_range"] = (hi - lo) / (c + EPS)
    d["close_low_ratio"] = (c - lo) / (hi - lo + EPS)
    d["jump"] = np.maximum(hi / op - 1, 1 - lo / op) * np.abs(iv)
    d["ret_over_std20"] = r / (d["ret_std20"] + EPS)

    # ---- 30 个因子 ----
    d["F01_MomShortRev_Close"] = dsl.zscore_cs(d, "close_ret252") - dsl.zscore_cs(d, "close_ret20")
    d["F02_MomShortRev_Rank"] = dsl.rank_cs(d, "close_ret252") - dsl.rank_cs(d, "close_ret20")
    d["F03_OvernightRev_Conflict"] = -ov * (1 - np.sign(ov) * np.sign(iv))
    d["_iv_over_ov20"] = d["iv_sum20"] / (d["ov_sum20"] + EPS)
    d["F04_IntradayProfitRatio"] = dsl.rank_cs(d, "_iv_over_ov20")
    d["F05_VolumeSpike_Control"] = d["vol_med20"] / (v + EPS)
    d["F06_TotalVol_60D"] = d["ret_std60"]
    d["F07_IntradayVol_60D"] = d["iv_std60"]
    d["F08_VolZScore_20D"] = d["vol_z20"]
    d["_asym"] = (d["ret_max20"] - d["ret_mean20"]) / (d["ret_mean20"] - d["ret_min20"] + EPS)
    d["F09_MaxMinAsym"] = -dsl.rank_cs(d, "_asym")
    d["_jump_mean3"] = dsl.ts_mean(d, "jump", 3)
    d["F10_JumpIntensity_3D"] = dsl.rank_cs(d, "_jump_mean3")
    d["_cv252"] = d["ret_std252"] / (np.abs(d["ret_mean252"]) + EPS)
    d["F11_ReturnCV_252D"] = dsl.rank_cs(d, "_cv252")
    d["F12_OvernightVol_252D"] = dsl.rank_cs(d, "ov_std252")
    d["_iv_range_std252"] = dsl.ts_std(d, "hl_range", 252)
    d["F13_IntradayRangeVol_252D"] = dsl.rank_cs(d, "_iv_range_std252")
    d["F14_BullishVolDiv_5D"] = dsl.rank_cs(d, "vol_mean5") - dsl.rank_cs(d, "close_ret5")
    d["_price_eff"] = np.abs(c - d["close_d252"]) / (dsl.ts_sum(d, "abs_close_delta1", 252) + EPS)
    d["F15_PriceEffDecline"] = dsl.rank_cs(d, "_price_eff")
    d["_six_month_accel"] = d["ret_sum126"] - d["ret_sum63"]
    d["F16_SixMonthAccel"] = dsl.rank_cs(d, "_six_month_accel")
    d["_lt_decel"] = d["ret_mean20"] - d["ret_mean252"]
    d["F17_LongTermDecel"] = dsl.rank_cs(d, "_lt_decel")
    d["F18_SixMonthOvernight"] = dsl.rank_cs(d, "ov_sum126")
    d["F19_CumRetVolInteract"] = dsl.rank_cs(d, "ret_sum252") * dsl.rank_cs(d, "vol_mean20")
    d["F20_OvernightGapCum60"] = d["ov_sum60"]
    d["F21_LongTermMom60"] = (c - d["close_d60"]) / (d["close_d60"] + EPS)
    d["F22_VolAccel_60D"] = d["vol_mean10"] / (d["vol_mean60"] + EPS)
    d["_neg_ret"] = -np.minimum(r, 0)
    d["_vol_dev"] = (d["vol_med20"] - v) / (d["vol_med20"] + EPS)
    d["F23_NegRetVolDev"] = (d["_neg_ret"] / (d["ret_std20"] + EPS)) * d["_vol_dev"]
    d["_skew20"] = (d["ret_mean20"] - d["ret_med20"]) / (d["ret_std20"] + EPS)
    d["_skew60"] = (d["ret_mean60"] - d["ret_med60"]) / (d["ret_std60"] + EPS)
    d["F24_SkewTermSlope"] = d["_skew20"] - d["_skew60"]
    d["_recovery10"] = dsl.ts_mean(d, "close_low_ratio", 10)
    d["F25_AvgRecovery_10D"] = dsl.rank_cs(d, "_recovery10")
    d["_abn_vol_rev"] = d["ret_mean10"] - v / (d["vol_mean20"] + EPS)
    d["F26_AbnormalVolRev"] = dsl.rank_cs(d, "_abn_vol_rev")
    d["_st_accel"] = d["ret_mean10"] - d["ret_mean40"]
    d["F27_ShortTermAccel"] = dsl.rank_cs(d, "_st_accel")
    d["_vol_accel_sig"] = d["vol_ret20"] - d["vol_ret60"]
    d["F28_VolAccelSignal"] = dsl.rank_cs(d, "_vol_accel_sig")
    d["F29_VolAdjRevRank"] = 1 - 2 * dsl.rank_cs(d, "ret_over_std20")
    d["F30_IlliquidityRev"] = d["_neg_ret"] * d["_vol_dev"]

    factor_cols = [
        "F01_MomShortRev_Close", "F02_MomShortRev_Rank", "F03_OvernightRev_Conflict", "F04_IntradayProfitRatio",
        "F05_VolumeSpike_Control", "F06_TotalVol_60D", "F07_IntradayVol_60D", "F08_VolZScore_20D",
        "F09_MaxMinAsym", "F10_JumpIntensity_3D", "F11_ReturnCV_252D", "F12_OvernightVol_252D",
        "F13_IntradayRangeVol_252D", "F14_BullishVolDiv_5D", "F15_PriceEffDecline", "F16_SixMonthAccel",
        "F17_LongTermDecel", "F18_SixMonthOvernight", "F19_CumRetVolInteract", "F20_OvernightGapCum60",
        "F21_LongTermMom60", "F22_VolAccel_60D", "F23_NegRetVolDev", "F24_SkewTermSlope",
        "F25_AvgRecovery_10D", "F26_AbnormalVolRev", "F27_ShortTermAccel", "F28_VolAccelSignal",
        "F29_VolAdjRevRank", "F30_IlliquidityRev",
    ]

    panel = load_full_membership().merge(
        d[["stock", "trade_date", "future_return1"] + factor_cols],
        on=["stock", "trade_date"], how="inner", validate="one_to_one",
    )

    print("=" * 70)
    print("30 因子复现：Rank IC（vs future_return1，2015~2026）")
    print("=" * 70)
    print(f"{'因子':<26}{'我的IC':>10}")
    print("-" * 70)
    for f in factor_cols:
        ic = rank_ic_fast(panel, f)
        print(f"{f:<26}{ic:>+10.4f}")
    print("-" * 70)

    panel.to_csv(SAVE_PATH, index=False, encoding="utf-8-sig")
    print(f"\n因子面板已保存：{SAVE_PATH}  （{panel.shape[0]} 行 × {panel.shape[1]} 列）")


if __name__ == "__main__":
    main()
